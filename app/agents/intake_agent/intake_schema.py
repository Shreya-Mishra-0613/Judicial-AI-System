"""
app/agents/intake_agent/intake_schema.py
─────────────────────────────────────────
Internal schemas for the Intake Agent pipeline.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class DocumentRecord(BaseModel):
    filename: str
    content: str
    file_type: Optional[str] = None
    char_count: int = 0
    word_count: int = 0


class NormalizedCase(BaseModel):
    """Fully preprocessed case ready for downstream agents."""

    case_id: str
    title: str
    case_number: Optional[str]
    jurisdiction: Optional[str]
    case_type: Optional[str]
    normalized_text: str
    original_length: int
    normalized_length: int
    documents: List[DocumentRecord] = Field(default_factory=list)
    citations: List[str] = Field(default_factory=list)
    date_references: List[str] = Field(default_factory=list)
    section_refs: List[str] = Field(default_factory=list)
    metadata: Dict[str, Any] = Field(default_factory=dict)
    intake_hash: str
    created_at: datetime
