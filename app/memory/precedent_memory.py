"""
app/memory/precedent_memory.py
───────────────────────────────
Session-scoped precedent retrieval cache.

Caches vector search results keyed by query fingerprint to avoid
redundant embedding lookups within a single analysis pipeline run.
"""

from __future__ import annotations

import hashlib
from typing import Any, Dict, List, Optional

from app.utils.logger import get_logger

logger = get_logger(__name__)


class PrecedentMemory:
    """Simple dict-based cache for precedent search results."""

    def __init__(self) -> None:
        self._cache: Dict[str, List[Dict[str, Any]]] = {}

    @staticmethod
    def _key(query: str, top_k: int) -> str:
        raw = f"{query.strip().lower()}:{top_k}"
        return hashlib.md5(raw.encode()).hexdigest()

    def set(self, query: str, top_k: int, results: List[Dict[str, Any]]) -> None:
        key = self._key(query, top_k)
        self._cache[key] = results
        logger.debug("precedent_memory_set", key=key[:8], results=len(results))

    def get(self, query: str, top_k: int) -> Optional[List[Dict[str, Any]]]:
        key = self._key(query, top_k)
        return self._cache.get(key)

    def clear(self) -> None:
        self._cache.clear()

    @property
    def size(self) -> int:
        return len(self._cache)
