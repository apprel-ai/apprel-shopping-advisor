from typing import List
import hashlib
from src.api.schemas.common import SmartPick
from src.integrations.anthropic.gateway import anthropic_client
from src.integrations.cache_manager import cache
from src.integrations.currency import currency_converter
from src.search.engine import search_engine
from src.core.config import settings


async def _convert_price_by_country_code(
        price: float | None,
        currency: str | None,
        country_code: str | None,
        preferred_currency: str | None = None,
) -> tuple[float | None, str | None]:
    """Convert a product price into the selected country's currency."""
    target_currency = currency_converter.resolve_target_currency(
        country_code=country_code,
        preferred_currency=preferred_currency,
    )
    return await currency_converter.convert_price(
        price=price,
        source_currency=currency,
        target_currency=target_currency,
    )


async def _convert_filter_to_euros(
        value: float | None,
        source_country_code: str | None,
        source_currency: str | None = None,
) -> float | None:
    """Convert a price filter value into euros for similarity search."""
    return await currency_converter.convert_filter_to_euros(
        value=value,
        source_country_code=source_country_code,
        source_currency=source_currency,
    )


async def generate_chat_response(
        user_id: str,
        chat: List[dict],
        gender: str = None,
        min_price: float = None,
        max_price: float = None,
        country_code: str | None = None,
        currency: str | None = None,
):
    """Generate a chat response based on user input and preferences."""

    country_code = settings.DEFAULT_COUNTRY_CODE if country_code is None else country_code
    currency = settings.DEFAULT_CURRENCY if currency is None else currency
    gender = settings.DEFAULT_GENDER if gender is None else gender

    # Check if country code is provided and if we have delivery coverage for that country
    has_coverage = await search_engine.has_delivery_coverage_for_country(country_code=country_code)
    if not has_coverage:
        print(f"[WARNING] ID-{user_id}: No delivery coverage for country code {country_code}")
        return [], [], "", "no_delivery_coverage"

    queries, detected_min_price, detected_max_price, detected_gender, detected_currency, reasoning, status = anthropic_client.get_chat_response(
        user_id=user_id,
        chat=chat
    )
    if status != "ok" or not queries:
        return [], [], "", status

    if detected_min_price:
        print(f"[DEBUG] ID-{user_id}: Detected min price from chat: {detected_min_price}")
        min_price = detected_min_price
    if detected_max_price:
        print(f"[DEBUG] ID-{user_id}: Detected max price from chat: {detected_max_price}")
        max_price = detected_max_price
    if detected_gender:
        print(f"[DEBUG] ID-{user_id}: Detected gender from chat: {detected_gender}")
        gender = detected_gender
    if detected_currency:
        print(f"[DEBUG] ID-{user_id}: Detected currency from chat: {detected_currency}")
        currency = detected_currency

    converted_min_price = await _convert_filter_to_euros(
        value=min_price,
        source_country_code=country_code,
        source_currency=currency,
    ) if min_price is not None else None

    converted_max_price = await _convert_filter_to_euros(
        value=max_price,
        source_country_code=country_code,
        source_currency=currency,
    ) if max_price is not None else None

    if len(queries) > 1:
        print(f"[DEBUG] ID-{user_id}: Outfit suggestions detected from chat: {queries}")

        chat_picks = []
        for query in queries:
            try:
                matches = await search_engine.search(
                    query_text=query,
                    gender=gender,
                    min_price=converted_min_price,
                    max_price=converted_max_price,
                    country_code=country_code,
                    top_k=settings.CHAT_RESPONSE_TOP_K * 5  # Multiply the top K count to avoid recurrent results
                )

                for i, match in enumerate(matches):
                    if match.metadata.get("image_url") not in [pick.get("image_url") for pick in
                                                               chat_picks] and match.metadata.get("name") not in [
                        pick.get("product_name") for pick in chat_picks]:
                        converted_price, converted_currency = await _convert_price_by_country_code(
                            price=match.metadata.get("price"),
                            currency=match.metadata.get("currency"),
                            country_code=country_code,
                            preferred_currency=currency,
                        )
                        chat_picks.append(SmartPick(
                            query=query,
                            product_url=match.metadata.get("product_url"),
                            image_url=match.metadata.get("image_url"),
                            brand=match.metadata.get("brand"),
                            color=match.metadata.get("color"),
                            price=converted_price,
                            currency=converted_currency,
                            program_name=match.metadata.get("program_name"),
                            product_name=match.metadata.get("name"),
                            details=match.metadata.get("details"),
                            reasoning=None,
                            match_score=None
                        ).to_dict())

                        # Hash query to store results in cache for further requests
                        query_bytes = query.encode()
                        query_hash_object = hashlib.sha256(query_bytes)
                        query_hash = query_hash_object.hexdigest()
                        cache_key = f"picks_{user_id}_{query_hash}"
                        cache.set(cache_key, (matches, i + 1, country_code, currency))
                        break
            except Exception as e:
                print(f"[WARNING] ID-{user_id}: Similarity match not found: {e}")
                return [], query, reasoning, "no_matching_result"
    else:
        print(f"[DEBUG] ID-{user_id}: Single product suggestion detected from chat: {queries[0]}")

        chat_picks = []
        try:
            matches = await search_engine.search(
                query_text=queries[0],
                gender=gender,
                min_price=converted_min_price,
                max_price=converted_max_price,
                country_code=country_code,
                top_k=settings.CHAT_RESPONSE_TOP_K * 5  # Multiply the top K count to avoid recurrent results
            )

            for i, match in enumerate(matches):
                if match.metadata.get("image_url") not in [pick.get("image_url") for pick in
                                                           chat_picks] and match.metadata.get("name") not in [
                    pick.get("product_name") for pick in chat_picks]:
                    converted_price, converted_currency = await _convert_price_by_country_code(
                        price=match.metadata.get("price"),
                        currency=match.metadata.get("currency"),
                        country_code=country_code,
                        preferred_currency=currency,
                    )
                    chat_picks.append(SmartPick(
                        query=queries[0],
                        product_url=match.metadata.get("product_url"),
                        image_url=match.metadata.get("image_url"),
                        brand=match.metadata.get("brand"),
                        color=match.metadata.get("color"),
                        price=converted_price,
                        currency=converted_currency,
                        program_name=match.metadata.get("program_name"),
                        product_name=match.metadata.get("name"),
                        details=match.metadata.get("details"),
                        reasoning=None,
                        match_score=None
                    ).to_dict())
                if len(chat_picks) >= settings.CHAT_RESPONSE_TOP_K:
                    # Hash query to store results in cache for further requests
                    query_bytes = queries[0].encode()
                    query_hash_object = hashlib.sha256(query_bytes)
                    query_hash = query_hash_object.hexdigest()
                    cache_key = f"picks_{user_id}_{query_hash}"
                    cache.set(cache_key, (matches, i + 1, country_code, currency))
                    break
        except Exception as e:
            print(f"[WARNING] ID-{user_id}: Similarity match not found: {e}")
            return [], queries[0], reasoning, "no_matching_result"

    if chat_picks:
        return chat_picks, queries, reasoning, "ok"
    else:
        return chat_picks, queries, reasoning, "no_matching_result"


