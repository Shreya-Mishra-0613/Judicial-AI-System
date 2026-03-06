"""
app/agents/intake_agent/intake_validator.py
─────────────────────────────────────────────
Schema validation and sanity checks for incoming case data.
"""

from __future__ import annotations

from typing import Optional

from app.schemas.case_schema import CaseInput
from app.utils.logger import get_logger

logger = get_logger(__name__)


class IntakeValidationError(Exception):
    """Raised when case input fails validation."""

    def __init__(self, message: str, field: Optional[str] = None) -> None:
        super().__init__(message)
        self.field = field


class IntakeValidator:
    """Validates and sanity-checks a CaseInput before processing."""

    MIN_TEXT_LENGTH = 20
    MAX_TEXT_LENGTH = 2_000_000
    MAX_DOCUMENTS = 50

    def validate(self, case_input: CaseInput) -> None:
        """
        Run all validation checks.

        Raises
        ------
        IntakeValidationError
            If any check fails.
        """
        self._validate_text(case_input.raw_text)
        self._validate_documents(case_input.documents)
        self._validate_jurisdiction(case_input.jurisdiction)
        logger.debug(
            "intake_validation_passed",
            title=case_input.title,
            text_len=len(case_input.raw_text),
            doc_count=len(case_input.documents),
        )

    def _validate_text(self, text: str) -> None:
        stripped = text.strip()
        if len(stripped) < self.MIN_TEXT_LENGTH:
            raise IntakeValidationError(
                f"raw_text must be at least {self.MIN_TEXT_LENGTH} characters.",
                field="raw_text",
            )
        if len(stripped) > self.MAX_TEXT_LENGTH:
            raise IntakeValidationError(
                f"raw_text exceeds maximum length of {self.MAX_TEXT_LENGTH} characters.",
                field="raw_text",
            )

    def _validate_documents(self, documents: list) -> None:
        if len(documents) > self.MAX_DOCUMENTS:
            raise IntakeValidationError(
                f"Too many documents: {len(documents)} > {self.MAX_DOCUMENTS}.",
                field="documents",
            )
        for i, doc in enumerate(documents):
            if not doc.filename.strip():
                raise IntakeValidationError(
                    f"Document at index {i} has an empty filename.",
                    field=f"documents[{i}].filename",
                )

    def _validate_jurisdiction(self, jurisdiction: Optional[str]) -> None:
        if jurisdiction is not None and len(jurisdiction) > 256:
            raise IntakeValidationError(
                "jurisdiction field exceeds 256 characters.",
                field="jurisdiction",
            )
