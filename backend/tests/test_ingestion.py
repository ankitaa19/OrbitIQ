from types import SimpleNamespace
from app.ingestion import pipeline

def test_html_extraction_cleaning_and_chunking(monkeypatch):
    response=SimpleNamespace(status_code=200,headers={'content-type':'text/html'},text='<html><nav>Skip this navigation</nav><main><p>This is a sufficiently long science paragraph about spacecraft and orbital motion.</p><figure><figcaption>Copyright caption should not be ingested</figcaption></figure></main></html>',raise_for_status=lambda:None)
    monkeypatch.setattr(pipeline.requests,'get',lambda *args,**kwargs:response)
    pages=pipeline.extract_pages({'source_url':'https://example.test/page'})
    assert pages[0][0] is None and 'spacecraft and orbital motion' in pages[0][1]
    assert 'Copyright caption' not in pages[0][1]
    assert pipeline.chunk_text(pipeline.clean(pages[0][1]))

def test_chunks_respect_maximum_size_with_overlap():
    text=' '.join(f"A spacecraft measurement sentence {i} describes orbital data and mission operations." for i in range(100))
    chunks=pipeline.chunk_text(text,max_chars=450,overlap=60)
    assert len(chunks)>1
    assert all(len(chunk)<=450 for chunk in chunks)

def test_ingestion_deduplicates_and_preserves_source_metadata(monkeypatch,tmp_path):
    text='This verified page describes scientific spacecraft and the forces governing orbital motion for students.'
    monkeypatch.setattr(pipeline,'extract_pages',lambda source:[(4,text),(5,text)])
    source={'document_id':'doc','title':'Verified title','category':'Orbital mechanics','publisher':'NASA','source_url':'https://nasa.gov/source','license':'Original summary','allow_ingest':True}
    rows=pipeline.ingest([source],tmp_path)
    assert len(rows)==1 and rows[0]['page_number']==4
    assert rows[0]['publisher']=='NASA' and rows[0]['source_url']==source['source_url'] and rows[0]['retrieval_date']