async def generate_show_more_response(
        user_id: str,
        query: str
):
    """Generate a show more response based on user input and preferences."""

    # Hash query to store results in cache for further requests
    query_bytes = query.encode()
    query_hash_object = hashlib.sha256(query_bytes)
    query_hash = query_hash_object.hexdigest()
    cache_key = f"picks_{user_id}_{query_hash}"

    if cache.get(cache_key):
        matches, counter, country_code, currency = cache.get(cache_key)
    else:
        return [], "no_matching_result"

    if not matches:
        return [], "no_matching_result"

    chat_picks = []
    try:
        for i in range(counter, len(matches)):
            match = matches[i]
            if match.metadata.get("image_url") not in [pick.get("image_url") for pick in
                                                       chat_picks] and match.metadata.get("name") not in [
                pick.get("product_name") for pick in chat_picks]:
                converted_price, converted_currency = await _convert_price_by_country_code(
                    price=match.metadata.get("price"),
                    currency=match.metadata.get("currency"),
                    country_code=country_code,
                    preferred_currency=currency,
                )
                chat_picks.append(SmartPick(
                    query=query,
                    product_url=match.metadata.get("product_url"),
                    image_url=match.metadata.get("image_url"),
                    brand=match.metadata.get("brand"),
                    color=match.metadata.get("color"),
                    price=converted_price,
                    currency=converted_currency,
                    program_name=match.metadata.get("program_name"),
                    product_name=match.metadata.get("name"),
                    details=match.metadata.get("details"),
                    reasoning=None,
                    match_score=None
                ).to_dict())
            if len(chat_picks) >= settings.CHAT_RESPONSE_TOP_K:
                # Hash query to store results in cache for further requests
                query_bytes = query.encode()
                query_hash_object = hashlib.sha256(query_bytes)
                query_hash = query_hash_object.hexdigest()
                cache_key = f"picks_{user_id}_{query_hash}"
                cache.set(cache_key, (matches, i + 1, country_code, currency))
                break
            if i == len(matches) - 1:
                cache.delete(cache_key)
                break
    except Exception as e:
        cache.delete(cache_key)
        print(f"[WARNING] ID-{user_id}: Similarity match not found: {e}")
        return [], "no_matching_result"

    if chat_picks:
        return chat_picks, "ok"
    else:
        cache.delete(cache_key)
        return chat_picks, "no_matching_result"


