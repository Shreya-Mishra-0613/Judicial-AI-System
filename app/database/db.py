"""
app/database/db.py
──────────────────
SQLAlchemy async engine, session factory, and table-creation helper.
"""

from __future__ import annotations

from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import DeclarativeBase

from app.core.config import settings
from app.utils.logger import get_logger

logger = get_logger(__name__)


class Base(DeclarativeBase):
    """Shared declarative base for all ORM models."""


# ── Engine ────────────────────────────────────────────────────────────────────
# ── Engine ────────────────────────────────────────────────────────────────────
if settings.database_url.startswith("sqlite"):
    engine: AsyncEngine = create_async_engine(
        settings.database_url,
        echo=settings.db_echo,
    )
else:
    engine: AsyncEngine = create_async_engine(
        settings.database_url,
        echo=settings.db_echo,
        pool_size=settings.db_pool_size,
        max_overflow=settings.db_max_overflow,
        pool_pre_ping=True,
    )

# ── Session factory ───────────────────────────────────────────────────────────
AsyncSessionLocal: async_sessionmaker[AsyncSession] = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autoflush=False,
)


async def create_tables() -> None:
    """
    Create all tables defined via the ORM (idempotent — uses CREATE IF NOT EXISTS).
    Import models here to ensure they are registered before metadata.create_all.
    """
    from app.database import models as _models  # noqa: F401 — side-effect import

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    logger.info("db_tables_created_or_verified")


async def drop_tables() -> None:
    """Drop all tables — destructive, used only in test teardown."""
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    logger.warning("db_tables_dropped")
