"""
app/agents/orchestrator/orchestrator.py
─────────────────────────────────────────
Pipeline Orchestrator.

Execution order
---------------
CaseInput → IntakeAgent → LegalAgent → FairnessAgent → FinalReport

Responsibilities
----------------
- Coordinate agent execution in order
- Pass outputs between agents
- Handle partial failures gracefully
- Persist audit logs to the database
- Return FinalCaseAnalysisReport
"""

from __future__ import annotations

import time
from typing import Any, Dict, List, Optional

from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.fairness_agent.fairness_agent import FairnessAgent
from app.agents.intake_agent.intake_agent import IntakeAgent
from app.agents.legal_agent.legal_agent import LegalAgent
from app.agents.orchestrator.agent_protocol import (
    build_request,
    extract_payload,
    is_success,
    merge_warnings,
)
from app.database.repositories import AuditLogRepository, CaseRepository
from app.schemas.agent_response_schema import AgentResponse, FairnessReport, LegalAnalysisResult
from app.schemas.case_schema import CaseInput
from app.schemas.final_report_schema import AgentExecutionSummary, FinalCaseAnalysisReport
from app.utils.helpers import generate_uuid, utcnow
from app.utils.logger import get_logger

logger = get_logger(__name__)


class Orchestrator:
    """Coordinates the full multi-agent legal analysis pipeline."""

    def __init__(self) -> None:
        self._intake = IntakeAgent()
        self._legal = LegalAgent()
        self._fairness = FairnessAgent()

    # ── Public entry point ────────────────────────────────────────────────────

    async def analyze(
        self,
        case_input: CaseInput,
        db: AsyncSession,
    ) -> FinalCaseAnalysisReport:
        """
        Run the full analysis pipeline.

        Parameters
        ----------
        case_input:
            Raw case input from the API.
        db:
            Async database session for persisting results.

        Returns
        -------
        FinalCaseAnalysisReport
        """
        t0 = time.perf_counter()
        report_id = generate_uuid()
        audit_ids: List[str] = []
        summaries: List[AgentExecutionSummary] = []
        all_warnings: List[str] = []

        logger.info("orchestrator_pipeline_start", report_id=report_id)

        # ── Step 1: Intake Agent ──────────────────────────────────────────────
        intake_req = build_request(
            agent_name="intake_agent",
            payload=case_input.model_dump(mode="json"),
        )
        intake_resp = await self._intake.run(intake_req)
        audit_id = await self._persist_audit(db, None, intake_resp)
        audit_ids.append(audit_id)
        summaries.append(_to_summary(intake_resp))
        all_warnings.extend(intake_resp.warnings)

        if not is_success(intake_resp):
            return self._failure_report(
                report_id, case_input.title, intake_resp,
                (time.perf_counter() - t0) * 1000, summaries,
            )

        normalized = intake_resp.output_payload
        case_id: str = normalized["case_id"]

        # Persist case to DB
        case_repo = CaseRepository(db)
        db_case = await case_repo.create(
            id=case_id,
            title=normalized["title"],
            case_number=normalized.get("case_number"),
            jurisdiction=normalized.get("jurisdiction"),
            case_type=normalized.get("case_type"),
            raw_text=case_input.raw_text,
            normalized_text=normalized["normalized_text"],
            metadata_json=normalized.get("metadata", {}),
            status="processing",
        )

        # ── Step 2: Legal Intelligence Agent ──────────────────────────────────
        legal_req = build_request(
            agent_name="legal_intelligence_agent",
            payload=normalized,
            context={"case_id": case_id},
        )
        legal_resp = await self._legal.run(legal_req)
        audit_id = await self._persist_audit(db, case_id, legal_resp)
        audit_ids.append(audit_id)
        summaries.append(_to_summary(legal_resp))
        all_warnings.extend(legal_resp.warnings)

        if not is_success(legal_resp):
            await case_repo.update_status(case_id, "partial")
            return self._failure_report(
                report_id, case_input.title, legal_resp,
                (time.perf_counter() - t0) * 1000, summaries,
                case_id=case_id,
            )

        legal_payload = legal_resp.output_payload

        # ── Step 3: Fairness Supervisor Agent ─────────────────────────────────
        fairness_input = {
            **normalized,
            "composite_risk_score": legal_payload.get("composite_risk_score", 0.5),
        }
        fairness_req = build_request(
            agent_name="fairness_supervisor_agent",
            payload=fairness_input,
            context={"case_id": case_id},
        )
        fairness_resp = await self._fairness.run(fairness_req)
        audit_id = await self._persist_audit(db, case_id, fairness_resp)
        audit_ids.append(audit_id)
        summaries.append(_to_summary(fairness_resp))
        all_warnings.extend(fairness_resp.warnings)

        fairness_payload = fairness_resp.output_payload

        # ── Step 4: Assemble final report ──────────────────────────────────────
        total_ms = (time.perf_counter() - t0) * 1000

        legal_result = LegalAnalysisResult(
            case_id=case_id,
            legal_elements=legal_payload.get("legal_elements", []),
            rule_matches=legal_payload.get("rule_matches", []),
            precedent_matches=legal_payload.get("precedent_matches", []),
            composite_risk_score=legal_payload.get("composite_risk_score", 0.0),
            risk_level=legal_payload.get("risk_level", "unknown"),
            recommendations=legal_payload.get("recommendations", []),
            confidence=legal_payload.get("confidence", 0.0),
        )

        fairness_result = FairnessReport(
            case_id=case_id,
            overall_fairness_score=fairness_payload.get("overall_fairness_score", 1.0),
            bias_detected=fairness_payload.get("bias_detected", False),
            disparity_flags=fairness_payload.get("disparity_flags", []),
            demographic_analysis=fairness_payload.get("demographic_analysis", {}),
            anomaly_details=fairness_payload.get("anomaly_details", []),
            recommendations=fairness_payload.get("recommendations", []),
            confidence=fairness_payload.get("confidence", 0.0),
        )

        overall_risk = legal_result.composite_risk_score
        overall_fairness = fairness_result.overall_fairness_score

        final_recs = list(
            dict.fromkeys(
                legal_result.recommendations + fairness_result.recommendations
            )
        )[:10]

        explanation = _build_explanation(
            legal_result, fairness_result, all_warnings
        )

        await case_repo.update_status(case_id, "completed")

        report = FinalCaseAnalysisReport(
            report_id=report_id,
            case_id=case_id,
            case_title=case_input.title,
            legal_analysis=legal_result,
            fairness_report=fairness_result,
            overall_risk_score=overall_risk,
            overall_risk_level=legal_result.risk_level,
            overall_fairness_score=overall_fairness,
            pipeline_status="completed",
            final_recommendations=final_recs,
            agent_summaries=summaries,
            total_execution_time_ms=round(total_ms, 2),
            generated_at=utcnow(),
            explanation=explanation,
            audit_trail_ids=audit_ids,
        )

        logger.info(
            "orchestrator_pipeline_complete",
            report_id=report_id,
            case_id=case_id,
            risk_level=legal_result.risk_level,
            bias_detected=fairness_result.bias_detected,
            total_ms=round(total_ms, 2),
        )

        return report

    # ── Private helpers ───────────────────────────────────────────────────────

    async def _persist_audit(
        self,
        db: AsyncSession,
        case_id: Optional[str],
        response: AgentResponse,
    ) -> str:
        try:
            repo = AuditLogRepository(db)
            log = await repo.create(
                case_id=case_id or "pre-intake",
                agent_name=response.agent_name,
                event_type="agent_execution",
                status=response.status,
                output_summary=str(response.output_payload)[:500],
                execution_time_ms=response.execution_time_ms,
                error_message=response.error,
                metadata_json={
                    "confidence": response.confidence_score,
                    "warnings": response.warnings,
                },
            )
            return log.id
        except Exception as exc:
            logger.warning("audit_log_persist_failed", error=str(exc))
            return generate_uuid()

    def _failure_report(
        self,
        report_id: str,
        title: str,
        failed_response: AgentResponse,
        total_ms: float,
        summaries: List[AgentExecutionSummary],
        case_id: Optional[str] = None,
    ) -> FinalCaseAnalysisReport:
        empty_legal = LegalAnalysisResult(
            case_id=case_id or report_id,
            legal_elements=[],
            rule_matches=[],
            precedent_matches=[],
            composite_risk_score=0.0,
            risk_level="unknown",
            recommendations=["Pipeline failed — manual review required."],
            confidence=0.0,
        )
        empty_fairness = FairnessReport(
            case_id=case_id or report_id,
            overall_fairness_score=0.0,
            bias_detected=False,
            disparity_flags=[],
            demographic_analysis={},
            anomaly_details=[],
            recommendations=["Pipeline failed — fairness analysis unavailable."],
            confidence=0.0,
        )
        return FinalCaseAnalysisReport(
            report_id=report_id,
            case_id=case_id or report_id,
            case_title=title,
            legal_analysis=empty_legal,
            fairness_report=empty_fairness,
            overall_risk_score=0.0,
            overall_risk_level="unknown",
            overall_fairness_score=0.0,
            pipeline_status="failed",
            final_recommendations=["Pipeline failure — manual review required."],
            agent_summaries=summaries,
            total_execution_time_ms=round(total_ms, 2),
            generated_at=utcnow(),
            explanation=f"Pipeline halted at {failed_response.agent_name}: {failed_response.error}",
            audit_trail_ids=[],
        )


