import threading
from collections import OrderedDict
from typing import Any, Optional
from src.core.config import settings


class CacheManager:
    """
    A thread-safe in-memory cache manager with LRU (Least Recently Used) eviction
    and key validation.
    """

    def __init__(self, max_size: int = settings.MAX_CATCH_SIZE):
        """
        Initialize the cache manager.

        Args:
            max_size (int): The maximum number of items the cache can hold.
                            Defaults to 1000.
        """
        self._max_size = max_size
        self._cache: OrderedDict = OrderedDict()
        # Lock is essential for FastAPI to handle concurrent requests safely
        self._lock = threading.Lock()

    def get(self, key: str) -> Optional[Any]:
        """
        Retrieve a value from the cache.

        Refreshes the item's position in the LRU tracking.
        """
        self._validate_key(key)

        with self._lock:
            if key not in self._cache:
                return None

            # Move key to the end to mark it as recently used
            self._cache.move_to_end(key)
            return self._cache[key]

    def set(self, key: str, value: Any) -> None:
        """
        Add or update a value in the cache.

        If the cache exceeds max_size, the least recently used item is removed.
        """
        self._validate_key(key)

        with self._lock:
            # If key exists, move to end to update usage
            if key in self._cache:
                self._cache.move_to_end(key)

            self._cache[key] = value

            # Eviction: If we exceed the limit, remove the first item (oldest)
            if len(self._cache) > self._max_size:
                self._cache.popitem(last=False)

    def delete(self, key: str) -> bool:
        """
        Remove a specific key from the cache. Returns True if deleted, False if not found.
        """
        self._validate_key(key)

        with self._lock:
            if key in self._cache:
                del self._cache[key]
                return True
            return False

    def clear(self) -> None:
        """
        Clear the entire cache.
        """
        with self._lock:
            self._cache.clear()

    def _validate_key(self, key: Any) -> None:
        """
        Internal method to validate that the key is a string.
        """
        if not isinstance(key, str):
            raise TypeError(f"Cache key must be a string. Received type: {type(key).__name__}")
        if not key.strip():
            raise ValueError("Cache key cannot be an empty string.")


# --- Global Object Definition ---

# Initialize the global cache instance with a limit.
cache = CacheManager()