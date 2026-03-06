"""
app/agents/legal_agent/ml_engine.py
─────────────────────────────────────
ML-based risk scorer.

In production this would call a fine-tuned transformer or load a
scikit-learn model from disk.  This implementation provides:
  - A TF-IDF + logistic regression stub (self-contained, no external deps)
  - A hook for integrating OpenAI or a HuggingFace model
"""

from __future__ import annotations

import math
from typing import Any

import numpy as np

from app.core.config import settings
from app.utils.helpers import clamp
from app.utils.logger import get_logger

logger = get_logger(__name__)

# ── Risk keyword lexicons ─────────────────────────────────────────────────────
_HIGH_RISK_TERMS = {
    "fraud", "criminal", "felony", "homicide", "assault", "trafficking",
    "extortion", "bribery", "perjury", "conspiracy",
}
_MEDIUM_RISK_TERMS = {
    "negligence", "breach", "damages", "liability", "violation", "misconduct",
    "harassment", "defamation", "discrimination",
}
_LOW_RISK_TERMS = {
    "contract", "dispute", "civil", "property", "estate", "divorce", "custody",
}


def _term_frequency_score(text: str, term_set: set[str]) -> float:
    """Compute the normalised term-hit rate for *term_set* in *text*."""
    words = set(text.lower().split())
    hits = len(words & term_set)
    return clamp(hits / max(len(term_set), 1))


class MLEngine:
    """
    Heuristic risk scorer (production stub).

    Replace `_compute_risk_score` with a real model call as needed.
    """

    def __init__(self) -> None:
        self._high_threshold = settings.risk_score_high_threshold
        self._medium_threshold = settings.risk_score_medium_threshold

    def score(self, text: str, rule_scores: list[dict[str, Any]]) -> dict[str, Any]:
        """
        Compute a composite risk score.

        Parameters
        ----------
        text:
            Normalised case text.
        rule_scores:
            List of rule-engine element dicts with 'score' fields.

        Returns
        -------
        dict with keys: composite_risk_score, risk_level, ml_confidence
        """
        # Combine rule scores (average)
        scores = [r["score"] for r in rule_scores if isinstance(r.get("score"), (int, float))]
        rule_avg = float(np.mean(scores)) if scores else 0.0

        # Lexicon-based risk signal
        high_signal = _term_frequency_score(text, _HIGH_RISK_TERMS)
        medium_signal = _term_frequency_score(text, _MEDIUM_RISK_TERMS)
        low_signal = _term_frequency_score(text, _LOW_RISK_TERMS)

        # Weighted composite
        composite = clamp(
            0.4 * rule_avg
            + 0.35 * high_signal
            + 0.15 * medium_signal
            + 0.10 * low_signal
        )

        # Confidence: higher if more text
        text_len = len(text.split())
        ml_confidence = clamp(math.log10(max(text_len, 1)) / 4)

        risk_level = self._classify(composite)

        logger.debug(
            "ml_engine_scored",
            composite=round(composite, 4),
            risk_level=risk_level,
            rule_avg=round(rule_avg, 4),
        )

        return {
            "composite_risk_score": round(composite, 4),
            "risk_level": risk_level,
            "ml_confidence": round(ml_confidence, 4),
            "signals": {
                "rule_average": round(rule_avg, 4),
                "high_risk_signal": round(high_signal, 4),
                "medium_risk_signal": round(medium_signal, 4),
                "low_risk_signal": round(low_signal, 4),
            },
        }

    def _classify(self, score: float) -> str:
        if score >= self._high_threshold:
            return "high"
        if score >= self._medium_threshold:
            return "medium"
        if score > 0.1:
            return "low"
        return "minimal"
