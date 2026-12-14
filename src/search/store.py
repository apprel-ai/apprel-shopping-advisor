from __future__ import annotations

import pickle
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np

try:
    import faiss  # type: ignore
except ImportError:  # pragma: no cover - validated at runtime
    faiss = None


def build_combined_embedding(
    extracted_attributes: dict[str, Any],
    *,
    text_weight: float = 0.85,
    image_weight: float = 0.15,
    min_cross_modal_similarity: float = -0.05,
) -> list[float] | None:
    embeddings = extracted_attributes.get("embeddings")
    if not isinstance(embeddings, dict):
        return None

    text_vector = _to_vector(embeddings.get("text"))
    image_vector = _to_vector(embeddings.get("image"))
    if text_vector is None and image_vector is None:
        return None

    if text_vector is not None and image_vector is not None:
        if text_vector.shape[0] != image_vector.shape[0]:
            raise ValueError("Text and image embedding dimensions do not match")

        effective_text_weight = max(0.0, float(text_weight))
        effective_image_weight = max(0.0, float(image_weight))
        if effective_text_weight == 0 and effective_image_weight == 0:
            effective_text_weight = 1.0

        similarity = float(np.dot(text_vector, image_vector))
        if similarity < float(min_cross_modal_similarity):
            # If modalities strongly disagree, keep image signal but down-weight it.
            effective_image_weight = min(effective_image_weight, 0.05)

        weight_sum = effective_text_weight + effective_image_weight
        combined = (
            (text_vector * effective_text_weight) + (image_vector * effective_image_weight)
        ) / weight_sum
        return _normalize_vector(combined).tolist()

    if text_vector is not None:
        return text_vector.tolist()
    return image_vector.tolist() if image_vector is not None else None


@dataclass(slots=True)
class SimilarityHit:
    vector_db_index: int
    score: float
    feed_id: int | None
    td_product_id: str | None
    product_url: str | None
    details: str | None
    metadata: dict[str, Any]


