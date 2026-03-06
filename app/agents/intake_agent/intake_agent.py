"""
app/agents/intake_agent/intake_agent.py
─────────────────────────────────────────
Intake Agent — case ingestion, validation, and normalization.

Responsibilities
----------------
1. Accept raw CaseInput
2. Validate schema and content (IntakeValidator)
3. Normalize text (clean, de-PII, extract metadata)
4. Produce a CaseObject / NormalizedCase for downstream agents
"""

from __future__ import annotations

from typing import Any, Dict, List, Tuple

from app.agents.base_agent import BaseAgent
from app.agents.intake_agent.intake_schema import DocumentRecord, NormalizedCase
from app.agents.intake_agent.intake_validator import IntakeValidationError, IntakeValidator
from app.schemas.agent_response_schema import AgentRequest
from app.schemas.case_schema import CaseInput
from app.utils.helpers import generate_uuid, sha256_hex, utcnow
from app.utils.text_processing import (
    clean_text,
    extract_citations,
    extract_dates,
    extract_section_refs,
    remove_pii_placeholders,
)


class IntakeAgent(BaseAgent):
    name = "intake_agent"

    def __init__(self) -> None:
        super().__init__()
        self._validator = IntakeValidator()

    async def _execute(
        self, request: AgentRequest
    ) -> Tuple[Dict[str, Any], float, List[str]]:
        """
        Process and normalise a CaseInput.

        Returns
        -------
        (output_payload, confidence_score, warnings)
        """
        warnings: list[str] = []

        # ── Deserialise payload ───────────────────────────────────────────────
        case_input = CaseInput(**request.input_payload)

        # ── Validate ──────────────────────────────────────────────────────────
        try:
            self._validator.validate(case_input)
        except IntakeValidationError as exc:
            raise exc  # propagated to BaseAgent → failure response

        # ── Normalize primary text ────────────────────────────────────────────
        cleaned = clean_text(case_input.raw_text)
        anonymized = remove_pii_placeholders(cleaned)
        if len(anonymized) < len(cleaned) * 0.95:
            warnings.append("PII patterns detected and replaced in primary text.")

        # ── Extract structural metadata ───────────────────────────────────────
        citations = extract_citations(anonymized)
        dates = extract_dates(anonymized)
        section_refs = extract_section_refs(anonymized)

        if not citations:
            warnings.append("No legal citations detected in case text.")

        # ── Process attached documents ────────────────────────────────────────
        doc_records: list[DocumentRecord] = []
        for doc in case_input.documents:
            doc_text = clean_text(doc.content)
            doc_text = remove_pii_placeholders(doc_text)
            doc_records.append(
                DocumentRecord(
                    filename=doc.filename,
                    content=doc_text,
                    file_type=doc.file_type,
                    char_count=len(doc_text),
                    word_count=len(doc_text.split()),
                )
            )

        # ── Build normalised case ─────────────────────────────────────────────
        case_id = generate_uuid()
        intake_hash = sha256_hex(anonymized)

        normalized = NormalizedCase(
            case_id=case_id,
            title=case_input.title.strip(),
            case_number=case_input.case_number,
            jurisdiction=case_input.jurisdiction,
            case_type=case_input.case_type,
            normalized_text=anonymized,
            original_length=len(case_input.raw_text),
            normalized_length=len(anonymized),
            documents=doc_records,
            citations=citations,
            date_references=dates,
            section_refs=section_refs,
            metadata=case_input.metadata or {},
            intake_hash=intake_hash,
            created_at=utcnow(),
        )

        self.logger.info(
            "intake_complete",
            case_id=case_id,
            citations=len(citations),
            documents=len(doc_records),
            warnings=len(warnings),
        )

        confidence = 1.0 if not warnings else 0.85
        return normalized.model_dump(mode="json"), confidence, warnings
