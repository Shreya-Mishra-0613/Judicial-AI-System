"""
app/schemas/case_schema.py
──────────────────────────
Pydantic schemas for case input / output.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field, field_validator


class CaseDocumentInput(BaseModel):
    filename: str = Field(..., max_length=512)
    content: str = Field(..., description="Raw text content of the document")
    file_type: Optional[str] = Field(default=None, max_length=64)


class CaseInput(BaseModel):
    """Payload accepted by POST /cases/analyze."""

    title: str = Field(..., min_length=3, max_length=512)
    case_number: Optional[str] = Field(default=None, max_length=128)
    jurisdiction: Optional[str] = Field(default=None, max_length=256)
    case_type: Optional[str] = Field(default=None, max_length=128)
    raw_text: str = Field(..., min_length=10, description="Primary case text / filing")
    documents: List[CaseDocumentInput] = Field(default_factory=list)
    metadata: Optional[Dict[str, Any]] = Field(default=None)

    @field_validator("raw_text")
    @classmethod
    def validate_text_length(cls, v: str) -> str:
        if len(v) > 2_000_000:
            raise ValueError("raw_text exceeds 2 MB character limit")
        return v


class CaseObject(BaseModel):
    """Normalised case representation produced by the Intake Agent."""

    case_id: str
    title: str
    case_number: Optional[str]
    jurisdiction: Optional[str]
    case_type: Optional[str]
    normalized_text: str
    document_count: int
    metadata: Dict[str, Any]
    intake_hash: str
    created_at: datetime


class CaseResponse(BaseModel):
    """Stored case returned by GET /cases/{case_id}."""

    id: str
    title: str
    case_number: Optional[str]
    jurisdiction: Optional[str]
    case_type: Optional[str]
    status: str
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class OverrideInput(BaseModel):
    """Payload for POST /cases/{case_id}/override."""

    reviewer_id: Optional[str] = None
    override_decision: str = Field(..., min_length=5)
    justification: Optional[str] = None
    override_type: str = Field(default="full", pattern="^(full|partial|flagged)$")
