"""Reproducibly write generated chunks and the explicit source approval registry."""
import json,sys
from datetime import date
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'backend'))
from app.ingestion.pipeline import ingest

def _atomic_json(path: Path,payload) -> None:
    temp=path.with_suffix(path.suffix+'.tmp')
    temp.write_text(json.dumps(payload,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
    temp.replace(path)

def run(data_root: Path=ROOT/'backend/data') -> int:
    manifest_file=data_root/'documents/source_manifest.json'
    manifest=json.loads(manifest_file.read_text(encoding='utf-8'))
    approved=[source for source in manifest if source.get('allow_ingest') is True]
    out=data_root/'processed';out.mkdir(parents=True,exist_ok=True)
    rows=ingest(approved,out)
    registry={'sources':[{'document_id':s['document_id'],'source_url':s['source_url'],'title':s['title'],'publisher':s['publisher'],'category':s['category'],'subject_domain':s.get('subject_domain',s['category']),'coverage_domain':s.get('coverage_domain',s['category']),'license':s['license'],'publication_date':s.get('publication_date'),'access_checked_on':s.get('access_checked_on'),'rights_review':s.get('rights_review'),'retrieval_date':date.today().isoformat(),'approved':True} for s in approved]}
    # A loader rejects any transient source/chunk mismatch rather than serving unapproved content.
    _atomic_json(out/'approved_sources.json',registry)
    chunk_file=out/'generated_chunks.jsonl';temp=chunk_file.with_suffix('.jsonl.tmp')
    temp.write_text(''.join(json.dumps(row,ensure_ascii=False)+'\n' for row in rows),encoding='utf-8');temp.replace(chunk_file)
    return len(rows)

if __name__=='__main__': print(f'Wrote {run()} chunks from explicitly approved manifest sources.')