async def generate_complete_response(
        user_id: str,
        query: str,
        gender: str = None,
        min_price: float = None,
        max_price: float = None,
        country_code: str | None = None,
        currency: str | None = None
):
    """Suggest complementary products based on user's wardrobe and a query"""

    country_code = settings.DEFAULT_COUNTRY_CODE if country_code is None else country_code
    currency = settings.DEFAULT_CURRENCY if currency is None else currency
    gender = settings.DEFAULT_GENDER if gender is None else gender

    # Check if country code is provided and if we have delivery coverage for that country
    has_coverage = await search_engine.has_delivery_coverage_for_country(country_code=country_code)
    if not has_coverage:
        print(f"[WARNING] ID-{user_id}: No delivery coverage for country code {country_code}")
        return [], "no_delivery_coverage"

    queries, status = anthropic_client.get_complement_response(
        user_id=user_id,
        query=query
    )
    if status != "ok":
        return [], status

    converted_min_price = await _convert_filter_to_euros(
        value=min_price,
        source_country_code=country_code,
        source_currency=currency,
    ) if min_price is not None else None

    converted_max_price = await _convert_filter_to_euros(
        value=max_price,
        source_country_code=country_code,
        source_currency=currency,
    ) if max_price is not None else None

    complementary_picks = []
    for query in queries:
        try:
            matches = await search_engine.search(
                query_text=query,
                gender=gender,
                min_price=converted_min_price,
                max_price=converted_max_price,
                country_code=country_code,
                top_k=settings.CHAT_RESPONSE_TOP_K * 5  # Multiply the top K count to avoid recurrent results
            )
            for i, match in enumerate(matches):
                if match.metadata.get("image_url") not in [pick.get("image_url") for pick in
                                                           complementary_picks] and match.metadata.get("name") not in [
                    pick.get("product_name") for pick in complementary_picks]:
                    converted_price, converted_currency = await _convert_price_by_country_code(
                        price=match.metadata.get("price"),
                        currency=match.metadata.get("currency"),
                        country_code=country_code,
                        preferred_currency=currency,
                    )
                    complementary_picks.append(SmartPick(
                        query=query,
                        product_url=match.metadata.get("product_url"),
                        image_url=match.metadata.get("image_url"),
                        brand=match.metadata.get("brand"),
                        color=match.metadata.get("color"),
                        price=converted_price,
                        currency=converted_currency,
                        program_name=match.metadata.get("program_name"),
                        product_name=match.metadata.get("name"),
                        details=match.metadata.get("details"),
                        reasoning=None,
                        match_score=None
                    ).to_dict())
                if len(complementary_picks) >= settings.CHAT_RESPONSE_TOP_K:
                    # Hash query to store results in cache for further requests
                    query_bytes = query.encode()
                    query_hash_object = hashlib.sha256(query_bytes)
                    query_hash = query_hash_object.hexdigest()
                    cache_key = f"picks_{user_id}_{query_hash}"
                    cache.set(cache_key, (matches, i + 1, country_code, currency))
                    break
        except Exception as e:
            print(f"[WARNING] ID-{user_id}: Similarity match not found: {e}")
            return [], "no_matching_result"

    if complementary_picks:
        return complementary_picks, "ok"
    else:
        return [], "no_matching_result"


