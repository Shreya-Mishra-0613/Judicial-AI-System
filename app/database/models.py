"""
app/database/models.py
──────────────────────
SQLAlchemy ORM models for the Legal AI system.

Tables
------
cases               — Top-level case record
case_documents      — Uploaded documents attached to a case
legal_element_scores — Per-element scores from the Legal Agent
risk_flags          — Risk flags raised during analysis
fairness_reports    — Fairness Supervisor output
audit_logs          — Immutable audit trail of agent executions
judicial_overrides  — Judge / reviewer manual override records
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Dict, List, Optional

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.db import Base


def _utcnow() -> datetime:
    return datetime.now(tz=timezone.utc)


def _uuid() -> str:
    return str(uuid.uuid4())


# ── Case ──────────────────────────────────────────────────────────────────────

class Case(Base):
    __tablename__ = "cases"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    title: Mapped[str] = mapped_column(String(512), nullable=False)
    case_number: Mapped[Optional[str]] = mapped_column(String(128), nullable=True, index=True)
    jurisdiction: Mapped[Optional[str]] = mapped_column(String(256), nullable=True)
    case_type: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    status: Mapped[str] = mapped_column(String(64), default="pending", nullable=False)
    raw_text: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    normalized_text: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    metadata_json: Mapped[Optional[Dict]] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, onupdate=_utcnow
    )

    # Relationships
    documents: Mapped[List["CaseDocument"]] = relationship(
        "CaseDocument", back_populates="case", cascade="all, delete-orphan"
    )
    legal_scores: Mapped[List["LegalElementScore"]] = relationship(
        "LegalElementScore", back_populates="case", cascade="all, delete-orphan"
    )
    risk_flags: Mapped[List["RiskFlag"]] = relationship(
        "RiskFlag", back_populates="case", cascade="all, delete-orphan"
    )
    fairness_reports: Mapped[List["FairnessReport"]] = relationship(
        "FairnessReport", back_populates="case", cascade="all, delete-orphan"
    )
    audit_logs: Mapped[List["AuditLog"]] = relationship(
        "AuditLog", back_populates="case", cascade="all, delete-orphan"
    )
    judicial_overrides: Mapped[List["JudicialOverride"]] = relationship(
        "JudicialOverride", back_populates="case", cascade="all, delete-orphan"
    )

    def __repr__(self) -> str:
        return f"<Case id={self.id!r} title={self.title!r} status={self.status!r}>"


# ── CaseDocument ──────────────────────────────────────────────────────────────

class CaseDocument(Base):
    __tablename__ = "case_documents"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    case_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("cases.id", ondelete="CASCADE"), nullable=False, index=True
    )
    filename: Mapped[str] = mapped_column(String(512), nullable=False)
    file_type: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    file_size_bytes: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    storage_path: Mapped[Optional[str]] = mapped_column(String(1024), nullable=True)
    content_hash: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    extracted_text: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)

    case: Mapped["Case"] = relationship("Case", back_populates="documents")

    def __repr__(self) -> str:
        return f"<CaseDocument id={self.id!r} filename={self.filename!r}>"


# ── LegalElementScore ─────────────────────────────────────────────────────────

class LegalElementScore(Base):
    __tablename__ = "legal_element_scores"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    case_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("cases.id", ondelete="CASCADE"), nullable=False, index=True
    )
    element_name: Mapped[str] = mapped_column(String(256), nullable=False)
    score: Mapped[float] = mapped_column(Float, nullable=False)
    confidence: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    rule_triggered: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    evidence_text: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    precedent_ids: Mapped[Optional[List]] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)

    case: Mapped["Case"] = relationship("Case", back_populates="legal_scores")

    def __repr__(self) -> str:
        return f"<LegalElementScore element={self.element_name!r} score={self.score}>"


# ── RiskFlag ──────────────────────────────────────────────────────────────────

class RiskFlag(Base):
    __tablename__ = "risk_flags"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    case_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("cases.id", ondelete="CASCADE"), nullable=False, index=True
    )
    flag_type: Mapped[str] = mapped_column(String(128), nullable=False)
    severity: Mapped[str] = mapped_column(String(32), nullable=False)  # low|medium|high|critical
    description: Mapped[str] = mapped_column(Text, nullable=False)
    source_agent: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    resolved: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)

    case: Mapped["Case"] = relationship("Case", back_populates="risk_flags")

    def __repr__(self) -> str:
        return f"<RiskFlag type={self.flag_type!r} severity={self.severity!r}>"


# ── FairnessReport ────────────────────────────────────────────────────────────

class FairnessReport(Base):
    __tablename__ = "fairness_reports"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    case_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("cases.id", ondelete="CASCADE"), nullable=False, index=True
    )
    overall_fairness_score: Mapped[float] = mapped_column(Float, nullable=False)
    bias_detected: Mapped[bool] = mapped_column(Boolean, default=False)
    disparity_flags: Mapped[Optional[List]] = mapped_column(JSON, nullable=True)
    demographic_analysis: Mapped[Optional[Dict]] = mapped_column(JSON, nullable=True)
    anomaly_details: Mapped[Optional[List]] = mapped_column(JSON, nullable=True)
    recommendations: Mapped[Optional[List]] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)

    case: Mapped["Case"] = relationship("Case", back_populates="fairness_reports")

    def __repr__(self) -> str:
        return (
            f"<FairnessReport case={self.case_id!r} "
            f"score={self.overall_fairness_score} bias={self.bias_detected}>"
        )


# ── AuditLog ──────────────────────────────────────────────────────────────────

class AuditLog(Base):
    __tablename__ = "audit_logs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    case_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("cases.id", ondelete="CASCADE"), nullable=False, index=True
    )
    agent_name: Mapped[str] = mapped_column(String(128), nullable=False)
    event_type: Mapped[str] = mapped_column(String(128), nullable=False)
    status: Mapped[str] = mapped_column(String(64), nullable=False)  # success|failure|warning
    input_summary: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    output_summary: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    execution_time_ms: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    metadata_json: Mapped[Optional[Dict]] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)

    case: Mapped["Case"] = relationship("Case", back_populates="audit_logs")

    def __repr__(self) -> str:
        return f"<AuditLog agent={self.agent_name!r} event={self.event_type!r} status={self.status!r}>"


# ── JudicialOverride ──────────────────────────────────────────────────────────

class JudicialOverride(Base):
    __tablename__ = "judicial_overrides"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    case_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("cases.id", ondelete="CASCADE"), nullable=False, index=True
    )
    reviewer_id: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    original_recommendation: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    override_decision: Mapped[str] = mapped_column(Text, nullable=False)
    justification: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    override_type: Mapped[str] = mapped_column(String(64), nullable=False)  # full|partial|flagged
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)

    case: Mapped["Case"] = relationship("Case", back_populates="judicial_overrides")

    def __repr__(self) -> str:
        return f"<JudicialOverride case={self.case_id!r} type={self.override_type!r}>"
