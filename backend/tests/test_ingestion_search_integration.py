import json
import sys
from datetime import date
from pathlib import Path
from sklearn.feature_extraction.text import HashingVectorizer
from fastapi.testclient import TestClient
from app.core.config import get_settings
from app.services import knowledge
from app.ingestion import pipeline
from app.retrieval.engine import RetrievalEngine
from app.main import app

ROOT=Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path: sys.path.insert(0,str(ROOT))
from scripts.ingest_sources import run as ingest_sources

class HashEmbedding:
    def __init__(self): self.encoder=HashingVectorizer(n_features=256,alternate_sign=False,norm='l2')
    def encode(self,texts,**kwargs): return self.encoder.transform(texts).toarray().astype('float32')

def test_approved_ingestion_rebuilds_faiss_and_is_searchable_through_api(tmp_path,monkeypatch):
    source_root=get_settings().data_dir
    root=tmp_path/'data'
    (root/'documents').mkdir(parents=True)
    (root/'processed').mkdir(parents=True)
    seed=(root/'documents/chunks.jsonl')
    seed.write_text((source_root/'documents/chunks.jsonl').read_text(encoding='utf-8'),encoding='utf-8')
    seed_chunks=knowledge.load_chunks(root)

    model=HashEmbedding();index_dir=root/'indexes'
    seed_engine=RetrievalEngine(seed_chunks,'test/hash-embedding',index_dir,model=model,model_revision='fixed-test-revision')
    seed_fingerprint=json.loads((index_dir/'chunks.metadata.json').read_text())['fingerprint']

    approved_source={
        'document_id':'approved-triton-beacon','title':'Triton Beacon Engineering Note',
        'category':'Scientific instruments','publisher':'OrbitIQ approved test source',
        'source_url':'https://example.org/triton-beacon','license':'Approved synthetic test fixture',
        'retrieval_date':'2026-12-08','allow_ingest':True,
    }
    (root/'documents/source_manifest.json').write_text(json.dumps([approved_source]),encoding='utf-8')
    generated_text='The fictional Triton experimental beacon transmits at 432 megahertz using a narrowband pulse sequence.'
    retrieval_date=date.today().isoformat()
    monkeypatch.setattr(pipeline,'extract_pages',lambda source:[(2,generated_text)])

    assert ingest_sources(root)==1
    # Rerunning overwrites deterministically instead of appending duplicate chunks.
    assert ingest_sources(root)==1
    combined=knowledge.load_chunks(root)
    assert len(combined)==len(seed_chunks)+1
    generated=combined[-1]
    assert generated['source_approved'] is True
    assert generated['source_url']==approved_source['source_url']
    assert generated['document_id']==approved_source['document_id']
    assert generated['publisher']==approved_source['publisher']
    assert generated['page_number']==2 and generated['retrieval_date']==retrieval_date

    rebuilt=RetrievalEngine(combined,'test/hash-embedding',index_dir,model=model,model_revision='fixed-test-revision')
    metadata=json.loads((index_dir/'chunks.metadata.json').read_text())
    assert metadata['fingerprint']!=seed_fingerprint
    assert rebuilt.index.ntotal==len(combined)

    # Exercise the application's real /api/search handler with the rebuilt FAISS engine.
    monkeypatch.setattr('app.main.engine',rebuilt)
    response=TestClient(app).post('/api/search',json={
        'query':'What frequency does the Triton experimental beacon transmit?',
        'method':'dense','top_k':1,
    })
    assert response.status_code==200,response.text
    result=response.json()['dense']['results'][0]
    assert result['chunk_id']==generated['chunk_id']
    assert result['source_url']==approved_source['source_url']
    assert result['document_id']==approved_source['document_id']
    assert result['publisher']==approved_source['publisher']
    assert result['page_number']==2 and result['retrieval_date']==retrieval_date

def test_generated_chunks_without_approval_are_rejected(tmp_path):
    processed=tmp_path/'processed';processed.mkdir()
    row={'chunk_id':'not-approved-001','document_id':'not-approved','chunk_text':'This is generated and must never enter search without approval.','title':'Unapproved','category':'Test','publisher':'Test','source_url':'https://example.org/unapproved','retrieval_date':date.today().isoformat(),'page_number':None,'license':'Test','source_approved':True}
    (processed/'generated_chunks.jsonl').write_text(json.dumps(row)+'\n')
    try: knowledge.load_chunks(tmp_path)
    except ValueError as exc: assert 'approval registry' in str(exc)
    else: assert False,'generated records without registry must be rejected'
