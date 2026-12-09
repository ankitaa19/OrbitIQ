#!/usr/bin/env python3
"""Validate v2 pair provenance, negatives, source splits, and held-out isolation."""
import hashlib,json,sys
from collections import defaultdict
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT));sys.path.insert(0,str(ROOT/'backend'))
from app.services.knowledge import load_chunks
from scripts.prepare_phase8_training_data import near_duplicate
DATA=ROOT/'backend/data';TRAIN=DATA/'training/phase8-v2';EVAL=DATA/'evaluation/phase8-independent-v1'
def validate():
 m=json.loads((TRAIN/'training_manifest.json').read_text());e=json.loads((EVAL/'evaluation_manifest.json').read_text());raw=(TRAIN/'training_candidates.jsonl').read_bytes()
 if hashlib.sha256(raw).hexdigest()!=m['candidate_jsonl_sha256']:raise ValueError('Training candidate checksum mismatch.')
 rows=[json.loads(x) for x in raw.decode().splitlines() if x.strip()]
 if len(rows)!=m['candidate_count'] or len({r['record_id'] for r in rows})!=len(rows):raise ValueError('Training pair count/IDs do not match manifest.')
 chunks={r['chunk_id']:r for r in load_chunks(DATA)};reserved=set(e['source_documents_excluded_from_training']);source_splits=defaultdict(set)
 for row in rows:
  required=('record_id','query','domain','positive_document_id','positive_chunk_id','positive_passage','positive_source_url','negative_candidates','split','source_group','provenance','training_eligible')
  if any(key not in row for key in required):raise ValueError(f"Missing field in {row.get('record_id')}.")
  if row['training_eligible'] or row['source_group'] in reserved:raise ValueError(f"Unreviewed or held-out row marked train eligible: {row['record_id']}.")
  positive=chunks.get(row['positive_chunk_id'])
  if not positive or positive['document_id']!=row['positive_document_id'] or positive['source_url']!=row['positive_source_url'] or positive['chunk_text']!=row['positive_passage']:raise ValueError(f"Positive passage provenance mismatch: {row['record_id']}.")
  if len(row['negative_candidates'])!=2:raise ValueError(f"Expected 2 review-pending hard-negative candidates: {row['record_id']}.")
  for neg in row['negative_candidates']:
   chunk=chunks.get(neg['chunk_id'])
   if not chunk or chunk['document_id']==row['positive_document_id'] or chunk['chunk_text']!=neg['passage'] or chunk['source_url']!=neg['source_url']:raise ValueError(f"Negative passage provenance mismatch: {row['record_id']}.")
  source_splits[row['source_group']].add(row['split'])
 if any(len(x)>1 for x in source_splits.values()):raise ValueError('Source documents cross train/validation splits.')
 for i,row in enumerate(rows):
  for other in rows[i+1:]:
   if row['split']!=other['split'] and row['domain']==other['domain'] and near_duplicate(row['query'],other['query']):raise ValueError(f"Near-duplicate train/validation queries: {row['record_id']} / {other['record_id']}.")
 eval_rows=[json.loads(x) for x in (EVAL/'evaluation_candidates.jsonl').read_text().splitlines() if x.strip()]
 train_q=[r['query'] for r in rows]
 for row in eval_rows:
  if row['source_document_ids'] and not set(row['source_document_ids']).isdisjoint(source_splits):raise ValueError(f"Held-out source overlaps supervised data: {row['record_id']}.")
  if any(near_duplicate(row['question'],q) for q in train_q):raise ValueError(f"Held-out query leaks into training data: {row['record_id']}.")
 historical_test=[]
 for filename in ('phase5_test_queries.json',):
  artifact=json.loads((DATA/'evaluation'/filename).read_text())
  historical_test.extend((filename,row.get('query_id'),row['question']) for row in artifact['queries'])
 v1_path=DATA/'training/phase8/training_candidates.jsonl'
 if v1_path.exists():
  historical_test.extend(('phase8-v1-test',row.get('pair_id'),row['query']) for row in (json.loads(line) for line in v1_path.read_text().splitlines() if line.strip()) if row.get('split')=='test')
 for filename,record_id,question in historical_test:
  if any(near_duplicate(question,q) for q in train_q):raise ValueError(f"Historical held-out query leaks into v2 training data: {filename}:{record_id}.")
 return {'status':'structurally_valid_all_human_review_pending','candidate_count':len(rows),'rows_by_split':m['rows_by_split'],'domain_counts':m['domain_counts'],'source_document_count':len(source_splits),'heldout_source_document_count':len(reserved),'hard_negative_candidates':m['hard_negative_candidates'],'excluded_record_count':m['excluded_record_count'],'historical_heldout_queries_checked':len(historical_test),'candidate_sha256':m['candidate_jsonl_sha256'],'human_verified':False,'training_gate_passed':False}
if __name__=='__main__':print(json.dumps(validate(),indent=2,ensure_ascii=False))
