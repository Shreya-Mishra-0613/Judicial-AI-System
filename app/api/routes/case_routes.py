"""
app/api/routes/case_routes.py
──────────────────────────────
Case management endpoints.

POST /cases/analyze        — Run full AI pipeline
GET  /cases/{case_id}      — Retrieve stored case
GET  /cases/{case_id}/analysis  — Return agent analysis result
POST /cases/{case_id}/override  — Judicial override
"""

from __future__ import annotations

from typing import Dict, Optional

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.orchestrator.orchestrator import Orchestrator
from app.core.dependencies import get_current_user_optional, get_db
from app.database.repositories import (
    AuditLogRepository,
    CaseRepository,
    FairnessReportRepository,
    JudicialOverrideRepository,
    LegalElementScoreRepository,
    RiskFlagRepository,
)
from app.schemas.case_schema import CaseInput, CaseResponse, OverrideInput
from app.schemas.final_report_schema import FinalCaseAnalysisReport
from app.utils.logger import get_logger

router = APIRouter(prefix="/cases", tags=["Cases"])
logger = get_logger(__name__)

# Shared orchestrator instance (agents are stateless across requests)
_orchestrator = Orchestrator()


# ── POST /cases/analyze ───────────────────────────────────────────────────────

@router.post(
    "/analyze",
    response_model=FinalCaseAnalysisReport,
    status_code=status.HTTP_200_OK,
    summary="Analyze a legal case",
    description=(
        "Submit a case filing.  Triggers the full multi-agent pipeline "
        "(Intake → Legal Intelligence → Fairness Supervisor) and returns "
        "a comprehensive analysis report."
    ),
)
async def analyze_case(
    case_input: CaseInput,
    db: AsyncSession = Depends(get_db),
    current_user: Optional[Dict] = Depends(get_current_user_optional),
) -> FinalCaseAnalysisReport:
    logger.info(
        "api_analyze_case",
        title=case_input.title,
        user=current_user.get("sub") if current_user else "anonymous",
    )
    try:
        report = await _orchestrator.analyze(case_input, db)
    except Exception as exc:
        logger.exception("api_analyze_case_error", error=str(exc))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Analysis pipeline failed: {exc}",
        ) from exc
    return report


# ── GET /cases/{case_id} ──────────────────────────────────────────────────────

@router.get(
    "/{case_id}",
    response_model=CaseResponse,
    summary="Retrieve a case",
)
async def get_case(
    case_id: str,
    db: AsyncSession = Depends(get_db),
) -> CaseResponse:
    repo = CaseRepository(db)
    case = await repo.get(case_id)
    if case is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Case '{case_id}' not found.",
        )
    return CaseResponse.model_validate(case)


# ── GET /cases/{case_id}/analysis ─────────────────────────────────────────────

@router.get(
    "/{case_id}/analysis",
    summary="Retrieve stored analysis for a case",
)
async def get_case_analysis(
    case_id: str,
    db: AsyncSession = Depends(get_db),
) -> dict:
    case_repo = CaseRepository(db)
    case = await case_repo.get(case_id)
    if case is None:
        raise HTTPException(status_code=404, detail=f"Case '{case_id}' not found.")

    scores_repo = LegalElementScoreRepository(db)
    flags_repo = RiskFlagRepository(db)
    fairness_repo = FairnessReportRepository(db)
    audit_repo = AuditLogRepository(db)

    legal_scores = await scores_repo.list_by_case(case_id)
    risk_flags = await flags_repo.list_by_case(case_id)
    latest_fairness = await fairness_repo.latest_by_case(case_id)
    audit_logs = await audit_repo.list_by_case(case_id)

    return {
        "case_id": case_id,
        "status": case.status,
        "legal_element_scores": [
            {
                "element": s.element_name,
                "score": s.score,
                "confidence": s.confidence,
                "rule_triggered": s.rule_triggered,
            }
            for s in legal_scores
        ],
        "risk_flags": [
            {
                "type": f.flag_type,
                "severity": f.severity,
                "description": f.description,
                "resolved": f.resolved,
            }
            for f in risk_flags
        ],
        "fairness_report": {
            "score": latest_fairness.overall_fairness_score,
            "bias_detected": latest_fairness.bias_detected,
            "disparity_flags": latest_fairness.disparity_flags,
        }
        if latest_fairness
        else None,
        "audit_log_count": len(audit_logs),
    }


# ── POST /cases/{case_id}/override ────────────────────────────────────────────

@router.post(
    "/{case_id}/override",
    status_code=status.HTTP_201_CREATED,
    summary="Submit a judicial override",
)
async def submit_override(
    case_id: str,
    override_input: OverrideInput,
    db: AsyncSession = Depends(get_db),
    current_user: Optional[Dict] = Depends(get_current_user_optional),
) -> dict:
    case_repo = CaseRepository(db)
    case = await case_repo.get(case_id)
    if case is None:
        raise HTTPException(status_code=404, detail=f"Case '{case_id}' not found.")

    override_repo = JudicialOverrideRepository(db)
    override = await override_repo.create(
        case_id=case_id,
        reviewer_id=override_input.reviewer_id or (current_user or {}).get("sub"),
        original_recommendation=None,
        override_decision=override_input.override_decision,
        justification=override_input.justification,
        override_type=override_input.override_type,
    )

    logger.info(
        "api_judicial_override",
        case_id=case_id,
        override_id=override.id,
        type=override.override_type,
    )

    return {
        "override_id": override.id,
        "case_id": case_id,
        "override_type": override.override_type,
        "created_at": override.created_at.isoformat(),
    }
