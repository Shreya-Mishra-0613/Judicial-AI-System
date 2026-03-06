"""
app/utils/file_handler.py
─────────────────────────
Async file I/O helpers for document ingestion.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Literal, Optional, Set

import aiofiles

from app.utils.logger import get_logger

logger = get_logger(__name__)

ALLOWED_EXTENSIONS: Set[str] = {".pdf", ".txt", ".docx", ".doc", ".json", ".xml"}
MAX_FILE_SIZE_BYTES: int = 50 * 1024 * 1024  # 50 MB


class FileHandlerError(Exception):
    """Raised on file validation or I/O errors."""


async def read_text_file(path: "str | Path") -> str:
    """
    Read a plain-text file asynchronously and return its content.

    Raises
    ------
    FileHandlerError
        If the file is missing, too large, or has a disallowed extension.
    """
    path = Path(path)

    if not path.exists():
        raise FileHandlerError(f"File not found: {path}")

    if path.suffix.lower() not in ALLOWED_EXTENSIONS:
        raise FileHandlerError(
            f"Extension '{path.suffix}' not allowed. "
            f"Permitted: {', '.join(sorted(ALLOWED_EXTENSIONS))}"
        )

    file_size = path.stat().st_size
    if file_size > MAX_FILE_SIZE_BYTES:
        raise FileHandlerError(
            f"File exceeds maximum size ({file_size} > {MAX_FILE_SIZE_BYTES} bytes)"
        )

    async with aiofiles.open(path, mode="r", encoding="utf-8", errors="replace") as fh:
        content = await fh.read()

    logger.info("file_read", path=str(path), size_bytes=file_size)
    return content


async def write_text_file(path: "str | Path", content: str) -> None:
    """Write *content* to *path*, creating parent directories as needed."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)

    async with aiofiles.open(path, mode="w", encoding="utf-8") as fh:
        await fh.write(content)

    logger.info("file_written", path=str(path), size_bytes=len(content.encode()))


def validate_upload_extension(
    filename: str,
    allowed: Optional[Set[str]] = None,
) -> Literal[True]:
    """
    Validate that *filename* has an allowed extension.

    Raises
    ------
    FileHandlerError
        On disallowed extension.
    """
    ext = Path(filename).suffix.lower()
    permitted = allowed or ALLOWED_EXTENSIONS
    if ext not in permitted:
        raise FileHandlerError(
            f"File type '{ext}' is not permitted. "
            f"Allowed: {', '.join(sorted(permitted))}"
        )
    return True


def get_safe_filename(filename: str) -> str:
    """Sanitize *filename* by keeping only safe characters."""
    stem = Path(filename).stem
    suffix = Path(filename).suffix
    safe_stem = "".join(c for c in stem if c.isalnum() or c in "-_")
    return f"{safe_stem[:100]}{suffix}"
