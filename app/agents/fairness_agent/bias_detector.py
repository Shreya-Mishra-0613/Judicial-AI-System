"""
app/agents/fairness_agent/bias_detector.py
────────────────────────────────────────────
Linguistic and statistical bias detection.

Checks performed
----------------
1. Protected-attribute frequency disparity in text
2. Sentiment polarity imbalance across demographic mentions
3. Anomalous score distribution (Z-score outlier detection)
"""

from __future__ import annotations

import re
import statistics
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

from app.utils.helpers import clamp, safe_divide
from app.utils.logger import get_logger

logger = get_logger(__name__)

# ── Protected attribute lexicons ──────────────────────────────────────────────
PROTECTED_ATTRIBUTES: Dict[str, List[str]] = {
    "race": ["black", "white", "hispanic", "latino", "asian", "native", "indigenous", "biracial"],
    "gender": ["male", "female", "woman", "man", "transgender", "nonbinary", "gender"],
    "religion": ["christian", "muslim", "jewish", "hindu", "buddhist", "atheist", "religious"],
    "age": ["elderly", "minor", "juvenile", "senior", "young", "old", "aged"],
    "disability": ["disabled", "handicapped", "impaired", "deaf", "blind", "mentally ill"],
    "nationality": ["immigrant", "citizen", "foreign", "undocumented", "refugee"],
}

NEGATIVE_SENTIMENT_TERMS = {
    "criminal", "violent", "dangerous", "threatening", "aggressive",
    "suspicious", "deviant", "unstable", "incompetent", "dishonest",
}
POSITIVE_SENTIMENT_TERMS = {
    "credible", "reliable", "honest", "competent", "trustworthy",
    "upstanding", "law-abiding", "cooperative",
}


@dataclass
class BiasSignal:
    attribute: str
    subgroup: Optional[str]
    frequency: float
    sentiment_score: float  # -1 (negative) .. +1 (positive)
    flag: bool
    reason: Optional[str] = None


@dataclass
class BiasDetectionResult:
    signals: List[BiasSignal] = field(default_factory=list)
    bias_detected: bool = False
    disparity_flags: List[Dict[str, Any]] = field(default_factory=list)
    anomaly_z_scores: Dict[str, float] = field(default_factory=dict)
    overall_bias_score: float = 0.0  # 0 = unbiased, 1 = highly biased


class BiasDetector:
    """Detects potential bias signals in legal text."""

    def __init__(self, disparity_threshold: float = 0.15) -> None:
        self._threshold = disparity_threshold

    def analyze(self, text: str) -> BiasDetectionResult:
        text_lower = text.lower()
        words = text_lower.split()
        total_words = max(len(words), 1)

        signals: List[BiasSignal] = []
        disparity_flags: List[Dict[str, Any]] = []

        # ── Attribute frequency analysis ──────────────────────────────────────
        attr_freqs: Dict[str, float] = {}
        for attr, terms in PROTECTED_ATTRIBUTES.items():
            hits = sum(text_lower.count(term) for term in terms)
            freq = hits / total_words
            attr_freqs[attr] = freq

            if freq > 0:
                # Compute local sentiment around the mentions
                sentiment = self._local_sentiment(text_lower, terms)
                flag = abs(sentiment) > 0.3 or freq > self._threshold

                signal = BiasSignal(
                    attribute=attr,
                    subgroup=None,
                    frequency=round(freq, 6),
                    sentiment_score=round(sentiment, 4),
                    flag=flag,
                    reason=(
                        "Negative sentiment around protected attribute"
                        if sentiment < -0.3
                        else "High mention frequency" if freq > self._threshold
                        else None
                    ),
                )
                signals.append(signal)

                if flag:
                    disparity_flags.append(
                        {
                            "attribute": attr,
                            "frequency": round(freq, 6),
                            "sentiment": round(sentiment, 4),
                            "severity": "high" if abs(sentiment) > 0.5 else "medium",
                        }
                    )

        # ── Anomaly detection on attribute frequencies ────────────────────────
        anomaly_z: dict[str, float] = {}
        freq_values = list(attr_freqs.values())
        if len(freq_values) >= 3:
            mean = statistics.mean(freq_values)
            std = statistics.stdev(freq_values) or 1e-9
            for attr, freq in attr_freqs.items():
                z = (freq - mean) / std
                anomaly_z[attr] = round(z, 4)

        # ── Aggregate bias score ──────────────────────────────────────────────
        flag_count = sum(1 for s in signals if s.flag)
        total_attrs = len(PROTECTED_ATTRIBUTES)
        bias_score = clamp(safe_divide(flag_count, total_attrs))

        result = BiasDetectionResult(
            signals=signals,
            bias_detected=bias_score > 0.2 or len(disparity_flags) >= 2,
            disparity_flags=disparity_flags,
            anomaly_z_scores=anomaly_z,
            overall_bias_score=round(bias_score, 4),
        )

        logger.debug(
            "bias_detection_complete",
            bias_score=bias_score,
            flags=len(disparity_flags),
            bias_detected=result.bias_detected,
        )
        return result

    def _local_sentiment(self, text: str, attribute_terms: list[str]) -> float:
        """
        Compute sentiment around each attribute mention by checking
        a ±5 word window for positive / negative terms.
        """
        words = text.split()
        negative_hits = 0
        positive_hits = 0
        total_windows = 0

        for i, word in enumerate(words):
            if any(term in word for term in attribute_terms):
                window = words[max(0, i - 5): i + 6]
                window_set = set(window)
                negative_hits += len(window_set & NEGATIVE_SENTIMENT_TERMS)
                positive_hits += len(window_set & POSITIVE_SENTIMENT_TERMS)
                total_windows += 1

        if total_windows == 0:
            return 0.0
        raw = (positive_hits - negative_hits) / max(total_windows, 1)
        return clamp(raw, -1.0, 1.0)
