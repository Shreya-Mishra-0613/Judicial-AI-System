"""
app/agents/legal_agent/rule_engine.py
──────────────────────────────────────
Rule-based legal element detector.

Rules are expressed as keyword/pattern checks against case text.
Each rule maps a legal element name to a list of indicator terms.
Scores are computed as keyword-density-weighted sums, clamped to [0, 1].
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

from app.utils.helpers import clamp
from app.utils.logger import get_logger
from app.utils.text_processing import keyword_density

logger = get_logger(__name__)


@dataclass
class RuleDefinition:
    element: str
    keywords: List[str]
    weight: float = 1.0
    required: bool = False  # if True, absence is a warning


@dataclass
class RuleMatch:
    element: str
    score: float
    keywords_found: List[str]
    rule_triggered: str
    confidence: float


# ── Default rule set ──────────────────────────────────────────────────────────
DEFAULT_RULES: list[RuleDefinition] = [
    RuleDefinition(
        element="jurisdiction",
        keywords=["jurisdiction", "venue", "court", "district", "circuit", "state"],
        weight=1.2,
        required=True,
    ),
    RuleDefinition(
        element="standing",
        keywords=["standing", "plaintiff", "petitioner", "complainant", "party", "locus standi"],
        weight=1.1,
        required=True,
    ),
    RuleDefinition(
        element="statute_of_limitations",
        keywords=["statute of limitations", "time-barred", "limitations period", "deadline", "filing period"],
        weight=1.0,
    ),
    RuleDefinition(
        element="breach_of_duty",
        keywords=["breach", "duty", "negligent", "failed to", "violation", "deviated"],
        weight=1.3,
    ),
    RuleDefinition(
        element="causation",
        keywords=["caused", "proximate cause", "but-for", "resulting from", "directly caused"],
        weight=1.2,
    ),
    RuleDefinition(
        element="damages",
        keywords=["damages", "compensation", "relief", "remedy", "loss", "injury", "harm"],
        weight=1.1,
    ),
    RuleDefinition(
        element="intent",
        keywords=["intent", "willful", "deliberate", "malice", "knowingly", "mens rea"],
        weight=1.0,
    ),
    RuleDefinition(
        element="due_process",
        keywords=["due process", "constitutional", "fair hearing", "notice", "opportunity to be heard"],
        weight=1.0,
    ),
    RuleDefinition(
        element="fraud",
        keywords=["fraud", "misrepresentation", "deceit", "false statement", "material omission"],
        weight=1.2,
    ),
    RuleDefinition(
        element="negligence",
        keywords=["negligence", "reasonable care", "standard of care", "duty of care", "careless"],
        weight=1.1,
    ),
]


class RuleEngine:
    """Evaluates a set of rule definitions against normalised case text."""

    def __init__(self, rules: Optional[List[RuleDefinition]] = None) -> None:
        self._rules = rules or DEFAULT_RULES

    def evaluate(self, text: str) -> Tuple[List[RuleMatch], List[str]]:
        """
        Run all rules against *text*.

        Returns
        -------
        (matches, warnings)
            matches : list of RuleMatch (one per rule)
            warnings: list of warning strings (e.g. missing required elements)
        """
        text_lower = text.lower()
        matches: list[RuleMatch] = []
        warnings: list[str] = []

        for rule in self._rules:
            density = keyword_density(text_lower, rule.keywords)
            found_kws = [kw for kw, d in density.items() if d > 0]
            raw_score = sum(density.values()) * rule.weight * 100
            score = clamp(raw_score)
            confidence = clamp(len(found_kws) / max(len(rule.keywords), 1))

            if rule.required and score == 0.0:
                warnings.append(f"Required legal element not found: '{rule.element}'")

            matches.append(
                RuleMatch(
                    element=rule.element,
                    score=score,
                    keywords_found=found_kws,
                    rule_triggered=f"keyword_density:{rule.element}",
                    confidence=confidence,
                )
            )

        logger.debug(
            "rule_engine_evaluated",
            rules=len(self._rules),
            matches_with_score=sum(1 for m in matches if m.score > 0),
        )
        return matches, warnings

    def to_dict(self, matches: List[RuleMatch]) -> List[Dict[str, Any]]:
        return [
            {
                "element": m.element,
                "score": round(m.score, 4),
                "keywords_found": m.keywords_found,
                "rule_triggered": m.rule_triggered,
                "confidence": round(m.confidence, 4),
            }
            for m in matches
        ]
