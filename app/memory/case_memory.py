"""
app/memory/case_memory.py
─────────────────────────
In-process LRU case cache.

Caches NormalizedCase dicts by case_id to avoid redundant preprocessing
within a single process lifetime.  Not shared across workers — use Redis
for distributed deployments.
"""

from __future__ import annotations

from collections import OrderedDict
from threading import Lock
from typing import Any, Dict, Optional

from app.utils.logger import get_logger

logger = get_logger(__name__)

_DEFAULT_MAX_SIZE = 256


class CaseMemory:
    """Thread-safe LRU in-memory cache for case payloads."""

    def __init__(self, max_size: int = _DEFAULT_MAX_SIZE) -> None:
        self._cache: OrderedDict[str, Dict[str, Any]] = OrderedDict()
        self._max_size = max_size
        self._lock = Lock()

    def set(self, case_id: str, payload: Dict[str, Any]) -> None:
        with self._lock:
            if case_id in self._cache:
                self._cache.move_to_end(case_id)
            self._cache[case_id] = payload
            if len(self._cache) > self._max_size:
                evicted = self._cache.popitem(last=False)
                logger.debug("case_memory_evict", case_id=evicted[0])

    def get(self, case_id: str) -> Optional[Dict[str, Any]]:
        with self._lock:
            if case_id not in self._cache:
                return None
            self._cache.move_to_end(case_id)
            return self._cache[case_id]

    def delete(self, case_id: str) -> bool:
        with self._lock:
            return self._cache.pop(case_id, None) is not None

    def clear(self) -> None:
        with self._lock:
            self._cache.clear()

    @property
    def size(self) -> int:
        with self._lock:
            return len(self._cache)


# ── Process-level singleton ───────────────────────────────────────────────────
case_memory = CaseMemory()
