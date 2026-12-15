from __future__ import annotations

import asyncio
import re
from datetime import datetime, timezone
from typing import Any

from src.core.config import settings
from src.search.embedder import FashionClipModel
from src.search.utils import image_feature_vector_dim, compose_query_embedding
from src.search.store import FaissSimilarityStore, SimilarityHit
from src.integrations.catalog_db import CatalogDatabase
from src.search.blob_vector_store import (
    AzureBlobVectorStoreClient,
    parse_blob_pointer,
)


class SimilaritySearchService:
    def __init__(self) -> None:
        self._settings = settings
        self._repository = CatalogDatabase()
        self._primary_model: FashionClipModel | None = None
        self._secondary_model: FashionClipModel | None = None
        self._blob_store = AzureBlobVectorStoreClient()
        self._store: FaissSimilarityStore | None = None
        self._snapshot_loaded_at: datetime | None = None
        self._is_initialized = False
        self._is_rotten = False

    async def initialize(self, is_reloading=False) -> None:
        if (
                self._is_initialized
                and self._snapshot_loaded_at is not None
                and not is_reloading
        ):
            return

        if self._primary_model is None:
            self._primary_model = await asyncio.to_thread(
                FashionClipModel,
                self._settings.FEATURE_EXTRACTOR_MODEL_NAME,
                self._settings.FEATURE_EXTRACTOR_DEVICE,
            )
        if self._secondary_model is None:
            self._secondary_model = await asyncio.to_thread(
                FashionClipModel,
                self._settings.FEATURE_EXTRACTOR_SECONDARY_MODEL_NAME,
                self._settings.FEATURE_EXTRACTOR_DEVICE,
            )
        print("[INFO] Text embedding models loaded.")

        latest_snapshot = await self._repository.get_latest_vector_store_snapshot()
        if latest_snapshot is None:
            raise ValueError("No vector store snapshot found in PostgreSQL")
        else:
            print("[INFO] Latest vector store snapshot found in PostgreSQL with id:", latest_snapshot.id)
        now = datetime.now(timezone.utc)

        snapshot_metadata = (
            latest_snapshot.snapshot_metadata
            if isinstance(latest_snapshot.snapshot_metadata, dict)
            else {}
        )
        blob_pointer = parse_blob_pointer(snapshot_metadata)
        if blob_pointer is not None:
            payload = await asyncio.to_thread(
                self._blob_store.download_payload_from_pointer,
                blob_pointer,
            )
            self._store = FaissSimilarityStore.from_bytes(payload)
            print(
                "[INFO] Similarity search service initialized with latest vector store snapshot loaded from blob storage")
        elif latest_snapshot.payload:
            self._store = FaissSimilarityStore.from_bytes(latest_snapshot.payload)
            print(
                "[INFO] Similarity search service initialized with latest vector store snapshot loaded from PostgreSQL payload")
        else:
            raise ValueError(
                "Latest vector snapshot has no blob pointer and no PostgreSQL payload"
            )
        self._snapshot_loaded_at = now
        self._is_initialized = True

    async def search(
            self,
            *,
            query_text: str,
            min_price: float | None = None,
            max_price: float | None = None,
            gender: str | None = None,
            color: str | None = None,
            country_code: str | None = None,
            top_k: int = settings.SIMILARITY_SEARCH_TOP_K,
    ) -> list[SimilarityHit]:
        await self.initialize()

        assert self._primary_model is not None
        assert self._secondary_model is not None
        assert self._store is not None
        normalized_query_text = _normalize_query_text(query_text)
        primary_text_embedding = await asyncio.to_thread(
            self._primary_model.embed_text,
            normalized_query_text,
        )
        secondary_text_embedding = await asyncio.to_thread(
            self._secondary_model.embed_text,
            normalized_query_text,
        )
        vector = compose_query_embedding(
            primary_text=primary_text_embedding,
            secondary_text=secondary_text_embedding,
            image_feature_dim=image_feature_vector_dim(self._settings.DEFAULT_PALETTE_SIZE),
            target_dimension=self._store.dimension,
        )
        allowed_feed_ids: set[int] | None = None
        normalized_country_code = _normalize_country_code(country_code)
        if normalized_country_code is not None:
            feed_ids = await self._repository.list_delivery_coverage_feed_ids(
                country_code=normalized_country_code
            )
            if not feed_ids:
                return []
            allowed_feed_ids = set(feed_ids)

        now = datetime.now(timezone.utc)
        assert self._snapshot_loaded_at is not None
        if (
                not self._is_rotten
                and (
                (now - self._snapshot_loaded_at).total_seconds() >= self._settings.VECTOR_STORE_ROTTEN_TIME_SECONDS)
        ):
            print("[DEBUG] Vector store is rotten, reloading in background...")
            self._is_rotten = True
            asyncio.create_task(self._reload_background())

        return self._store.search(
            query_vector=vector,
            top_k=top_k or self._settings.SIMILARITY_SEARCH_TOP_K,
            min_price=min_price,
            max_price=max_price,
            gender=gender,
            color=color,
            allowed_feed_ids=allowed_feed_ids,
        )

    async def get_metadata_by_index(self, vector_db_index: int) -> dict[str, Any] | None:
        await self.initialize()
        assert self._store is not None
        return self._store.get_metadata_by_index(vector_db_index=vector_db_index)

    async def get_product_metadata_by_product_id(self, product_id: str) -> dict[str, Any] | None:
        assert self._repository is not None
        product_metadata = await self._repository.get_product_by_id(product_id=product_id)
        return product_metadata

    async def close(self) -> None:
        await self._repository.close()

    async def has_delivery_coverage_for_country(self, *, country_code: str) -> bool:
        return await self._repository.has_delivery_coverage_for_country(country_code=country_code)

    async def _reload_background(self) -> None:
        await self.initialize(is_reloading=True)
        print("[DEBUG] Reloading the vector store is completed.")
        self._is_rotten = False


