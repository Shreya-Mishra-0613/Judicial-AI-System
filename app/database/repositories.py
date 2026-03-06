"""
app/database/repositories.py
─────────────────────────────
Repository pattern: all database access goes through these classes.
Each repository owns one model and exposes async CRUD operations.

Python 3.11 compatible — uses TypeVar + Generic instead of PEP 695 syntax.
"""

from __future__ import annotations

from typing import Any, Generic, Optional, Sequence, TypeVar

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.database.models import (
    AuditLog,
    Case,
    CaseDocument,
    FairnessReport,
    JudicialOverride,
    LegalElementScore,
    RiskFlag,
)
from app.utils.helpers import generate_uuid, utcnow
from app.utils.logger import get_logger

logger = get_logger(__name__)

# ── Generic TypeVar ───────────────────────────────────────────────────────────
T = TypeVar("T")


# ── Base repository ───────────────────────────────────────────────────────────

class BaseRepository(Generic[T]):
    """Generic async repository providing common CRUD helpers."""

    model: type

    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def get(self, record_id: str) -> Optional[T]:
        result = await self.db.execute(
            select(self.model).where(self.model.id == record_id)
        )
        return result.scalars().first()

    async def list_all(self, limit: int = 100, offset: int = 0) -> Sequence[T]:
        result = await self.db.execute(
            select(self.model).limit(limit).offset(offset)
        )
        return result.scalars().all()

    async def save(self, instance: T) -> T:
        self.db.add(instance)
        await self.db.flush()
        await self.db.refresh(instance)  # type: ignore[arg-type]
        return instance

    async def delete(self, record_id: str) -> bool:
        instance = await self.get(record_id)
        if instance is None:
            return False
        await self.db.delete(instance)
        await self.db.flush()
        return True


# ── Case repository ───────────────────────────────────────────────────────────

class CaseRepository(BaseRepository[Case]):
    model = Case

    async def create(self, **kwargs: Any) -> Case:
        case = Case(id=generate_uuid(), **kwargs)
        return await self.save(case)

    async def update_status(self, case_id: str, status: str) -> Optional[Case]:
        await self.db.execute(
            update(Case)
            .where(Case.id == case_id)
            .values(status=status, updated_at=utcnow())
        )
        await self.db.flush()
        return await self.get(case_id)

    async def get_by_case_number(self, case_number: str) -> Optional[Case]:
        result = await self.db.execute(
            select(Case).where(Case.case_number == case_number)
        )
        return result.scalars().first()


# ── CaseDocument repository ───────────────────────────────────────────────────

class CaseDocumentRepository(BaseRepository[CaseDocument]):
    model = CaseDocument

    async def create(self, case_id: str, **kwargs: Any) -> CaseDocument:
        doc = CaseDocument(id=generate_uuid(), case_id=case_id, **kwargs)
        return await self.save(doc)

    async def list_by_case(self, case_id: str) -> Sequence[CaseDocument]:
        result = await self.db.execute(
            select(CaseDocument).where(CaseDocument.case_id == case_id)
        )
        return result.scalars().all()


# ── LegalElementScore repository ──────────────────────────────────────────────

class LegalElementScoreRepository(BaseRepository[LegalElementScore]):
    model = LegalElementScore

    async def create(self, case_id: str, **kwargs: Any) -> LegalElementScore:
        score = LegalElementScore(id=generate_uuid(), case_id=case_id, **kwargs)
        return await self.save(score)

    async def list_by_case(self, case_id: str) -> Sequence[LegalElementScore]:
        result = await self.db.execute(
            select(LegalElementScore).where(LegalElementScore.case_id == case_id)
        )
        return result.scalars().all()


# ── RiskFlag repository ───────────────────────────────────────────────────────

class RiskFlagRepository(BaseRepository[RiskFlag]):
    model = RiskFlag

    async def create(self, case_id: str, **kwargs: Any) -> RiskFlag:
        flag = RiskFlag(id=generate_uuid(), case_id=case_id, **kwargs)
        return await self.save(flag)

    async def list_by_case(self, case_id: str) -> Sequence[RiskFlag]:
        result = await self.db.execute(
            select(RiskFlag).where(RiskFlag.case_id == case_id)
        )
        return result.scalars().all()

    async def resolve_flag(self, flag_id: str) -> Optional[RiskFlag]:
        await self.db.execute(
            update(RiskFlag).where(RiskFlag.id == flag_id).values(resolved=True)
        )
        await self.db.flush()
        return await self.get(flag_id)


# ── FairnessReport repository ─────────────────────────────────────────────────

class FairnessReportRepository(BaseRepository[FairnessReport]):
    model = FairnessReport

    async def create(self, case_id: str, **kwargs: Any) -> FairnessReport:
        report = FairnessReport(id=generate_uuid(), case_id=case_id, **kwargs)
        return await self.save(report)

    async def latest_by_case(self, case_id: str) -> Optional[FairnessReport]:
        result = await self.db.execute(
            select(FairnessReport)
            .where(FairnessReport.case_id == case_id)
            .order_by(FairnessReport.created_at.desc())
            .limit(1)
        )
        return result.scalars().first()


# ── AuditLog repository ───────────────────────────────────────────────────────

class AuditLogRepository(BaseRepository[AuditLog]):
    model = AuditLog

    async def create(self, case_id: str, **kwargs: Any) -> AuditLog:
        log = AuditLog(id=generate_uuid(), case_id=case_id, **kwargs)
        return await self.save(log)

    async def list_by_case(
        self, case_id: str, limit: int = 200
    ) -> Sequence[AuditLog]:
        result = await self.db.execute(
            select(AuditLog)
            .where(AuditLog.case_id == case_id)
            .order_by(AuditLog.created_at.asc())
            .limit(limit)
        )
        return result.scalars().all()


# ── JudicialOverride repository ───────────────────────────────────────────────

class JudicialOverrideRepository(BaseRepository[JudicialOverride]):
    model = JudicialOverride

    async def create(self, case_id: str, **kwargs: Any) -> JudicialOverride:
        override = JudicialOverride(id=generate_uuid(), case_id=case_id, **kwargs)
        return await self.save(override)

    async def list_by_case(self, case_id: str) -> Sequence[JudicialOverride]:
        result = await self.db.execute(
            select(JudicialOverride).where(JudicialOverride.case_id == case_id)
        )
        return result.scalars().all()
