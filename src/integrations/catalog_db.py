from __future__ import annotations

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncEngine, async_sessionmaker, create_async_engine

from src.core.config import settings
from src.search.schemas.vectore_store_schemas import VectorStoreSnapshot


class CatalogDatabase:
    def __init__(self) -> None:
        self._settings = settings
        self._engine: AsyncEngine = build_engine()
        self._session_factory = build_session_factory(self._engine)

    async def get_latest_vector_store_snapshot(self) -> VectorStoreSnapshot | None:
        async with self._session_factory() as session:
            return await session.scalar(
                select(VectorStoreSnapshot).order_by(
                    VectorStoreSnapshot.created_at.desc(),
                    VectorStoreSnapshot.id.desc(),
                )
            )

    async def close(self) -> None:
        await self._engine.dispose()

    async def has_delivery_coverage_for_country(self, *, country_code: str) -> bool:
        normalized_country_code = country_code.strip().upper()
        if not normalized_country_code:
            return False

        async with self._session_factory() as session:
            return bool(
                await session.scalar(
                    text(
                        """
                        SELECT EXISTS (SELECT 1
                                       FROM program_delivery_coverage
                                       WHERE UPPER(country_code) = :country_code)
                        """
                    ),
                    {"country_code": normalized_country_code},
                )
            )

    async def list_delivery_coverage_feed_ids(self, *, country_code: str) -> list[int]:
        normalized_country_code = country_code.strip().upper()
        if not normalized_country_code:
            return []

        async with self._session_factory() as session:
            rows = await session.execute(
                text(
                    """
                    SELECT DISTINCT feed_id
                    FROM program_delivery_coverage
                    WHERE feed_id IS NOT NULL
                      AND UPPER(country_code) = :country_code
                    ORDER BY feed_id
                    """
                ),
                {"country_code": normalized_country_code},
            )

            feed_ids: list[int] = []
            for row in rows:
                raw_feed_id = row[0]
                if raw_feed_id is None:
                    continue
                feed_ids.append(int(raw_feed_id))
            return feed_ids

    async def get_product_by_id(self, *, product_id: str) -> dict | None:
        async with self._session_factory() as session:
            result = await session.execute(
                text(
                    """
                    SELECT name, description, color, categories, custom_attributes
                    FROM products
                    WHERE td_product_id = :product_id
                    """
                ),
                {"product_id": product_id},
            )
            row = result.mappings().first()
            if row is None:
                return None
            return dict(row)


def build_engine() -> AsyncEngine:
    return create_async_engine(
        settings.postgres_dsn_with_auth,
        pool_pre_ping=True,
        pool_size=settings.POSTGRES_POOL_SIZE,
        max_overflow=settings.POSTGRES_MAX_OVERFLOW,
    )


def build_session_factory(engine: AsyncEngine) -> async_sessionmaker:
    return async_sessionmaker(engine, expire_on_commit=False)
