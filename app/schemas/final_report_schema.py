"""
app/schemas/final_report_schema.py
────────────────────────────────────
Schema for the combined final case analysis report
produced by the Orchestrator.
"""

from __future__ import annotations

from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, Field

from app.schemas.agent_response_schema import FairnessReport, LegalAnalysisResult


class AgentExecutionSummary(BaseModel):
    agent_name: str
    status: str
    execution_time_ms: float
    confidence_score: float
    warnings: List[str] = Field(default_factory=list)
    error: Optional[str] = None


class FinalCaseAnalysisReport(BaseModel):
    """
    Complete analysis report returned by POST /cases/analyze.
    Aggregates outputs from all three agents plus metadata.
    """

    report_id: str
    case_id: str
    case_title: str

    # ── Agent outputs ─────────────────────────────────────────────────────────
    legal_analysis: LegalAnalysisResult
    fairness_report: FairnessReport

    # ── Orchestrator summary ──────────────────────────────────────────────────
    overall_risk_score: float = Field(ge=0.0, le=1.0)
    overall_risk_level: str  # low | medium | high | critical
    overall_fairness_score: float = Field(ge=0.0, le=1.0)
    pipeline_status: str  # completed | partial | failed
    final_recommendations: List[str] = Field(default_factory=list)

    # ── Execution metadata ────────────────────────────────────────────────────
    agent_summaries: List[AgentExecutionSummary] = Field(default_factory=list)
    total_execution_time_ms: float
    generated_at: datetime

    # ── Explainability ────────────────────────────────────────────────────────
    explanation: Optional[str] = None
    audit_trail_ids: List[str] = Field(default_factory=list)
