"""
cache.py - in-memory response cache with TTL.

Identical (or trivially different) questions should not cost another LLM call.
Queries are normalised (lower-case, whitespace collapsed) and hashed, so
"What is Python?" and "  what   is python? " share one cache entry.

In-memory means: per process, lost on restart, not shared between workers.
For multiple instances swap this for Redis (same get/set interface).
"""

import hashlib
import os
import threading
import time
from collections import OrderedDict
from typing import Any, Callable, Optional

DEFAULT_TTL_SECONDS = int(os.getenv("CACHE_TTL_SECONDS", "3600"))
DEFAULT_MAX_SIZE = int(os.getenv("CACHE_MAX_SIZE", "1000"))


class ResponseCache:
    """Thread-safe TTL + LRU cache keyed by a normalised-query hash."""

    def __init__(
        self,
        ttl_seconds: int = DEFAULT_TTL_SECONDS,
        max_size: int = DEFAULT_MAX_SIZE,
        time_func: Callable[[], float] = time.monotonic,
    ) -> None:
        self.ttl_seconds = ttl_seconds
        self.max_size = max_size
        self._time = time_func  # injectable clock -> deterministic tests
        self._store: "OrderedDict[str, tuple[float, Any]]" = OrderedDict()
        self._lock = threading.Lock()
        self.hits = 0
        self.misses = 0

    # -- key ---------------------------------------------------------------
    @staticmethod
    def make_key(query: str) -> str:
        """Normalise (lower-case, collapse whitespace) and SHA-256 the query."""
        normalized = " ".join(query.lower().split())
        return hashlib.sha256(normalized.encode("utf-8")).hexdigest()

    # -- operations --------------------------------------------------------
    def get(self, query: str) -> Optional[Any]:
        """Return the cached value, or None on miss / expiry."""
        key = self.make_key(query)
        with self._lock:
            entry = self._store.get(key)
            if entry is None:
                self.misses += 1
                return None

            expires_at, value = entry
            if self._time() >= expires_at:
                del self._store[key]
                self.misses += 1
                return None

            self._store.move_to_end(key)  # mark as recently used
            self.hits += 1
            return value

    def set(self, query: str, value: Any) -> None:
        """Store a value; evicts the least-recently-used entry when full."""
        key = self.make_key(query)
        with self._lock:
            self._store[key] = (self._time() + self.ttl_seconds, value)
            self._store.move_to_end(key)
            self._purge_expired_locked()
            while len(self._store) > self.max_size:
                self._store.popitem(last=False)

    # Alias used in the pipeline description ("cache.save(result)").
    save = set

    def clear(self) -> None:
        with self._lock:
            self._store.clear()

    def _purge_expired_locked(self) -> None:
        now = self._time()
        expired = [k for k, (exp, _) in self._store.items() if now >= exp]
        for k in expired:
            del self._store[k]

    # -- introspection -----------------------------------------------------
    def __len__(self) -> int:
        with self._lock:
            return len(self._store)

    def stats(self) -> dict:
        with self._lock:
            total = self.hits + self.misses
            return {
                "size": len(self._store),
                "hits": self.hits,
                "misses": self.misses,
                "hit_rate": (self.hits / total) if total else 0.0,
                "ttl_seconds": self.ttl_seconds,
                "max_size": self.max_size,
            }
