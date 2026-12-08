import numpy as np
from app.retrieval.engine import RetrievalEngine

class TinyModel:
    def encode(self, texts, **kwargs):
        return np.array([[1,0] if "orbit" in t.lower() else [0,1] for t in texts],dtype=np.float32)

def samples():
    return [
        {"chunk_id":"a","chunk_text":"orbit gravity","title":"Orbit","category":"Orbital","publisher":"NASA","source_url":"https://nasa.gov/a"},
        {"chunk_id":"b","chunk_text":"galaxy stars","title":"Stars","category":"Astronomy","publisher":"NASA","source_url":"https://nasa.gov/b"},
    ]

def test_index_build_persist_reload_and_search(tmp_path):
    first=RetrievalEngine(samples(),"test-model",tmp_path,model=TinyModel())
    assert first.index.ntotal==2
    assert (tmp_path/"chunks.faiss").exists() and (tmp_path/"chunks.metadata.json").exists()
    result=first.search("orbit question",1,"dense")["dense"]["results"][0]
    assert result["chunk_id"]=="a" and result["score"]>0.99 and result["source_url"]
    second=RetrievalEngine(samples(),"test-model",tmp_path,model=TinyModel())
    assert second.index.ntotal==2
    assert second.chunks[0]['source_url']=='https://nasa.gov/a'
    assert second.search("galaxy question",1,"dense")["dense"]["results"][0]["chunk_id"]=="b"

def test_corrupt_index_rebuilds(tmp_path):
    engine=RetrievalEngine(samples(),"test-model",tmp_path,model=TinyModel())
    (tmp_path/"chunks.faiss").write_bytes(b"broken")
    recovered=RetrievalEngine(samples(),"test-model",tmp_path,model=TinyModel())
    assert recovered.index.ntotal==2

def test_changed_dataset_rebuilds(tmp_path):
    RetrievalEngine(samples(),"test-model",tmp_path,model=TinyModel())
    expanded=samples()+[{"chunk_id":"c","chunk_text":"orbit","title":"Orbit 2","category":"Orbital","publisher":"NASA","source_url":"https://nasa.gov/c"}]
    rebuilt=RetrievalEngine(expanded,"test-model",tmp_path,model=TinyModel())
    assert rebuilt.index.ntotal==3

def test_model_revision_mismatch_rebuilds(tmp_path):
    class CountingModel(TinyModel):
        def __init__(self): self.calls=0
        def encode(self,texts,**kwargs): self.calls+=1;return super().encode(texts,**kwargs)
    first_model=CountingModel()
    first=RetrievalEngine(samples(),"test-model",tmp_path,model=first_model,model_revision="revision-one")
    initial=first._fingerprint()
    second_model=CountingModel()
    rebuilt=RetrievalEngine(samples(),"test-model",tmp_path,model=second_model,model_revision="revision-two")
    metadata=__import__('json').loads((tmp_path/"chunks.metadata.json").read_text())
    assert rebuilt._fingerprint()!=initial
    assert metadata['model_revision']=='revision-two'
    assert rebuilt.index.ntotal==2
    assert second_model.calls==1

def test_hybrid_search_runs_reciprocal_rank_fusion_with_metadata():
    engine=RetrievalEngine(samples(),"test-model",model=TinyModel())
    result=engine.search("orbit question",2,"hybrid")["hybrid"]
    assert result["fusion"]=="reciprocal_rank_fusion"
    assert result["results"][0]["chunk_id"]=="a"
    assert result["results"][0]["source_url"]=="https://nasa.gov/a"
    assert result["results"][0]["score"]>0
