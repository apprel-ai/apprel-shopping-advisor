from __future__ import annotations

import asyncio
from datetime import datetime, timedelta, timezone
from threading import Lock
from typing import Optional
from urllib.request import Request, urlopen
import xml.etree.ElementTree as ET


class CurrencyConverter:
    """
    Currency conversion service backed by ECB daily reference rates.

    Rates are cached in memory and refreshed when cache timestamp is older
    than the latest expected ECB publication window (16:00 CET).
    """

    ECB_DAILY_RATES_URL = "https://www.ecb.europa.eu/stats/eurofxref/eurofxref-daily.xml"
    CET = timezone(timedelta(hours=1))

    # Countries using EUR in production contexts for this service.
    EUR_COUNTRY_CODES = {
        "AD", "AT", "BE", "BG", "CY", "DE", "EE", "ES", "FI", "FR", "GR", "HR",
        "IE", "IT", "LT", "LU", "LV", "MC", "ME", "MT", "NL", "PT", "SI", "SK",
        "SM", "VA", "XK",
    }

    # Country -> currency (ISO 4217). Unknown codes fall back to source currency.
    COUNTRY_TO_CURRENCY = {
        "AE": "AED",
        "AR": "ARS",
        "AU": "AUD",
        "BD": "BDT",
        "BH": "BHD",
        "BO": "BOB",
        "BR": "BRL",
        "CA": "CAD",
        "CH": "CHF",
        "CL": "CLP",
        "CN": "CNY",
        "CO": "COP",
        "CR": "CRC",
        "CZ": "CZK",
        "DK": "DKK",
        "DO": "DOP",
        "DZ": "DZD",
        "EG": "EGP",
        "GB": "GBP",
        "UK": "GBP",
        "GH": "GHS",
        "HK": "HKD",
        "HU": "HUF",
        "ID": "IDR",
        "IL": "ILS",
        "IN": "INR",
        "IS": "ISK",
        "JM": "JMD",
        "JO": "JOD",
        "JP": "JPY",
        "KE": "KES",
        "KR": "KRW",
        "KW": "KWD",
        "LK": "LKR",
        "MA": "MAD",
        "MX": "MXN",
        "MY": "MYR",
        "NG": "NGN",
        "NO": "NOK",
        "NZ": "NZD",
        "OM": "OMR",
        "PA": "USD",
        "PE": "PEN",
        "PH": "PHP",
        "PK": "PKR",
        "PL": "PLN",
        "PY": "PYG",
        "QA": "QAR",
        "RO": "RON",
        "SA": "SAR",
        "SE": "SEK",
        "SG": "SGD",
        "TH": "THB",
        "TR": "TRY",
        "TT": "TTD",
        "TW": "TWD",
        "UA": "UAH",
        "US": "USD",
        "UY": "UYU",
        "VN": "VND",
        "ZA": "ZAR",
    }
    ECB_SUPPORTED_CURRENCIES = {
        "AUD", "BGN", "BRL", "CAD", "CHF", "CNY", "CZK", "DKK", "GBP", "HKD",
        "HUF", "IDR", "ILS", "INR", "ISK", "JPY", "KRW", "MXN", "MYR", "NOK",
        "NZD", "PHP", "PLN", "RON", "SEK", "SGD", "THB", "TRY", "USD", "ZAR",
    }
    VALID_CURRENCY_CODES = ECB_SUPPORTED_CURRENCIES | {"EUR"}

    def __init__(self):
        self._lock = Lock()
        self._rates: dict[str, float] = {"EUR": 1.0}
        self._last_updated_utc: Optional[datetime] = None
        self._reference_date: Optional[str] = None

    async def convert_price_for_country(
            self,
            price: Optional[float],
            source_currency: Optional[str],
            country_code: Optional[str]
    ) -> tuple[Optional[float], Optional[str]]:
        """
        Convert price from source_currency to country currency.
        If target currency can't be resolved/conversion is unavailable, returns original.
        """
        target = self.country_to_currency(country_code)
        return await self.convert_price(
            price=price,
            source_currency=source_currency,
            target_currency=target,
        )

    async def convert_price(
            self,
            price: Optional[float],
            source_currency: Optional[str],
            target_currency: Optional[str],
    ) -> tuple[Optional[float], Optional[str]]:
        source = self._normalize_currency(source_currency)
        target = self._normalize_currency(target_currency)

        if price is None:
            return price, source
        if source is None:
            return self._to_float(price), source
        if target is None or not self.is_valid_currency(target):
            return self._to_float(price), source
        if source == target:
            return self._to_float(price), source

        await self._ensure_fresh_rates()
        converted = self._convert_using_cached_rates(self._to_float(price), source, target)
        if converted is None:
            return self._to_float(price), source

        return round(converted, 2), target

    def resolve_target_currency(
            self,
            country_code: Optional[str],
            preferred_currency: Optional[str] = None,
    ) -> Optional[str]:
        normalized_preferred = self._normalize_currency(preferred_currency)
        if normalized_preferred and normalized_preferred != "NONE" and self.is_valid_currency(normalized_preferred):
            return normalized_preferred
        return self.country_to_currency(country_code)

    def is_valid_currency(self, currency_code: Optional[str]) -> bool:
        normalized = self._normalize_currency(currency_code)
        if not normalized:
            return False
        return normalized in self.VALID_CURRENCY_CODES

    async def convert_filter_to_euros(
            self,
            value: Optional[float],
            source_country_code: Optional[str],
            source_currency: Optional[str] = None,
    ):
        source = self.resolve_target_currency(
            country_code=source_country_code,
            preferred_currency=source_currency,
        )
        if value is None or source is None:
            return value

        target = "EUR"
        if source == target:
            return self._to_float(value)

        await self._ensure_fresh_rates()
        converted = self._convert_using_cached_rates(self._to_float(value), source, target)
        if converted is None:
            return self._to_float(value)

        return round(converted, 2)

    def country_to_currency(self, country_code: Optional[str]) -> Optional[str]:
        if not country_code:
            return None
        normalized_country = country_code.strip().upper()
        if not normalized_country:
            return None
        if normalized_country in self.EUR_COUNTRY_CODES:
            return "EUR"
        return self.COUNTRY_TO_CURRENCY.get(normalized_country)

    async def _ensure_fresh_rates(self) -> None:
        with self._lock:
            needs_refresh = self._needs_refresh_locked()

        if not needs_refresh:
            return

        await asyncio.to_thread(self._refresh_rates_threadsafe)

    def _refresh_rates_threadsafe(self) -> None:
        with self._lock:
            if not self._needs_refresh_locked():
                return

            rates, reference_date = self._fetch_ecb_rates()
            self._rates = rates
            self._reference_date = reference_date
            self._last_updated_utc = datetime.now(timezone.utc)
            print(
                f"[INFO] Currency rates refreshed from ECB "
                f"(reference_date={self._reference_date}, total={len(self._rates)})"
            )

    def _needs_refresh_locked(self) -> bool:
        if self._last_updated_utc is None:
            return True

        now_utc = datetime.now(timezone.utc)
        latest_expected_update_utc = self._latest_expected_update_utc(now_utc)
        return self._last_updated_utc < latest_expected_update_utc

    def _latest_expected_update_utc(self, now_utc: datetime) -> datetime:
        """
        ECB reference rates are usually updated around 16:00 CET each working day.
        Cache is considered stale once we pass that daily publication boundary.
        """
        now_cet = now_utc.astimezone(self.CET)
        update_time_cet = now_cet.replace(hour=16, minute=0, second=0, microsecond=0)
        if now_cet < update_time_cet:
            update_time_cet -= timedelta(days=1)
        return update_time_cet.astimezone(timezone.utc)

    def _fetch_ecb_rates(self) -> tuple[dict[str, float], Optional[str]]:
        request = Request(
            self.ECB_DAILY_RATES_URL,
            headers={"User-Agent": "apprel-ml-currency-converter/1.0"},
        )
        with urlopen(request, timeout=10) as response:
            payload = response.read()

        root = ET.fromstring(payload)
        rates: dict[str, float] = {"EUR": 1.0}
        reference_date: Optional[str] = None

        for node in root.iter():
            time_attr = node.attrib.get("time")
            if time_attr and reference_date is None:
                reference_date = time_attr

            currency = node.attrib.get("currency")
            rate = node.attrib.get("rate")
            if not currency or not rate:
                continue

            normalized_currency = currency.strip().upper()
            try:
                rates[normalized_currency] = float(rate)
            except ValueError:
                continue

        if len(rates) <= 1:
            raise ValueError("ECB rates payload did not contain any currency rates")

        return rates, reference_date

    def _convert_using_cached_rates(self, amount: float, source: str, target: str) -> Optional[float]:
        source_rate = self._rates.get(source)
        target_rate = self._rates.get(target)

        if source == "EUR":
            amount_in_eur = amount
        elif source_rate:
            amount_in_eur = amount / source_rate
        else:
            return None

        if target == "EUR":
            return amount_in_eur
        if not target_rate:
            return None
        return amount_in_eur * target_rate

    @staticmethod
    def _normalize_currency(currency: Optional[str]) -> Optional[str]:
        if not currency:
            return None
        normalized = currency.strip().upper()
        return normalized if normalized else None

    @staticmethod
    def _to_float(value: float | int) -> float:
        return float(value)


currency_converter = CurrencyConverter()
