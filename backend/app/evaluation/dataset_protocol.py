"""Validate the full passage set consumed by the supervised training loss."""
from __future__ import annotations
import hashlib,json
from pathlib import Path

def _rows(path:Path):return [json.loads(line) for line in path.read_text(encoding='utf-8').splitlines() if line.strip()]

def validate_training_dataset(data_dir:Path, training_version='phase8-v3', evaluation_version='phase8-independent-v2') -> list[str]:
    root=data_dir/'training'/training_version; evalroot=data_dir/'evaluation'/evaluation_version; errors=[]
    try:
        manifest=json.loads((root/'training_manifest.json').read_text()); er=json.loads((evalroot/'evaluation_manifest.json').read_text()); rows=_rows(root/'training_candidates.jsonl')
    except (OSError,ValueError,KeyError) as exc:return [f'Unable to load protocol artifacts: {exc}']
    raw=''.join(json.dumps(r,sort_keys=True,ensure_ascii=False)+'\n' for r in sorted(rows,key=lambda x:x['record_id'])).encode();digest=hashlib.sha256(raw).hexdigest()
    if digest!=manifest.get('candidate_jsonl_sha256'):errors.append('training candidate checksum mismatch')
    reserved=set(er.get('source_documents_excluded_from_training',[])); assignments={}; ids=set()
    from app.services.knowledge import load_chunks
    try: corpus={c['chunk_id']:c for c in load_chunks(data_dir)}
    except Exception as exc:return [f'Unable to validate against corpus metadata: {exc}']
    for row in rows:
        rid=row.get('record_id')
        if rid in ids:errors.append(f'duplicate record ID: {rid}')
        ids.add(rid);split=row.get('split');positive_doc=row.get('positive_document_id')
        passages=[]
        positive_ids=row.get('positive_source_chunk_ids') or [row.get('positive_chunk_id')]
        for cid in positive_ids:
            chunk=corpus.get(cid)
            passages.append(('positive',positive_doc,row.get('positive_passage'),cid,chunk))
        passages.extend(('negative',n.get('document_id'),n.get('passage'),n.get('chunk_id'),corpus.get(n.get('chunk_id'))) for n in row.get('negative_candidates',[]))
        for kind,doc,text,cid,chunk in passages:
            if not doc or not text or not cid:errors.append(f'{rid}: incomplete {kind} passage metadata');continue
            if doc in reserved:errors.append(f'{rid}: reserved held-out source in {kind} passage: {doc}')
            if kind=='negative' and doc==positive_doc:errors.append(f'{rid}: negative passage shares the positive document')
            if not chunk or chunk.get('document_id')!=doc or (chunk.get('chunk_text')!=text and kind=='negative'):errors.append(f'{rid}: {kind} chunk does not match corpus document/text: {cid}')
            if doc in assignments and assignments[doc]!=split:errors.append(f'{rid}: source group {doc} crosses train/validation via {kind} passage')
            assignments[doc]=split
        for cid in positive_ids:
            chunk=corpus.get(cid)
            if chunk and chunk.get('document_id')!=positive_doc:errors.append(f'{rid}: positive source chunk disagrees with declared source document: {cid}')
        negatives=row.get('negative_candidates',[])
        if len({n.get('chunk_id') for n in negatives})!=len(negatives):errors.append(f'{rid}: duplicate negative chunk IDs')
    expected=manifest.get('source_group_assignments',{})
    if expected!=dict(sorted(assignments.items())):errors.append('manifest source-group assignments do not match positive and negative passages')
    if set(assignments)&reserved:errors.append('reserved source appears in the supervised source assignment map')
    return sorted(set(errors))
