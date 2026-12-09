#!/usr/bin/env python3
"""Read-only structural and leakage checks for Phase 8 training candidates."""
import hashlib
import json
import re
import sys
from collections import defaultdict
from difflib import SequenceMatcher
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'backend'))
from app.services.knowledge import load_chunks

DATA = ROOT / 'backend/data'
OUT = DATA / 'training/phase8'


def tokens(text):
    return [word for word in re.findall(r'[a-z0-9]+', text.casefold()) if len(word) > 1]


def near_duplicate(left, right):
    if SequenceMatcher(None, left.casefold(), right.casefold()).ratio() >= .82:
        return True
    a, b = tokens(left), tokens(right)
    sa, sb = set(zip(a, a[1:], a[2:], a[3:])), set(zip(b, b[1:], b[2:], b[3:]))
    return bool(sa and sb and len(sa & sb) / len(sa | sb) >= .45)


def validate():
    candidates_path = OUT / 'training_candidates.jsonl'
    manifest = json.loads((OUT / 'training_manifest.json').read_text(encoding='utf-8'))
    raw = candidates_path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != manifest['candidate_jsonl_sha256']:
        raise ValueError('Candidate checksum does not match the frozen manifest.')
    rows = [json.loads(line) for line in raw.decode('utf-8').splitlines() if line.strip()]
    required = {'pair_id','query','domain','positive_document_id','positive_chunk_id','positive_passage','positive_source_url','negative_candidates','source_group','split','provenance','query_review_status','training_eligible'}
    if len(rows) != manifest['candidate_count'] or any(not required <= row.keys() for row in rows):
        raise ValueError('Candidate row count or required fields do not match manifest.')
    if len({row['pair_id'] for row in rows}) != len(rows):
        raise ValueError('Duplicate candidate pair IDs.')
    chunks = {row['chunk_id']: row for row in load_chunks(DATA)}
    for row in rows:
        positive = chunks.get(row['positive_chunk_id'])
        if not positive or positive['document_id'] != row['positive_document_id'] or positive['source_url'] != row['positive_source_url'] or positive['chunk_text'] != row['positive_passage']:
            raise ValueError(f"Positive passage/source mismatch for {row['pair_id']}.")
        if not row['negative_candidates']:
            raise ValueError(f"No hard-negative candidates for {row['pair_id']}.")
        for candidate in row['negative_candidates']:
            negative = chunks.get(candidate.get('chunk_id'))
            if not negative or negative['document_id'] == row['positive_document_id'] or negative['chunk_text'] != candidate.get('passage'):
                raise ValueError(f"Invalid or same-source negative candidate for {row['pair_id']}.")
        if row['training_eligible'] or row['positive_verification_status'] != 'pending_human_passage_alignment_review' or row['negative_verification_status'] != 'pending_human_false_negative_review':
            raise ValueError('Unreviewed candidate was marked eligible.')
    source_splits = defaultdict(set)
    for row in rows:
        source_splits[row['source_group']].add(row['split'])
    if any(len(splits) != 1 for splits in source_splits.values()):
        raise ValueError('Source documents cross candidate splits.')
    for split in ('validation','test'):
        heldout = json.loads((DATA / f'evaluation/phase5_{split}_queries.json').read_text(encoding='utf-8'))['queries']
        for row in rows:
            if row['split'] == 'train' and any(near_duplicate(row['query'], item['question']) for item in heldout):
                raise ValueError(f"Training query near-duplicates original {split} query: {row['pair_id']}.")
    for index, row in enumerate(rows):
        for other in rows[index+1:]:
            if row['domain'] == other['domain'] and row['split'] != other['split'] and near_duplicate(row['query'], other['query']):
                raise ValueError(f"Near-duplicate candidate queries cross splits: {row['pair_id']} / {other['pair_id']}.")
    return {'status':'structurally_valid_review_pending','candidate_count':len(rows),'rows_by_split':manifest['rows_by_split'],'domain_counts':manifest['domain_counts'],'source_groups':len(source_splits),'candidate_sha256':manifest['candidate_jsonl_sha256'],'human_verified':False,'training_gate_passed':False,'training_gate_blockers':manifest['training_gate_blockers']}


if __name__ == '__main__':
    print(json.dumps(validate(), indent=2, ensure_ascii=False))
