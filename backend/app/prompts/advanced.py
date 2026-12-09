"""Source-backed few-shot examples that avoid held-out benchmark near matches."""
from __future__ import annotations

import json
import re
from difflib import SequenceMatcher
from functools import lru_cache
from pathlib import Path


_STOP = {"a", "an", "and", "are", "as", "at", "be", "by", "does", "for", "from", "how", "in", "is", "it", "of", "on", "or", "the", "to", "what", "when", "where", "which", "why", "with"}


def _tokens(text: str) -> set[str]:
    return {token for token in re.findall(r"[a-z0-9]+", text.casefold()) if len(token) > 1 and token not in _STOP}


def _too_similar(left: str, right: str) -> bool:
    if SequenceMatcher(None, left.casefold(), right.casefold()).ratio() >= 0.78:
        return True
    a, b = _tokens(left), _tokens(right)
    return bool(a and b and len(a & b) / len(a | b) >= 0.62)


@lru_cache(maxsize=4)
def _seed_examples(data_dir: str) -> tuple[dict, ...]:
    root = Path(data_dir)
    faqs = json.loads((root / "faqs" / "faqs.json").read_text(encoding="utf-8"))
    from app.services.knowledge import load_chunks
    by_document: dict[str, list[dict]] = {}
    for chunk in load_chunks(root):
        if chunk.get("source_approved") is not True:
            by_document.setdefault(chunk["document_id"], []).append(chunk)
    heldout = []
    evaluation = root / "evaluation"
    for split_name in ("validation", "test"):
        path = evaluation / f"phase5_{split_name}_queries.json"
        if path.exists():
            payload = json.loads(path.read_text(encoding="utf-8"))
            heldout.extend(row["question"] for row in payload.get("queries", []))
    examples = []
    for faq in faqs:
        if not isinstance(faq.get("question"), str) or not isinstance(faq.get("answer"), str):
            continue
        if any(_too_similar(faq["question"], question) for question in heldout):
            continue
        candidates = by_document.get(faq.get("source_id"), [])
        if not candidates:
            continue
        answer_terms = _tokens(faq["question"] + " " + faq["answer"])
        chunk = max(candidates, key=lambda row: len(answer_terms & _tokens(row.get("chunk_text", ""))))
        passage_terms = _tokens(chunk.get("chunk_text", ""))
        overlap = len(answer_terms & passage_terms) / max(1, len(answer_terms))
        if overlap < 0.20:
            continue
        examples.append({"question": faq["question"], "answer": faq["answer"], "chunk_id": chunk["chunk_id"], "source_url": chunk["source_url"], "overlap": round(overlap, 4)})
        if len(examples) == 8:
            break
    return tuple(examples)


def render_few_shot_examples(question: str, data_dir: Path, maximum: int = 2) -> tuple[str, list[dict]]:
    chosen = [example for example in _seed_examples(str(data_dir)) if not _too_similar(question, example["question"])][:maximum]
    rendered = "\n\n".join(
        f"Question: {example['question']}\nEvidence source: [{example['chunk_id']}] {example['source_url']}\nAnswer: {example['answer']} [{example['chunk_id']}]"
        for example in chosen
    )
    if not rendered:
        rendered = "No sufficiently distinct reviewed seed example is available. Follow the instructions without examples."
    metadata = [{key: value for key, value in example.items() if key != "answer"} for example in chosen]
    return rendered, metadata
