from src.core.config import settings


def image_feature_vector_dim(palette_size: int = settings.DEFAULT_PALETTE_SIZE) -> int:
    # dominant colors (r,g,b,ratio)*palette + mean_rgb(3) + std_rgb(3) + brightness + saturation
    safe_palette_size = max(1, int(palette_size))
    return (safe_palette_size * 4) + 8


def compose_query_embedding(
    *,
    primary_text: list[float],
    secondary_text: list[float],
    image_feature_dim: int,
    target_dimension: int | None = None,
) -> list[float]:
    primary_values = _to_float_list(primary_text)
    secondary_values = _to_float_list(secondary_text)
    image_feature_count = max(0, int(image_feature_dim))

    full_embedding = [
        *primary_values,
        *secondary_values,
        *([0.0] * image_feature_count),
    ]

    if target_dimension is None or target_dimension == len(full_embedding):
        return full_embedding

    candidates = [
        primary_values,
        secondary_values,
        [*primary_values, *secondary_values],
    ]
    for candidate in candidates:
        if len(candidate) == target_dimension:
            return candidate

    if target_dimension < len(full_embedding):
        return full_embedding[:target_dimension]
    return full_embedding + ([0.0] * (target_dimension - len(full_embedding)))


def _to_float_list(values: list[float] | None) -> list[float]:
    if not values:
        return []
    return [float(value) for value in values]