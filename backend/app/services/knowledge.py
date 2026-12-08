import json
import unicodedata
from datetime import date
from pathlib import Path

def load_chunks(path: Path) -> list[dict]:
    seed_file=path/"documents"/"chunks.jsonl"
    generated_file=path/"processed"/"generated_chunks.jsonl"
    approvals_file=path/"processed"/"approved_sources.json"
    seed=_read_jsonl(seed_file)
    generated=_read_jsonl(generated_file)
    approved={}
    if approvals_file.exists():
        payload=json.loads(approvals_file.read_text(encoding="utf-8"))
        source_rows=payload.get("sources",[])
        if not isinstance(source_rows,list): raise ValueError("Approval registry sources must be a list")
        for source in source_rows:
            required=("document_id","source_url","title","publisher","approved")
            if any(key not in source for key in required): raise ValueError("Approval registry entry is missing required metadata")
            if source["document_id"] in approved: raise ValueError(f"Duplicate source approval for {source['document_id']}")
            if not isinstance(source["approved"],bool): raise ValueError("Approval registry approved flag must be boolean")
            if source["approved"] is True:
                for key in ("document_id","source_url","title","publisher","category","license"):
                    if not isinstance(source.get(key),str) or not source[key].strip():
                        raise ValueError(f"Approved source registry has invalid {key}")
                if not source["source_url"].startswith("https://"): raise ValueError("Approved source registry requires HTTPS URLs")
                for key in ("subject_domain","coverage_domain"):
                    if key in source and (not isinstance(source[key],str) or not source[key].strip()):
                        raise ValueError(f"Approved source registry has invalid {key}")
                for key in ("retrieval_date","publication_date"):
                    value=source.get(key)
                    if value is not None:
                        try: date.fromisoformat(value)
                        except (TypeError,ValueError) as exc: raise ValueError(f"Approved source registry has invalid {key}") from exc
                approved[source["document_id"]]=source
    if generated and not approvals_file.exists():
        raise ValueError("Generated chunks exist without an approval registry")

    rows=[]; ids={}; content_keys=set()
    for row in seed:
        _validate_chunk(row)
        _append_deduplicated(row,rows,ids,content_keys,kind="reviewed seed")
    for row in generated:
        _validate_chunk(row)
        source=approved.get(row["document_id"])
        if (source is None or row.get("source_approved") is not True
                or source.get("source_url") != row["source_url"]
                or source.get("title") != row["title"]
                or source.get("publisher") != row["publisher"]
                or source.get("category") != row["category"]
                or source.get("license") != row["license"]
                or source.get("subject_domain",row["category"]) != row.get("subject_domain",row["category"])
                or source.get("coverage_domain",row["category"]) != row.get("coverage_domain",row["category"])
                or source.get("publication_date") != row.get("publication_date")
                or source.get("retrieval_date") != row["retrieval_date"]):
            raise ValueError(f"Generated chunk {row['chunk_id']} is not from an explicitly approved source")
        _append_deduplicated(row,rows,ids,content_keys,kind="generated")
    return rows

def _read_jsonl(file: Path) -> list[dict]:
    if not file.exists(): return []
    with file.open(encoding="utf-8") as handle:
        return [json.loads(line) for line in handle if line.strip()]

def _validate_chunk(row: dict) -> None:
    required=("chunk_id","document_id","chunk_text","title","category","publisher","source_url","retrieval_date","page_number","license")
    missing=[key for key in required if key not in row or row[key] is None and key != "page_number"]
    if missing: raise ValueError(f"Chunk {row.get('chunk_id','?')} missing metadata: {', '.join(missing)}")
    for key in required:
        if key != "page_number" and (not isinstance(row[key],str) or not row[key].strip()):
            raise ValueError(f"Chunk {row['chunk_id']} has empty {key}")
    if not row["source_url"].startswith("https://"):
        raise ValueError(f"Chunk {row['chunk_id']} has a non-HTTPS source URL")
    try: date.fromisoformat(row["retrieval_date"])
    except (TypeError,ValueError) as exc: raise ValueError(f"Chunk {row['chunk_id']} has invalid retrieval_date") from exc
    if row["page_number"] is not None and (not isinstance(row["page_number"],int) or row["page_number"] < 1):
        raise ValueError(f"Chunk {row['chunk_id']} has invalid page_number")
    publication_date=row.get("publication_date")
    if publication_date is not None:
        try: date.fromisoformat(publication_date)
        except (TypeError,ValueError) as exc: raise ValueError(f"Chunk {row['chunk_id']} has invalid publication_date") from exc
    for key in ("subject_domain","coverage_domain"):
        if key in row and (not isinstance(row[key],str) or not row[key].strip()):
            raise ValueError(f"Chunk {row['chunk_id']} has invalid {key}")

def _content_key(row: dict) -> tuple[str,str]:
    text=" ".join(unicodedata.normalize("NFKC",row["chunk_text"]).casefold().split())
    return row["source_url"],text

def _append_deduplicated(row: dict,rows: list[dict],ids: dict,content_keys: set,kind: str) -> None:
    chunk_id=row["chunk_id"]
    if chunk_id in ids:
        raise ValueError(f"Duplicate chunk_id {chunk_id!r} in {kind} data and {ids[chunk_id]}")
    ids[chunk_id]=kind
    if not row["chunk_text"].strip(): raise ValueError(f"Chunk {chunk_id} has empty text")
    key=_content_key(row)
    # Prefer the reviewed seed entry if same-source content was already curated.
    if key in content_keys: return
    content_keys.add(key); rows.append(row)

def load_faqs(path: Path) -> list[dict]:
    seed_file = path / "faqs" / "faqs.json"
    generated_file = path / "faqs" / "generated_faqs.json"
    seed = json.loads(seed_file.read_text(encoding="utf-8")) if seed_file.exists() else []
    generated = json.loads(generated_file.read_text(encoding="utf-8")) if generated_file.exists() else []
    chunks = load_chunks(path)
    documents = {row["document_id"]: row["source_url"] for row in chunks}
    internal_documents = {"orbitiq-live-tracking-limitation": "docs/responsible-ai.md#live-satellite-tracking"}
    ids = set()
    questions = set()
    rows = []
    for faq in [*seed, *generated]:
        for key in ("faq_id", "question", "answer", "category", "source_id", "source_url"):
            if not isinstance(faq.get(key), str) or not faq[key].strip():
                raise ValueError(f"FAQ is missing valid {key}")
        if faq["faq_id"] in ids:
            raise ValueError(f"Duplicate FAQ ID: {faq['faq_id']}")
        ids.add(faq["faq_id"])
        normalized_question = " ".join(faq["question"].casefold().split())
        if normalized_question in questions:
            raise ValueError(f"Duplicate FAQ question: {faq['question']}")
        questions.add(normalized_question)
        if faq["source_id"] not in documents and faq["source_id"] not in internal_documents:
            raise ValueError(f"FAQ {faq['faq_id']} references an unknown source document")
        if faq["source_id"] in internal_documents and faq["source_url"] != internal_documents[faq["source_id"]]:
            raise ValueError(f"FAQ {faq['faq_id']} internal reference does not match its source ID")
        if faq["source_id"] in documents and faq["source_url"] != documents[faq["source_id"]]:
            raise ValueError(f"FAQ {faq['faq_id']} source URL does not match its document")
        rows.append(faq)
    return rows