# ── Module-level helpers ──────────────────────────────────────────────────────

def _to_summary(resp: AgentResponse) -> AgentExecutionSummary:
    return AgentExecutionSummary(
        agent_name=resp.agent_name,
        status=resp.status,
        execution_time_ms=round(resp.execution_time_ms, 2),
        confidence_score=resp.confidence_score,
        warnings=resp.warnings,
        error=resp.error,
    )


def _build_explanation(
    legal: LegalAnalysisResult,
    fairness: FairnessReport,
    warnings: list[str],
) -> str:
    parts = [
        f"Risk level assessed as '{legal.risk_level}' "
        f"(score: {legal.composite_risk_score:.2f}, confidence: {legal.confidence:.2f}).",
        f"Fairness score: {fairness.overall_fairness_score:.2f}. "
        f"Bias {'detected' if fairness.bias_detected else 'not detected'}.",
    ]
    if warnings:
        unique_warnings = list(dict.fromkeys(warnings))[:5]
        parts.append("Warnings: " + "; ".join(unique_warnings) + ".")
    top_elements = [
        e["element"]
        for e in sorted(legal.legal_elements, key=lambda x: x.get("score", 0), reverse=True)[:3]
    ]
    if top_elements:
        parts.append(f"Top legal elements detected: {', '.join(top_elements)}.")
    return " ".join(parts)
