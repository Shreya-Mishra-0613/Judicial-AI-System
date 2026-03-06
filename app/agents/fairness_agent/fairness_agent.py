"""
app/agents/fairness_agent/fairness_agent.py
─────────────────────────────────────────────
Fairness Supervisor Agent.

Pipeline
--------
1. Receive NormalizedCase + LegalAnalysisResult
2. Run BiasDetector on case text
3. Compute fairness metrics
4. Build FairnessReport
"""

from __future__ import annotations

from typing import Any, Dict, List, Tuple

from app.agents.base_agent import BaseAgent
from app.agents.fairness_agent.bias_detector import BiasDetector
from app.agents.fairness_agent.fairness_metrics import compute_fairness_metrics
from app.schemas.agent_response_schema import AgentRequest
from app.utils.helpers import clamp


class FairnessAgent(BaseAgent):
    name = "fairness_supervisor_agent"

    def __init__(self) -> None:
        super().__init__()
        self._detector = BiasDetector()

    async def _execute(
        self, request: AgentRequest
    ) -> Tuple[Dict[str, Any], float, List[str]]:
        warnings: list[str] = []
        payload = request.input_payload

        case_id: str = payload["case_id"]
        text: str = payload["normalized_text"]
        risk_score: float = float(payload.get("composite_risk_score", 0.5))
        metadata: dict[str, Any] = payload.get("metadata", {})

        # ── 1. Bias detection ─────────────────────────────────────────────────
        bias_result = self._detector.analyze(text)

        # ── 2. Fairness metrics ───────────────────────────────────────────────
        metrics = compute_fairness_metrics(bias_result, risk_score, metadata)

        # ── 3. Anomaly details ────────────────────────────────────────────────
        anomaly_details: list[dict[str, Any]] = []
        for attr, z in bias_result.anomaly_z_scores.items():
            if abs(z) > 2.0:
                anomaly_details.append(
                    {"attribute": attr, "z_score": z, "flagged": abs(z) > 3.0}
                )

        # ── 4. Build output ───────────────────────────────────────────────────
        if bias_result.bias_detected:
            warnings.append(f"Bias signals detected: {len(bias_result.disparity_flags)} attributes flagged.")

        confidence = clamp(
            0.8
            - 0.3 * bias_result.overall_bias_score
            + 0.1 * (1 - risk_score)
        )

        output = {
            "case_id": case_id,
            "overall_fairness_score": metrics["overall_fairness_score"],
            "bias_detected": bias_result.bias_detected,
            "disparity_flags": bias_result.disparity_flags,
            "demographic_analysis": metrics["demographic_analysis"],
            "anomaly_details": anomaly_details,
            "fairness_metrics": {
                "dpd": metrics["dpd"],
                "rdi": metrics["rdi"],
            },
            "recommendations": metrics["recommendations"],
            "confidence": round(confidence, 4),
        }

        self.logger.info(
            "fairness_analysis_complete",
            case_id=case_id,
            bias_detected=bias_result.bias_detected,
            fairness_score=metrics["overall_fairness_score"],
            flags=len(bias_result.disparity_flags),
        )

        return output, confidence, warnings
