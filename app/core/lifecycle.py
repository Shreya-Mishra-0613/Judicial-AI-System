"""
app/core/lifecycle.py
─────────────────────
FastAPI lifespan handler — runs startup and shutdown logic once.
NLP processing uses lightweight regex-based utilities (no spaCy dependency).
"""

from __future__ import annotations

import os
from contextlib import asynccontextmanager
from typing import AsyncGenerator

from fastapi import FastAPI

from app.core.config import settings
from app.database.db import create_tables, engine
from app.utils.logger import get_logger

logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """
    Application lifespan context manager.

    Startup:
      - Ensure output directories exist
      - Create DB tables (idempotent)
      - Initialise vector store state

    Shutdown:
      - Dispose DB engine connection pool
    """
    # ── Startup ──────────────────────────────────────────────────────────────
    logger.info("startup_begin", env=settings.app_env)

    # Ensure data directories exist
    os.makedirs(settings.vector_db_path, exist_ok=True)
    os.makedirs("./data/logs", exist_ok=True)

    # Create database tables
    await create_tables()
    logger.info("db_tables_ready")

    # Initialise vector store state (lazy — actual data loaded by retrieval_engine)
    app.state.vector_db_path = settings.vector_db_path
    app.state.vector_db_backend = settings.vector_db_backend

    logger.info("startup_complete", version=settings.app_version)

    yield  # ── Application runs here ────────────────────────────────────────

    # ── Shutdown ─────────────────────────────────────────────────────────────
    logger.info("shutdown_begin")
    await engine.dispose()
    logger.info("shutdown_complete")
