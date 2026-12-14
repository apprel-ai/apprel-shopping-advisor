from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import (
    DateTime,
    Float,
    Index,
    Integer,
    LargeBinary,
    String,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from src.search.schemas.base import Base


class VectorStoreSnapshot(Base):
    __tablename__ = "vector_store_snapshots"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
    index_format: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        server_default=text("'faiss-pickle-v1'"),
    )
    vector_dimension: Mapped[int] = mapped_column(Integer, nullable=False)
    indexed_products_count: Mapped[int] = mapped_column(Integer, nullable=False)
    image_weight: Mapped[float] = mapped_column(Float, nullable=False)
    text_weight: Mapped[float] = mapped_column(Float, nullable=False)
    min_cross_modal_similarity: Mapped[float] = mapped_column(Float, nullable=False)
    included_feed_ids: Mapped[list[Any]] = mapped_column(
        JSONB,
        nullable=False,
        server_default=text("'[]'::jsonb"),
    )
    included_country_codes: Mapped[list[Any]] = mapped_column(
        JSONB,
        nullable=False,
        server_default=text("'[]'::jsonb"),
    )
    snapshot_metadata: Mapped[dict[str, Any]] = mapped_column(
        JSONB,
        nullable=False,
        server_default=text("'{}'::jsonb"),
    )
    payload: Mapped[bytes] = mapped_column(LargeBinary, nullable=False)

    __table_args__ = (
        Index("ix_vector_store_snapshots_created_at", "created_at"),
    )
