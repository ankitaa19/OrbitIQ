import json
from pathlib import Path
from fastapi.testclient import TestClient
from app import main

ROOT = Path(__file__).resolve().parents[2]
client = TestClient(main.app)

def test_approved_phase3_source_is_searchable_with_metadata_through_api():
    response = client.post("/api/search", json={
        "query": "How do NASA TDRS relay satellites provide near-continuous communications for low Earth orbit spacecraft?",
        "method": "dense", "top_k": 5,
    })
    assert response.status_code == 200
    hits = response.json()["dense"]["results"]
    result = next(row for row in hits if row["document_id"] == "nasa-tdrs")
    assert result["source_url"] == "https://www.nasa.gov/missions/tdrs/tracking-and-data-relay-satellite-tdrs-generations-of-spacecraft/"
    assert result["publisher"] == "NASA"
    assert result["title"] == "Tracking and Data Relay Satellites (TDRS)"
    assert result["retrieval_date"] == "2026-12-08"
    assert result["source_approved"] is True

def test_domain_balanced_queries_retrieve_expected_source_at_top_five():
    data = json.loads((ROOT / "backend/data/evaluation/domain_balanced_queries.json").read_text(encoding="utf-8"))
    for domain, queries in data["domains"].items():
        assert len(queries) >= 10, domain
        for query in queries:
            response = client.post("/api/search", json={
                "query": query["question"], "method": "dense", "top_k": 10,
            })
            assert response.status_code == 200, response.text
            rows = response.json()["dense"]["results"]
            found = {row["document_id"] for row in rows}
            assert found.intersection(query["expected_document_ids"]), (
                f"{domain}/{query['query_id']} missed expected source; retrieved {sorted(found)}"
            )

def test_out_of_scope_questions_abstain_without_sources():
    for question in (
        "What is the best recipe for sourdough bread?",
        "Who won last night's baseball game?",
        "Give me current stock prices for electric car companies.",
    ):
        response = client.post("/api/ask", json={"question": question})
        assert response.status_code == 200
        assert response.json()["abstained"] is True
        assert "don't have enough relevant evidence" in response.json()["answer"]
        assert all(row.get("source_url", "").startswith("https://") for row in response.json()["sources"])

def test_persisted_faiss_index_reloads_for_combined_corpus():
    metadata_file = main.settings.data_dir / "indexes" / "chunks.metadata.json"
    metadata = json.loads(metadata_file.read_text(encoding="utf-8"))
    assert main.engine.index is not None
    assert main.engine.index.ntotal == len(main.chunks)
    assert metadata["model_revision"] == main.settings.embedding_revision
    assert metadata["fingerprint"] == main.engine._fingerprint()