async def generate_complete_raw_response(
        user_id: str,
        item_id: str
):
    """Suggest complementary products based on given raw product id"""
    try:
        target_item = await search_engine.get_product_metadata_by_product_id(product_id=item_id)
        if not target_item:
            print(f"[WARNING] ID-{user_id}: Target item not found: {item_id}")
            return [], "target_item_not_found"

        queries, status = anthropic_client.get_complement_raw_response(user_id, target_item)

        if status != "ok" or not queries:
            return [], status

        complementary_picks = []
        for query in queries:
            try:
                matches = await search_engine.search(
                    query_text=query,
                    top_k=settings.CHAT_RESPONSE_TOP_K * 5  # Multiply the top K count to avoid recurrent results
                )
                match = matches[0] if matches else None
                if match.metadata.get("image_url") not in [pick.get("image_url") for pick in complementary_picks] and match.metadata.get(
                    "name") not in [
                    pick.get("product_name") for pick in complementary_picks]:
                    converted_price, converted_currency = await _convert_price_by_country_code(
                        price=match.metadata.get("price"),
                        currency=match.metadata.get("currency"),
                        country_code=settings.DEFAULT_COUNTRY_CODE,
                        preferred_currency=settings.DEFAULT_CURRENCY,
                    )
                    complementary_picks.append(SmartPick(
                        query=query,
                        product_url=match.metadata.get("product_url"),
                        image_url=match.metadata.get("image_url"),
                        brand=match.metadata.get("brand"),
                        color=match.metadata.get("color"),
                        price=converted_price,
                        currency=converted_currency,
                        program_name=match.metadata.get("program_name"),
                        product_name=match.metadata.get("name"),
                        details=match.metadata.get("details"),
                        reasoning=None,
                        match_score=None
                    ).to_dict())

                    # Hash query to store results in cache for further requests
                    query_bytes = query.encode()
                    query_hash_object = hashlib.sha256(query_bytes)
                    query_hash = query_hash_object.hexdigest()
                    cache_key = f"picks_{user_id}_{query_hash}"
                    cache.set(cache_key, (matches, 1, settings.DEFAULT_COUNTRY_CODE, settings.DEFAULT_CURRENCY))
            except Exception as e:
                print(f"[WARNING] ID-{user_id}: Similarity match not found: {e}")
                return [], "no_matching_result"

        if complementary_picks:
            return complementary_picks, "ok"
        else:
            return [], "no_matching_result"
    except Exception as e:
        print(f"[ERROR] ID-{user_id}: Error generating complete raw response: {e}")
        return [], "error_generating_complete_raw_response"


async def generate_refine_response(
        user_id: str,
        refine_item_id: str,
        outfit_item_ids: list[str]
):
    """Suggest refined products based on a specific item in the outfit"""
    try:
        refine_item = await search_engine.get_product_metadata_by_product_id(product_id=refine_item_id)
        if not refine_item:
            print(f"[WARNING] ID-{user_id}: Refine item not found: {refine_item_id}")
            return [], "refine_item_not_found"

        outfit_items = []
        for item_id in outfit_item_ids:
            item_metadata = await search_engine.get_product_metadata_by_product_id(product_id=item_id)
            if item_metadata:
                outfit_items.append(item_metadata)
            else:
                print(f"[WARNING] ID-{user_id}: Outfit item not found: {item_id}")
        if not outfit_items:
            print(f"[WARNING] ID-{user_id}: No valid outfit items found for refinement")
            return [], "no_valid_outfit_items"

        refined_query, status = anthropic_client.get_refine_response(
            user_id=user_id,
            refine_item=refine_item,
            outfit_items=outfit_items
        )

        if status != "ok" or not refined_query:
            return [], status

        country_code = settings.DEFAULT_COUNTRY_CODE
        currency = settings.DEFAULT_CURRENCY

        refined_picks = []
        try:
            matches = await search_engine.search(
                query_text=refined_query,
                top_k=settings.CHAT_RESPONSE_TOP_K * 5  # Multiply the top K count to avoid recurrent results
            )
            for i, match in enumerate(matches):
                if match.metadata.get("image_url") not in [pick.get("image_url") for pick in
                                                           refined_picks] and match.metadata.get(
                    "name") not in [
                    pick.get("product_name") for pick in refined_picks]:
                    converted_price, converted_currency = await _convert_price_by_country_code(
                        price=match.metadata.get("price"),
                        currency=match.metadata.get("currency"),
                        country_code=country_code,
                        preferred_currency=currency,
                    )
                    refined_picks.append(SmartPick(
                        query=refined_query,
                        product_url=match.metadata.get("product_url"),
                        image_url=match.metadata.get("image_url"),
                        brand=match.metadata.get("brand"),
                        color=match.metadata.get("color"),
                        price=converted_price,
                        currency=converted_currency,
                        program_name=match.metadata.get("program_name"),
                        product_name=match.metadata.get("name"),
                        details=match.metadata.get("details"),
                        reasoning=None,
                        match_score=None
                    ).to_dict())
                if len(refined_picks) >= settings.CHAT_RESPONSE_TOP_K:
                    # Hash query to store results in cache for further requests
                    query_bytes = refined_query.encode()
                    query_hash_object = hashlib.sha256(query_bytes)
                    query_hash = query_hash_object.hexdigest()
                    cache_key = f"picks_{user_id}_{query_hash}"
                    cache.set(cache_key, (matches, i + 1, country_code, currency))
                    break
        except Exception as e:
            print(f"[WARNING] ID-{user_id}: Refined pick match not found: {e}")
            return [], "no_matching_result"

        if refined_picks:
            return refined_picks, "ok"
        else:
            return [], "no_matching_result"
    except Exception as e:
        print(f"[ERROR] ID-{user_id}: Error refining outfit: {e}")
        return [], "error_refining_outfit"
