#!/usr/bin/env python3
"""Build complete, unscored Phase 6 review sheets from saved generated answers/evidence."""
import csv,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'backend'))
from app.core.config import get_settings
from app.services.knowledge import load_chunks
E=ROOT/'backend/data/evaluation'
source=list(csv.DictReader((E/'phase5_human_review_worksheet.csv').open(encoding='utf-8',newline='')))
chunks={row['chunk_id']:row for row in load_chunks(get_settings().data_dir)}
domains={
'p01':'Orbital Mechanics','p02':'Orbital Mechanics','p07':'Orbital Mechanics','p11':'Orbital Mechanics','p14':'Orbital Mechanics',
'p03':'Space Environment and Astronomy','p08':'Space Environment and Astronomy','p12':'Space Environment and Astronomy',
'p04':'Earth Observation and Space Applications','p13':'Earth Observation and Space Applications',
'p06':'Satellites and Spacecraft','p09':'Satellites and Spacecraft','p15':'Satellites and Spacecraft',
'p05':'Space Missions and Exploration','p10':'Space Missions and Exploration','p16':'Space Missions and Exploration'}
fields=['question_id','domain','question','strategy','answer','retrieved_evidence','citation_identifiers','claims_requiring_review','correctness_score_1to5','grounding_score_1to5','citation_support_score_1to5','relevance_score_1to5','completeness_score_1to5','clarity_score_1to5','uncertainty_score_1to5','unsupported_claims','abstention_appropriate','reviewer','human_review_status','notes']
rows=[]
for item in source:
    ids=[x.strip() for x in item['sources_used'].split(',') if x.strip()]
    evidence=[]
    for cid in ids:
        row=chunks[cid]
        evidence.append({k:row.get(k) for k in ('chunk_id','document_id','title','publisher','source_url','page_number','chunk_text')})
    rows.append({'question_id':item['question_id'],'domain':domains.get(item['question_id'],'Review domain classification'),'question':item['question'],'strategy':item['strategy'],'answer':item['answer'],'retrieved_evidence':json.dumps(evidence,ensure_ascii=False),'citation_identifiers':item['citation_ids'],'claims_requiring_review':'All factual claims in this answer require reviewer assessment; enumerate unsupported or disputed claims in the field below.','correctness_score_1to5':'','grounding_score_1to5':'','citation_support_score_1to5':'','relevance_score_1to5':'','completeness_score_1to5':'','clarity_score_1to5':'','uncertainty_score_1to5':'','unsupported_claims':'','abstention_appropriate':'','reviewer':'','human_review_status':'pending','notes':''})
assert len(rows)==80 and all(r['answer'] and r['retrieved_evidence'] for r in rows)
for name,selection in [('phase6_human_review_worksheet.csv',rows),('phase6_initial_review_subset.csv',[r for r in rows if r['question_id'] in {'p01','p03','p04','p06','p10'}])]:
    out=E/name
    with out.open('w',encoding='utf-8-sig',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=fields);writer.writeheader();writer.writerows(selection)
    print(name,'records',len(selection),'domains',json.dumps({d:sum(r['domain']==d for r in selection) for d in sorted({r['domain'] for r in selection})}))
