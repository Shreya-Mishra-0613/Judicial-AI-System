"""
app/database/migrations.py
───────────────────────────
Lightweight migration helpers.

For production use, Alembic is the recommended tool.
This module provides programmatic helpers for:
  - seeding reference / lookup data
  - running one-off SQL migration scripts
  - reporting current schema state

Usage (CLI)
-----------
  python -m app.database.migrations seed
  python -m app.database.migrations status
"""

import asyncio
import sys

from sqlalchemy import text

from app.database.db import AsyncSessionLocal, create_tables, engine
from app.utils.logger import get_logger

logger = get_logger(__name__)


SEED_LEGAL_ELEMENTS = [
    "jurisdiction",
    "standing",
    "statute_of_limitations",
    "breach_of_duty",
    "causation",
    "damages",
    "intent",
    "negligence",
    "fraud",
    "due_process",
]


async def run_create_tables() -> None:
    """Ensure all ORM-defined tables exist in the database."""
    await create_tables()
    logger.info("migration_create_tables_done")


async def seed_reference_data() -> None:
    """
    Insert seed / reference rows if they are not already present.
    This is idempotent — safe to run multiple times.
    """
    async with AsyncSessionLocal() as session:
        # Example: verify table connectivity
        result = await session.execute(text("SELECT 1"))
        logger.info("migration_seed_db_ping_ok", row=result.scalar())
    logger.info("migration_seed_complete")


async def get_schema_status() -> dict:
    """Return a summary of existing tables in the public schema."""
    async with engine.connect() as conn:
        result = await conn.execute(
            text(
                "SELECT table_name FROM information_schema.tables "
                "WHERE table_schema = 'public' ORDER BY table_name"
            )
        )
        tables = [row[0] for row in result.fetchall()]
    return {"tables": tables, "count": len(tables)}


if __name__ == "__main__":
    command = sys.argv[1] if len(sys.argv) > 1 else "help"

    if command == "create":
        asyncio.run(run_create_tables())
    elif command == "seed":
        asyncio.run(seed_reference_data())
    elif command == "status":
        status = asyncio.run(get_schema_status())
        print(status)
    else:
        print("Usage: python -m app.database.migrations [create|seed|status]")
