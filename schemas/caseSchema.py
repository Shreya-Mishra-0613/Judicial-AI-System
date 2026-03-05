from pydantic import BaseModel
from typing import List, Optional


class Element(BaseModel):
    value: Optional[str]
    confidence: float


class ExtractedElements(BaseModel):
    act: Element
    intent: Element
    causation: Element


class CaseObject(BaseModel):
    case_id: str
    raw_text: str
    statute_section: Optional[str]
    accused: Optional[str]
    victim: Optional[str]

    extracted_elements: ExtractedElements

    evidence: List[str]
    evidence_count: int

    timeline_description: Optional[str]
    timeline_score: float