class FaissSimilarityStore:
    def __init__(
        self,
        *,
        index: Any,
        vectors: list[list[float]] | None,
        metadata_by_index: dict[int, dict[str, Any]],
        path: Path | None,
        next_vector_index: int,
    ) -> None:
        _require_faiss()

        self._index = index
        self._vectors = vectors
        self._metadata_by_index = metadata_by_index
        self._path = path
        self._next_vector_index = next_vector_index
        self._vector_index_by_td_product_id: dict[str, int] = {}
        for index, metadata in self._metadata_by_index.items():
            td_product_id = _as_str(metadata.get("td_product_id"))
            if td_product_id:
                self._vector_index_by_td_product_id[td_product_id] = int(index)

    @property
    def dimension(self) -> int:
        return int(self._index.d)

    @property
    def size(self) -> int:
        return int(self._index.ntotal)

    @property
    def metadata_by_index(self) -> dict[int, dict[str, Any]]:
        return dict(self._metadata_by_index)

    @property
    def included_feed_ids(self) -> list[int]:
        values = {
            int(feed_id)
            for metadata in self._metadata_by_index.values()
            for feed_id in [metadata.get("feed_id")]
            if _as_int(feed_id) is not None
        }
        return sorted(values)

    @property
    def included_country_codes(self) -> list[str]:
        values = {
            country_code.upper()
            for metadata in self._metadata_by_index.values()
            for country_code in [_as_str(metadata.get("country_code"))]
            if country_code
        }
        return sorted(values)

    @classmethod
    def create(cls, *, dimension: int) -> FaissSimilarityStore:
        _require_faiss()
        if dimension <= 0:
            raise ValueError("Dimension must be positive")
        return cls(
            index=faiss.IndexFlatIP(dimension),
            vectors=None,
            metadata_by_index={},
            path=None,
            next_vector_index=0,
        )

    @classmethod
    def load_or_create(
        cls,
        *,
        path: str | Path,
        dimension: int | None = None,
    ) -> FaissSimilarityStore:
        _require_faiss()

        target_path = Path(path)
        if target_path.exists():
            with target_path.open("rb") as stream:
                payload = pickle.load(stream)

            store = cls._from_payload(payload=payload, path=target_path)

            if dimension is not None and store.dimension != dimension:
                raise ValueError(
                    f"Existing FAISS dimension ({store.dimension}) does not match expected ({dimension})"
                )

            return store

        if dimension is None or dimension <= 0:
            raise ValueError("Dimension must be provided when creating a new FAISS store")

        return cls.create(dimension=dimension)._with_path(target_path)

    @classmethod
    def from_bytes(cls, payload_bytes: bytes) -> FaissSimilarityStore:
        if not isinstance(payload_bytes, (bytes, bytearray)):
            raise ValueError("Serialized FAISS payload must be bytes")
        payload = pickle.loads(payload_bytes)
        return cls._from_payload(payload=payload, path=None)

    def to_bytes(self) -> bytes:
        return pickle.dumps(self._to_payload(include_vectors=False))

    def add(self, vector: list[float] | np.ndarray, metadata: dict[str, Any]) -> int:
        normalized = _normalize_vector(vector)
        if normalized.shape[0] != self.dimension:
            raise ValueError(
                f"Embedding dimension mismatch: got {normalized.shape[0]}, expected {self.dimension}"
            )

        self._index.add(normalized.reshape(1, -1))

        vector_db_index = self._next_vector_index
        self._next_vector_index += 1
        if self._vectors is not None:
            self._vectors.append(normalized.tolist())
        self._metadata_by_index[vector_db_index] = metadata
        td_product_id = _as_str(metadata.get("td_product_id"))
        if td_product_id:
            self._vector_index_by_td_product_id[td_product_id] = vector_db_index
        return vector_db_index

    def get_vector_db_index(self, td_product_id: str | None) -> int | None:
        if not td_product_id:
            return None
        return self._vector_index_by_td_product_id.get(td_product_id)

    def update_metadata(self, *, vector_db_index: int, metadata: dict[str, Any]) -> None:
        self._metadata_by_index[vector_db_index] = metadata
        td_product_id = _as_str(metadata.get("td_product_id"))
        if td_product_id:
            self._vector_index_by_td_product_id[td_product_id] = vector_db_index

    def save(self) -> None:
        _require_faiss()

        if self._path is None:
            raise ValueError("Cannot save to file: store path is not configured")
        self.dump_to_path(self._path)

    def dump_to_path(self, path: str | Path) -> None:
        target_path = Path(path)
        target_path.parent.mkdir(parents=True, exist_ok=True)
        payload = self._to_payload(include_vectors=False)
        with target_path.open("wb") as stream:
            pickle.dump(payload, stream, protocol=pickle.HIGHEST_PROTOCOL)

    def search(
        self,
        *,
        query_vector: list[float] | np.ndarray,
        top_k: int,
        min_price: float | None = None,
        max_price: float | None = None,
        gender: str | None = None,
        color: str | None = None,
        allowed_feed_ids: set[int] | None = None,
    ) -> list[SimilarityHit]:
        if top_k <= 0 or self.size == 0:
            return []

        normalized_query = _normalize_vector(query_vector)
        if normalized_query.shape[0] != self.dimension:
            raise ValueError(
                f"Query dimension mismatch: got {normalized_query.shape[0]}, expected {self.dimension}"
            )

        selected_indices = self._select_indices(
            min_price=min_price,
            max_price=max_price,
            gender=gender,
            color=color,
            allowed_feed_ids=allowed_feed_ids,
        )
        if not selected_indices:
            return []

        candidate_count = len(selected_indices)
        k = min(top_k, candidate_count)
        query_batch = normalized_query.reshape(1, -1).astype(np.float32)

        if candidate_count == self.size:
            scores, positions = self._index.search(query_batch, k)
            return self._to_hits(positions[0], scores[0])

        if self._vectors is not None and len(self._vectors) >= self.size:
            candidate_vectors = np.asarray(
                [self._vectors[index] for index in selected_indices],
                dtype=np.float32,
            )
        else:
            candidate_vectors = np.empty((candidate_count, self.dimension), dtype=np.float32)
            for position, index in enumerate(selected_indices):
                candidate_vectors[position] = np.asarray(
                    self._index.reconstruct(int(index)),
                    dtype=np.float32,
                )
        temp_index = faiss.IndexFlatIP(self.dimension)
        temp_index.add(candidate_vectors)
        scores, positions = temp_index.search(query_batch, k)

        hits: list[SimilarityHit] = []
        for position, score in zip(positions[0], scores[0], strict=True):
            if int(position) < 0:
                continue
            vector_db_index = selected_indices[int(position)]
            metadata = self._metadata_by_index.get(vector_db_index, {})
            hits.append(
                SimilarityHit(
                    vector_db_index=vector_db_index,
                    score=float(score),
                    feed_id=_as_int(metadata.get("feed_id")),
                    td_product_id=_as_str(metadata.get("td_product_id")),
                    product_url=_as_str(metadata.get("product_url")),
                    details=_as_str(metadata.get("details")),
                    metadata=metadata,
                )
            )
        return hits

    def get_metadata_by_index(self, vector_db_index: int) -> dict[str, Any] | None:
        return self._metadata_by_index.get(vector_db_index, {})

    def _to_hits(self, positions: Any, scores: Any) -> list[SimilarityHit]:
        hits: list[SimilarityHit] = []
        for position, score in zip(positions, scores, strict=True):
            vector_db_index = int(position)
            if vector_db_index < 0:
                continue
            metadata = self._metadata_by_index.get(vector_db_index, {})
            hits.append(
                SimilarityHit(
                    vector_db_index=vector_db_index,
                    score=float(score),
                    feed_id=_as_int(metadata.get("feed_id")),
                    td_product_id=_as_str(metadata.get("td_product_id")),
                    product_url=_as_str(metadata.get("product_url")),
                    details=_as_str(metadata.get("details")),
                    metadata=metadata,
                )
            )
        return hits

    def _select_indices(
        self,
        *,
        min_price: float | None,
        max_price: float | None,
        gender: str | None,
        color: str | None,
        allowed_feed_ids: set[int] | None,
    ) -> list[int]:
        min_price_value = _as_float(min_price)
        max_price_value = _as_float(max_price)
        gender_filter = _normalize_filter_value(gender)
        color_filter = _normalize_filter_value(color)
        feed_id_filter = set(allowed_feed_ids or [])

        if min_price_value is not None and max_price_value is not None and min_price_value > max_price_value:
            return []

        if (
            min_price_value is None
            and max_price_value is None
            and gender_filter is None
            and color_filter is None
            and not feed_id_filter
        ):
            return [index for index in range(self.size)]

        selected: list[int] = []
        for index in range(self.size):
            metadata = self._metadata_by_index.get(index)
            if metadata is None:
                continue
            price_value = _as_float(metadata.get("price_in_euros"))
            if min_price_value is not None and (price_value is None or price_value < min_price_value):
                continue
            if max_price_value is not None and (price_value is None or price_value > max_price_value):
                continue
            metadata_gender = _normalize_filter_value(metadata.get("gender"))
            if gender_filter is not None and metadata_gender != gender_filter:
                continue
            metadata_color = _normalize_filter_value(metadata.get("color"))
            if color_filter is not None and metadata_color != color_filter:
                continue
            metadata_feed_id = _as_int(metadata.get("feed_id"))
            if feed_id_filter and (metadata_feed_id is None or metadata_feed_id not in feed_id_filter):
                continue
            selected.append(index)
        return selected

    def _to_payload(self, *, include_vectors: bool) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "version": 1,
            "dimension": self.dimension,
            "next_vector_index": self._next_vector_index,
            "metadata_by_index": self._metadata_by_index,
            "index_bytes": faiss.serialize_index(self._index).tobytes(),
        }
        if include_vectors and self._vectors is not None:
            payload["vectors"] = self._vectors
        return payload

    @classmethod
    def _from_payload(
        cls,
        *,
        payload: dict[str, Any],
        path: Path | None,
    ) -> FaissSimilarityStore:
        serialized_index = payload.get("index_bytes")
        if not isinstance(serialized_index, (bytes, bytearray)):
            raise ValueError("Invalid FAISS payload: missing serialized index")

        index = faiss.deserialize_index(np.frombuffer(serialized_index, dtype=np.uint8))

        vectors = payload.get("vectors")
        vectors_list: list[list[float]] | None = None
        if isinstance(vectors, list):
            vectors_list = vectors
        elif isinstance(vectors, tuple):
            vectors_list = list(vectors)
        elif hasattr(vectors, "tolist"):
            try:
                candidate = vectors.tolist()
            except Exception:  # pragma: no cover - defensive normalization
                candidate = None
            if isinstance(candidate, list):
                vectors_list = candidate

        metadata_by_index_raw = payload.get("metadata_by_index")
        if not isinstance(metadata_by_index_raw, dict):
            raise ValueError("Invalid FAISS payload: metadata_by_index must be a dict")

        metadata_by_index: dict[int, dict[str, Any]] = {}
        for key, value in metadata_by_index_raw.items():
            if not isinstance(value, dict):
                continue
            metadata_by_index[int(key)] = value

        vector_count_fallback = len(vectors_list) if isinstance(vectors_list, list) else len(metadata_by_index)
        next_vector_index = int(payload.get("next_vector_index", vector_count_fallback))
        return cls(
            index=index,
            vectors=vectors_list,
            metadata_by_index=metadata_by_index,
            path=path,
            next_vector_index=next_vector_index,
        )

    def _with_path(self, path: Path) -> FaissSimilarityStore:
        self._path = path
        return self


