"""Caching service for football data."""

import json
import hashlib
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Optional
from cachetools import TTLCache


class CacheService:
    """Multi-tier caching system for football data.

    Provides in-memory caching with TTL support for different data types:
    - Team form: 6 hours
    - Match data: 1 hour
    - Standings: 24 hours
    - Predictions: 30 minutes
    """

    CACHE_TTLS = {
        "team_form": timedelta(hours=6),
        "match_data": timedelta(hours=1),
        "standings": timedelta(hours=24),
        "prediction": timedelta(minutes=30),
        "h2h": timedelta(hours=12),
        "odds": timedelta(minutes=5),
    }

    def __init__(self, cache_dir: Optional[Path] = None, max_memory_items: int = 1000):
        """Initialize cache service.

        Args:
            cache_dir: Directory for file cache (default: ./cache)
            max_memory_items: Maximum items in memory cache
        """
        self.memory_cache = TTLCache(maxsize=max_memory_items, ttl=3600)
        self.cache_dir = cache_dir or Path("cache")
        self._ensure_cache_dir()

    def _ensure_cache_dir(self) -> None:
        """Ensure cache directory exists."""
        self.cache_dir.mkdir(parents=True, exist_ok=True)

    def _get_cache_key(self, *args: Any) -> str:
        """Generate cache key from arguments.

        Args:
            *args: Arguments to generate key from

        Returns:
            MD5 hash key
        """
        key_string = ":".join(str(arg) for arg in args)
        return hashlib.md5(key_string.encode()).hexdigest()

    def _get_cache_path(self, key: str, cache_type: str) -> Path:
        """Get file path for cache entry.

        Args:
            key: Cache key
            cache_type: Type of cached data

        Returns:
            Path to cache file
        """
        return self.cache_dir / f"{cache_type}_{key}.json"

    def get(
        self, *args: Any, cache_type: str = "default"
    ) -> Optional[Any]:
        """Get cached data.

        Args:
            *args: Arguments that identify the cached data
            cache_type: Type of cached data (affects TTL)

        Returns:
            Cached data or None if not found/expired
        """
        key = self._get_cache_key(*args)

        # Check memory cache first
        cache_key = f"{cache_type}:{key}"
        if cache_key in self.memory_cache:
            return self.memory_cache[cache_key]

        # Check file cache
        cache_path = self._get_cache_path(key, cache_type)
        if cache_path.exists():
            try:
                with open(cache_path, "r") as f:
                    data = json.load(f)

                # Check expiration
                cached_at = datetime.fromisoformat(data.get("cached_at", ""))
                ttl = self.CACHE_TTLS.get(cache_type, timedelta(hours=1))

                if datetime.now() - cached_at < ttl:
                    # Promote to memory cache
                    self.memory_cache[cache_key] = data.get("value")
                    return data.get("value")
                else:
                    # Expired, remove file
                    cache_path.unlink()
            except (json.JSONDecodeError, KeyError, ValueError):
                pass

        return None

    def set(
        self, value: Any, *args: Any, cache_type: str = "default"
    ) -> None:
        """Cache data.

        Args:
            value: Data to cache
            *args: Arguments that identify the cached data
            cache_type: Type of cached data (affects TTL)
        """
        key = self._get_cache_key(*args)
        cache_key = f"{cache_type}:{key}"

        # Store in memory cache
        ttl = self.CACHE_TTLS.get(cache_type, timedelta(hours=1))
        self.memory_cache[cache_key] = value

        # Store in file cache
        cache_path = self._get_cache_path(key, cache_type)
        cache_data = {
            "cached_at": datetime.now().isoformat(),
            "cache_type": cache_type,
            "value": value,
        }

        try:
            with open(cache_path, "w") as f:
                json.dump(cache_data, f, default=str)
        except (TypeError, IOError):
            # If value isn't serializable, skip file cache
            pass

    def clear(self, cache_type: Optional[str] = None) -> None:
        """Clear cache.

        Args:
            cache_type: Specific cache type to clear, or None for all
        """
        if cache_type:
            # Clear specific type
            prefix = f"{cache_type}:"
            keys_to_remove = [
                k for k in self.memory_cache if k.startswith(prefix)
            ]
            for key in keys_to_remove:
                del self.memory_cache[key]

            # Clear file cache
            for cache_file in self.cache_dir.glob(f"{cache_type}_*.json"):
                cache_file.unlink()
        else:
            # Clear all
            self.memory_cache.clear()
            for cache_file in self.cache_dir.glob("*.json"):
                cache_file.unlink()

    def get_stats(self) -> dict:
        """Get cache statistics.

        Returns:
            Dictionary with cache stats
        """
        return {
            "memory_cache_size": len(self.memory_cache),
            "file_cache_files": len(list(self.cache_dir.glob("*.json"))),
        }