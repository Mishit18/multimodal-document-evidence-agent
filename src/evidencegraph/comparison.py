import re
from dataclasses import dataclass

from .contracts import ContentType
from .parsing.models import ParsedUnit

_SENTENCE_BOUNDARY = re.compile(r"(?<=[.!?])\s+")
_SPACE = re.compile(r"\s+")
_RISK_TERMS = frozenset(
    {
        "adverse",
        "breach",
        "cybersecurity",
        "decline",
        "disruption",
        "failure",
        "impairment",
        "investigation",
        "litigation",
        "material weakness",
        "regulatory",
        "shortage",
        "uncertainty",
        "vulnerability",
    }
)


@dataclass(frozen=True)
class TextChange:
    section: str
    sentence: str
    evidence_id: str
    change: str


@dataclass(frozen=True)
class RiskChange:
    section: str
    sentence: str
    evidence_id: str
    change: str
    matched_terms: tuple[str, ...]


@dataclass(frozen=True)
class FilingComparison:
    added: tuple[TextChange, ...]
    removed: tuple[TextChange, ...]
    risk_changes: tuple[RiskChange, ...]


def _sentences(unit: ParsedUnit) -> list[str]:
    if unit.content_type != ContentType.TEXT:
        return []
    if "http://fasb.org/" in unit.content or unit.content.count("us-gaap:") >= 3:
        return []
    return [
        cleaned
        for part in _SENTENCE_BOUNDARY.split(unit.content)
        if (cleaned := _SPACE.sub(" ", part).strip())
    ]


def _key(section: str, sentence: str) -> tuple[str, str]:
    return section.casefold(), sentence.casefold()


def compare_filings(previous: list[ParsedUnit], current: list[ParsedUnit]) -> FilingComparison:
    previous_sentences = {
        _key(unit.section or "Unsectioned", sentence): (unit, sentence)
        for unit in previous
        for sentence in _sentences(unit)
    }
    current_sentences = {
        _key(unit.section or "Unsectioned", sentence): (unit, sentence)
        for unit in current
        for sentence in _sentences(unit)
    }

    added = tuple(
        TextChange(
            section=unit.section or "Unsectioned",
            sentence=sentence,
            evidence_id=unit.unit_id,
            change="added",
        )
        for key, (unit, sentence) in sorted(current_sentences.items())
        if key not in previous_sentences
    )
    removed = tuple(
        TextChange(
            section=unit.section or "Unsectioned",
            sentence=sentence,
            evidence_id=unit.unit_id,
            change="removed",
        )
        for key, (unit, sentence) in sorted(previous_sentences.items())
        if key not in current_sentences
    )
    risk_changes = tuple(
        RiskChange(
            section=change.section,
            sentence=change.sentence,
            evidence_id=change.evidence_id,
            change=change.change,
            matched_terms=terms,
        )
        for change in (*added, *removed)
        if (
            terms := tuple(
                sorted(term for term in _RISK_TERMS if term in change.sentence.casefold())
            )
        )
    )
    return FilingComparison(added=added, removed=removed, risk_changes=risk_changes)
