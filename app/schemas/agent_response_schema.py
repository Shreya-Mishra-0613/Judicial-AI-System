"""
app/schemas/agent_response_schema.py
─────────────────────────────────────
Shared agent communication protocol schemas.
All inter-agent messages must conform to AgentRequest / AgentResponse.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field

from app.utils.helpers import generate_uuid, utcnow


class AgentRequest(BaseModel):
    """Message sent TO an agent."""

    request_id: str = Field(default_factory=generate_uuid)
    agent_name: str
    input_payload: Dict[str, Any]
    context: Dict[str, Any] = Field(default_factory=dict)
    timestamp: datetime = Field(default_factory=utcnow)


class AgentResponse(BaseModel):
    """Message returned FROM an agent."""

    request_id: str
    agent_name: str
    output_payload: Dict[str, Any]
    confidence_score: float = Field(ge=0.0, le=1.0)
    warnings: List[str] = Field(default_factory=list)
    execution_time_ms: float
    status: str = Field(default="success", pattern="^(success|failure|partial)$")
    error: Optional[str] = None
    timestamp: datetime = Field(default_factory=utcnow)


class LegalAnalysisResult(BaseModel):
    """Structured output of the Legal Intelligence Agent."""

    case_id: str
    legal_elements: List[Dict[str, Any]]
    rule_matches: List[Dict[str, Any]]
    precedent_matches: List[Dict[str, Any]]
    composite_risk_score: float = Field(ge=0.0, le=1.0)
    risk_level: str  # low | medium | high | critical
    recommendations: List[str]
    confidence: float = Field(ge=0.0, le=1.0)


class FairnessReport(BaseModel):
    """Structured output of the Fairness Supervisor Agent."""

    case_id: str
    overall_fairness_score: float = Field(ge=0.0, le=1.0)
    bias_detected: bool
    disparity_flags: List[Dict[str, Any]]
    demographic_analysis: Dict[str, Any]
    anomaly_details: List[Dict[str, Any]]
    recommendations: List[str]
    confidence: float = Field(ge=0.0, le=1.0)
