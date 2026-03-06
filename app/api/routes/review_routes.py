"""
app/api/routes/review_routes.py
────────────────────────────────
Review / audit endpoints for human oversight.

GET /review/audit-logs           — Recent audit log entries
GET /review/cases/{case_id}/logs — Logs for a specific case
GET /review/fairness-flags       — Cases with active bias flags
GET /review/agent-status         — Live agent execution buffer
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dependencies import get_db
from app.database.repositories import AuditLogRepository, CaseRepository, FairnessReportRepository
from app.memory.agent_logs import agent_log_buffer
from app.utils.logger import get_logger

router = APIRouter(prefix="/review", tags=["Review & Audit"])
logger = get_logger(__name__)


# ── GET /review/audit-logs ────────────────────────────────────────────────────

@router.get("/audit-logs", summary="Get recent audit log entries")
async def get_audit_logs(
    limit: int = Query(default=50, ge=1, le=500),
    db: AsyncSession = Depends(get_db),
) -> dict:
    repo = AuditLogRepository(db)
    logs = await repo.list_all(limit=limit)
    return {
        "count": len(logs),
        "logs": [
            {
                "id": log.id,
                "case_id": log.case_id,
                "agent_name": log.agent_name,
                "event_type": log.event_type,
                "status": log.status,
                "execution_time_ms": log.execution_time_ms,
                "created_at": log.created_at.isoformat(),
            }
            for log in logs
        ],
    }


# ── GET /review/cases/{case_id}/logs ─────────────────────────────────────────

@router.get("/cases/{case_id}/logs", summary="Get audit logs for a case")
async def get_case_logs(
    case_id: str,
    db: AsyncSession = Depends(get_db),
) -> dict:
    repo = AuditLogRepository(db)
    logs = await repo.list_by_case(case_id)
    return {
        "case_id": case_id,
        "count": len(logs),
        "logs": [
            {
                "id": log.id,
                "agent_name": log.agent_name,
                "status": log.status,
                "execution_time_ms": log.execution_time_ms,
                "error_message": log.error_message,
                "created_at": log.created_at.isoformat(),
            }
            for log in logs
        ],
    }


# ── GET /review/fairness-flags ────────────────────────────────────────────────

@router.get("/fairness-flags", summary="Get cases with active fairness flags")
async def get_fairness_flags(
    db: AsyncSession = Depends(get_db),
) -> dict:
    repo = FairnessReportRepository(db)
    reports = await repo.list_all(limit=200)
    flagged = [r for r in reports if r.bias_detected]
    return {
        "total_with_bias": len(flagged),
        "cases": [
            {
                "case_id": r.case_id,
                "fairness_score": r.overall_fairness_score,
                "disparity_flags": r.disparity_flags,
                "created_at": r.created_at.isoformat(),
            }
            for r in flagged
        ],
    }


# ── GET /review/agent-status ──────────────────────────────────────────────────

@router.get("/agent-status", summary="Get in-memory agent execution log")
async def get_agent_status(
    n: int = Query(default=20, ge=1, le=200),
) -> dict:
    recent = agent_log_buffer.recent(n=n)
    return {
        "buffer_size": agent_log_buffer.size,
        "entries": recent,
    }
