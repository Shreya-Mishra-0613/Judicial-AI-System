"""
app/agents/legal_agent/knowledge_base.py
──────────────────────────────────────────
In-memory legal precedent knowledge base.

In production this would be backed by a PostgreSQL full-text index or
an Elasticsearch cluster.  Here we provide a lightweight dict-based store
with cosine-similarity search via numpy.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

import numpy as np

from app.utils.logger import get_logger

logger = get_logger(__name__)


@dataclass
class Precedent:
    id: str
    title: str
    summary: str
    legal_elements: List[str] = field(default_factory=list)
    jurisdiction: Optional[str] = None
    year: Optional[int] = None
    citation: Optional[str] = None
    embedding: Optional[List[float]] = None  # pre-computed text embedding


# ── Seed data ──────────────────────────────────────────────────────────────────
SEED_PRECEDENTS: list[Precedent] = [
    Precedent(
        id="prec-001",
        title="Brown v. Board of Education",
        summary="Racial segregation in public schools violates the Equal Protection Clause.",
        legal_elements=["due_process", "equal_protection", "discrimination"],
        jurisdiction="US Federal",
        year=1954,
        citation="347 U.S. 483",
    ),
    Precedent(
        id="prec-002",
        title="Miranda v. Arizona",
        summary="Police must inform arrested persons of their constitutional rights.",
        legal_elements=["due_process", "self-incrimination", "right_to_counsel"],
        jurisdiction="US Federal",
        year=1966,
        citation="384 U.S. 436",
    ),
    Precedent(
        id="prec-003",
        title="Palsgraf v. Long Island Railroad",
        summary="Establishes the proximate cause doctrine in negligence.",
        legal_elements=["negligence", "causation", "damages", "breach_of_duty"],
        jurisdiction="New York",
        year=1928,
        citation="162 N.E. 99",
    ),
    Precedent(
        id="prec-004",
        title="Hadley v. Baxendale",
        summary="Limits recoverable damages in contract breach to foreseeable losses.",
        legal_elements=["damages", "breach_of_duty"],
        jurisdiction="England",
        year=1854,
        citation="9 Ex. 341",
    ),
    Precedent(
        id="prec-005",
        title="Donoghue v. Stevenson",
        summary="Establishes the neighbour principle and modern law of negligence.",
        legal_elements=["negligence", "duty_of_care", "damages"],
        jurisdiction="UK",
        year=1932,
        citation="[1932] AC 562",
    ),
]


class KnowledgeBase:
    """Lightweight precedent store with element-overlap retrieval."""

    def __init__(self, seed: Optional[List[Precedent]] = None) -> None:
        self._store: Dict[str, Precedent] = {}
        for p in seed or SEED_PRECEDENTS:
            self._store[p.id] = p
        logger.info("knowledge_base_loaded", count=len(self._store))

    def add(self, precedent: Precedent) -> None:
        self._store[precedent.id] = precedent

    def get(self, precedent_id: str) -> Optional[Precedent]:
        return self._store.get(precedent_id)

    def search_by_elements(
        self, elements: List[str], top_k: int = 3
    ) -> List[Dict[str, Any]]:
        """
        Return top-k precedents whose legal_elements overlap most with *elements*.
        """
        query_set = set(elements)
        scored: list[tuple[float, Precedent]] = []

        for prec in self._store.values():
            prec_set = set(prec.legal_elements)
            if not prec_set:
                continue
            overlap = len(query_set & prec_set) / max(len(query_set | prec_set), 1)
            if overlap > 0:
                scored.append((overlap, prec))

        scored.sort(key=lambda x: x[0], reverse=True)
        results = []
        for score, prec in scored[:top_k]:
            results.append(
                {
                    "id": prec.id,
                    "title": prec.title,
                    "citation": prec.citation,
                    "summary": prec.summary,
                    "jurisdiction": prec.jurisdiction,
                    "year": prec.year,
                    "overlap_score": round(score, 4),
                    "matched_elements": list(query_set & set(prec.legal_elements)),
                }
            )
        return results

    def all_precedents(self) -> List[Precedent]:
        return list(self._store.values())
