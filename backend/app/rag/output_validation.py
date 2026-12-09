"""Mechanical RAG output checks; none of these estimates prove factual truth."""
from __future__ import annotations

import json
import re
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from app.rag.service import extract_citation_ids, normalize_citation_id


class StructuredAnswer(BaseModel):
    model_config = ConfigDict(extra="forbid")
    status: Literal["answered", "insufficient_evidence", "needs_clarification", "out_of_domain"]
    answer: str = Field(max_length=12000)
    citations: list[str] = Field(default_factory=list, max_length=20)
    evidence_limitations: list[str] = Field(default_factory=list, max_length=20)
    uncertainty: str | None = Field(default=None, max_length=2000)
    abstention_reason: str | None = Field(default=None, max_length=2000)


def parse_structured_answer(text: str, allowed_ids: set[str]) -> tuple[StructuredAnswer, dict]:
    raw = text.strip()
    if raw.startswith("```"):
        raw = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw, flags=re.I)
    try:
        parsed = StructuredAnswer.model_validate(json.loads(raw))
    except (json.JSONDecodeError, ValidationError, TypeError) as exc:
        raise ValueError("Provider returned invalid structured answer output.") from exc
    allowed = {normalize_citation_id(value) for value in allowed_ids}
    normalized = [normalize_citation_id(value) for value in parsed.citations]
    valid = [value for value in normalized if value in allowed]
    invalid = [value for value in normalized if value not in allowed]
    raw_ids = list(parsed.citations)
    parsed.citations = valid
    return parsed, {"ids": raw_ids, "normalized_ids": normalized, "valid_ids": valid, "invalid_ids": invalid}


_STOP = {"a", "an", "and", "are", "as", "at", "be", "been", "being", "by", "can", "could", "did", "do", "does", "for", "from", "has", "have", "in", "into", "is", "it", "its", "may", "might", "of", "on", "or", "should", "that", "the", "their", "there", "these", "this", "to", "was", "were", "what", "when", "where", "which", "while", "who", "will", "with", "would"}


def _terms(text: str) -> set[str]:
    return {term for term in re.findall(r"[\wμλαβγδ]+", text.casefold(), flags=re.UNICODE) if len(term) > 1 and term not in _STOP}


def assess_claim_citations(answer: str, sources: list[dict]) -> dict:
    """Map candidate factual sentences to evidence IDs and flag review needs.

    Lexical overlap and an ID match are navigation signals only. The function
    intentionally never returns a factual-support PASS.
    """
    source_map = {normalize_citation_id(row.get("chunk_id", "")): row for row in sources if row.get("chunk_id")}
    source_ids = set(source_map)
    raw_sentences = [part.strip(" \t-*•") for part in re.split(r"(?<=[.!?])\s+|\n+", answer) if part.strip()]
    # A common citation style places [chunk-id] after the sentence punctuation.
    # Keep citation-only fragments attached to the factual sentence before them.
    sentences = []
    for part in raw_sentences:
        if sentences and len(_terms(part)) < 3 and extract_citation_ids(part):
            sentences[-1] = f"{sentences[-1]} {part}"
        else:
            sentences.append(part)
    claims = []
    for sentence in sentences:
        sentence = re.sub(r"^#{1,6}\s*|^\d+[.)]\s*", "", sentence).strip()
        terms = _terms(sentence)
        if len(terms) < 3:
            continue
        cited_ids = [normalize_citation_id(value) for value in extract_citation_ids(sentence)]
        cited_ids = list(dict.fromkeys(cited_ids))
        valid_ids = [value for value in cited_ids if value in source_ids]
        invalid_ids = [value for value in cited_ids if value not in source_ids]
        overlaps = []
        for chunk_id in valid_ids:
            evidence_terms = _terms(source_map[chunk_id].get("chunk_text", ""))
            overlaps.append({"chunk_id": chunk_id, "token_overlap_ratio": round(len(terms & evidence_terms) / max(1, len(terms)), 4), "source_url": source_map[chunk_id].get("source_url")})
        status = "unverified_citation" if invalid_ids else "citation_reference_matches_source_review_required" if valid_ids else "candidate_claim_missing_citation_review_required"
        claims.append({"text": sentence, "citation_ids": cited_ids, "valid_citation_ids": valid_ids, "invalid_citation_ids": invalid_ids, "evidence_overlap": overlaps, "automated_status": status, "factual_support_verified": False})
    return {"method": "citation-reference and lexical-overlap screening; not a factuality verifier", "claims": claims, "candidate_claims": len(claims), "claims_missing_valid_citation": sum(not row["valid_citation_ids"] for row in claims), "claims_with_unverified_ids": sum(bool(row["invalid_citation_ids"]) for row in claims), "human_review_required": bool(claims)}
