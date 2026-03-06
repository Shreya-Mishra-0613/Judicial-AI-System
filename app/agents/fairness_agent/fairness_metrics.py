"""
app/agents/fairness_agent/fairness_metrics.py
──────────────────────────────────────────────
Quantitative fairness metrics computed from bias signals and risk scores.

Metrics implemented
-------------------
- Demographic Parity Difference  (DPD)
- Equalised Odds Difference      (EOD, estimated)
- Representation Disparity Index (RDI)
- Overall Fairness Score         (OFS)
"""

from __future__ import annotations

from typing import Any, Dict, List

from app.agents.fairness_agent.bias_detector import BiasDetectionResult
from app.utils.helpers import clamp, safe_divide
from app.utils.logger import get_logger

logger = get_logger(__name__)


def _demographic_parity_difference(signals_by_attr: dict[str, float]) -> float:
    """
    Approximate DPD as the range (max - min) of attribute frequencies,
    normalised to [0, 1].  DPD = 0 is ideal.
    """
    values = list(signals_by_attr.values())
    if len(values) < 2:
        return 0.0
    return clamp(max(values) - min(values))


def _representation_disparity_index(signals: list[Any]) -> float:
    """
    RDI: proportion of detected attributes that raised a flag.
    RDI = 0 means no flagged attributes; 1 means all attributes are flagged.
    """
    if not signals:
        return 0.0
    flagged = sum(1 for s in signals if s.flag)
    return clamp(safe_divide(flagged, len(signals)))


def compute_fairness_metrics(
    bias_result: BiasDetectionResult,
    risk_score: float,
    case_metadata: Dict[str, Any],
) -> Dict[str, Any]:
    """
    Compute a suite of fairness metrics and an overall fairness score.

    Parameters
    ----------
    bias_result:
        Output from BiasDetector.analyze()
    risk_score:
        Composite risk score from LegalAgent (0–1)
    case_metadata:
        Arbitrary metadata dict (may contain jurisdiction, case_type, etc.)

    Returns
    -------
    dict with keys: dpd, rdi, ofs, demographic_analysis, recommendations
    """
    attr_freqs = {s.attribute: s.frequency for s in bias_result.signals}
    dpd = _demographic_parity_difference(attr_freqs)
    rdi = _representation_disparity_index(bias_result.signals)

    # Overall Fairness Score: 1 = perfectly fair, 0 = strongly biased
    ofs = clamp(
        1.0
        - 0.4 * bias_result.overall_bias_score
        - 0.3 * dpd
        - 0.3 * rdi
    )

    demographic_analysis: dict[str, Any] = {
        "attribute_frequencies": attr_freqs,
        "negative_sentiment_attrs": [
            s.attribute for s in bias_result.signals if s.sentiment_score < -0.2
        ],
        "high_frequency_attrs": [
            s.attribute for s in bias_result.signals if s.frequency > 0.01
        ],
    }

    recommendations: List[str] = []
    if bias_result.bias_detected:
        recommendations.append("Manual bias review recommended before finalising decision.")
    if dpd > 0.2:
        recommendations.append(
            "Significant demographic parity gap detected — review language for discriminatory framing."
        )
    if rdi > 0.5:
        recommendations.append(
            "More than half of monitored protected attributes show disparity signals."
        )
    if risk_score > 0.7 and bias_result.bias_detected:
        recommendations.append(
            "High risk combined with bias signals — escalate for independent review."
        )
    if not recommendations:
        recommendations.append("No significant fairness concerns detected.")

    logger.debug(
        "fairness_metrics_computed",
        dpd=round(dpd, 4),
        rdi=round(rdi, 4),
        ofs=round(ofs, 4),
    )

    return {
        "dpd": round(dpd, 4),
        "rdi": round(rdi, 4),
        "overall_fairness_score": round(ofs, 4),
        "demographic_analysis": demographic_analysis,
        "recommendations": recommendations,
    }
