"""
app/utils/text_processing.py
─────────────────────────────
NLP / text preprocessing utilities shared by multiple agents.
Uses only the Python standard library and regex — no spaCy dependency.
"""

from __future__ import annotations

import re
import unicodedata

from app.utils.logger import get_logger

logger = get_logger(__name__)

# ── Regex patterns ────────────────────────────────────────────────────────────
_WHITESPACE_RE = re.compile(r"\s+")
_CITATION_RE = re.compile(
    r"\b\d+\s+[A-Z][a-z]+\.?\s+\d+\b"  # e.g. "42 U.S.C. 1983" simplified
)
_DATE_RE = re.compile(
    r"\b(?:\d{1,2}[/\-]\d{1,2}[/\-]\d{2,4}|\w+ \d{1,2},?\s+\d{4})\b"
)
_SECTION_RE = re.compile(r"\bsection\s+\d+(?:\.\d+)*\b", re.IGNORECASE)
_SENTENCE_BOUNDARY_RE = re.compile(r"(?<=[.!?])\s+")


def normalize_whitespace(text: str) -> str:
    """Collapse all whitespace runs to single spaces and strip edges."""
    return _WHITESPACE_RE.sub(" ", text).strip()


def normalize_unicode(text: str) -> str:
    """Convert to NFC form and drop control characters."""
    normalized = unicodedata.normalize("NFC", text)
    return "".join(ch for ch in normalized if not unicodedata.category(ch).startswith("C"))


def clean_text(text: str) -> str:
    """Full pre-processing pipeline: unicode → whitespace → strip."""
    text = normalize_unicode(text)
    text = normalize_whitespace(text)
    return text


def extract_citations(text: str) -> list[str]:
    """Return list of legal citation strings found in *text*."""
    return _CITATION_RE.findall(text)


def extract_dates(text: str) -> list[str]:
    """Return list of date-like strings found in *text*."""
    return _DATE_RE.findall(text)


def extract_section_refs(text: str) -> list[str]:
    """Return section references (e.g. 'section 12.3') found in *text*."""
    return _SECTION_RE.findall(text)


def sentence_split(text: str) -> list[str]:
    """
    Split *text* into sentences using a regex-based boundary splitter.
    This is a lightweight replacement for spaCy sentence segmentation.
    """
    parts = _SENTENCE_BOUNDARY_RE.split(text)
    return [p.strip() for p in parts if p.strip()]


def keyword_density(text: str, keywords: list[str]) -> dict[str, float]:
    """
    Return per-keyword frequency (occurrences / total_words) in *text*.
    Case-insensitive.
    """
    words = text.lower().split()
    total = len(words) or 1
    return {kw: words.count(kw.lower()) / total for kw in keywords}


def remove_pii_placeholders(text: str) -> str:
    """
    Replace common PII patterns with placeholders.
    NOTE: This is a lightweight heuristic — not a full anonymiser.
    """
    # SSN
    text = re.sub(r"\b\d{3}-\d{2}-\d{4}\b", "[SSN]", text)
    # Phone
    text = re.sub(r"\b\d{3}[.\-\s]\d{3}[.\-\s]\d{4}\b", "[PHONE]", text)
    # Email
    text = re.sub(r"\b[\w.+-]+@[\w-]+\.[a-z]{2,}\b", "[EMAIL]", text, flags=re.IGNORECASE)
    return text