def _normalize_query_text(query_text: str) -> str:
    parsed = _parse_structured_query(query_text)
    if not parsed:
        return query_text.strip()

    ordered_fields = [
        ("name", "Name"),
        ("brand", "Brand"),
        ("category", "Categories"),
        ("gender", "Gender"),
        ("material", "Material"),
        ("color", "Color"),
        ("size", "Size"),
        ("style", "Style"),
        ("season", "Season"),
        ("pattern", "Pattern"),
        ("fit", "Fit"),
        ("price", "Price"),
        ("currency", "Currency"),
        ("availability", "Availability"),
        ("country_code", "Country"),
        ("program_name", "Program"),
        ("description", "Description"),
        ("custom", "Custom Attributes"),
    ]
    normalized_text = " | ".join(
        f"{label}: {parsed.get(field, 'Unknown')}" for field, label in ordered_fields
    )
    return normalized_text


def _parse_structured_query(query_text: str) -> dict[str, str]:
    alias_map = {
        "name": "name",
        "brand": "brand",
        "category": "category",
        "categories": "category",
        "gender": "gender",
        "material": "material",
        "color": "color",
        "colour": "color",
        "size": "size",
        "style": "style",
        "season": "season",
        "pattern": "pattern",
        "fit": "fit",
        "price": "price",
        "currency": "currency",
        "availability": "availability",
        "country": "country_code",
        "country_code": "country_code",
        "program": "program_name",
        "program_name": "program_name",
        "description": "description",
        "custom": "custom",
        "custom_attributes": "custom",
    }

    parsed: dict[str, str] = {}
    segments = re.split(r"[|\n]", query_text)
    for segment in segments:
        if ":" not in segment:
            continue
        raw_key, raw_value = segment.split(":", 1)
        key = raw_key.strip().lower()
        value = raw_value.strip()
        if not key or not value:
            continue
        normalized_key = alias_map.get(key)
        if normalized_key:
            parsed[normalized_key] = value

    return parsed


def _normalize_country_code(value: str | None) -> str | None:
    if value is None:
        return None
    normalized = value.strip().upper()
    return normalized or None


# Global instance
search_engine = SimilaritySearchService()