def _to_vector(value: Any) -> np.ndarray | None:
    if not isinstance(value, list) or not value:
        return None
    try:
        vector = np.asarray(value, dtype=np.float32)
    except (TypeError, ValueError):
        return None
    if vector.ndim != 1 or vector.size == 0:
        return None
    if not np.isfinite(vector).all():
        return None
    return _normalize_vector(vector)


def _normalize_vector(value: list[float] | np.ndarray) -> np.ndarray:
    vector = np.asarray(value, dtype=np.float32)
    if vector.ndim != 1 or vector.size == 0:
        raise ValueError("Embedding must be a non-empty 1D vector")
    norm = float(np.linalg.norm(vector))
    if norm > 0:
        vector = vector / norm
    return vector.astype(np.float32)


def _as_float(value: Any) -> float | None:
    if value is None:
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _as_int(value: Any) -> int | None:
    if value is None:
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _as_str(value: Any) -> str | None:
    if value is None:
        return None
    if isinstance(value, str):
        return value
    return str(value)


def _normalize_filter_value(value: Any) -> str | None:
    text = _as_str(value)
    if text is None:
        return None
    normalized = " ".join(text.strip().lower().split())
    if not normalized or normalized in {"unknown", "none", "null", "n/a"}:
        return None
    return normalized


def _require_faiss() -> None:
    if faiss is None:
        raise RuntimeError(
            "FAISS is not installed. Install dependency 'faiss-cpu' to use similarity indexing."
        )
