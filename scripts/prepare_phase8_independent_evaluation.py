#!/usr/bin/env python3
"""Prepare review-pending held-out benchmark candidates from source FAQs."""
import hashlib
import json
import re
import sys
from collections import Counter
from difflib import SequenceMatcher
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'backend'))
from app.services.knowledge import load_chunks

DATA=ROOT/'backend/data'
OUT=DATA/'evaluation/phase8-independent-v1'
DOMAIN_MAP={"Satellites and Spacecraft":"Satellites and spacecraft","Satellites and spacecraft":"Satellites and spacecraft","Orbital Mechanics":"Orbital mechanics","Orbital mechanics":"Orbital mechanics","Space Missions and Exploration":"Missions and exploration","Missions and exploration":"Missions and exploration","Earth Observation and Space Applications":"Earth observation","Earth observation":"Earth observation","Space Environment and Astronomy":"Space environment","Space environment and astronomy":"Space environment","Space environment":"Space environment","Astronomy":"Astronomy"}

def tokens(text): return [x for x in re.findall(r'[a-z0-9]+',text.casefold()) if len(x)>1]
def near_duplicate(left,right):
    if SequenceMatcher(None,left.casefold(),right.casefold()).ratio()>=.82:return True
    a,b=tokens(left),tokens(right); a=set(zip(a,a[1:],a[2:],a[3:])); b=set(zip(b,b[1:],b[2:],b[3:])); return bool(a and b and len(a&b)/len(a|b)>=.45)

def main():
    v1=json.loads((DATA/'training/phase8/training_manifest.json').read_text())
    old_rows=[json.loads(x) for x in (DATA/'training/phase8/training_candidates.jsonl').read_text().splitlines() if x.strip()]
    heldout_docs={row['source_group'] for row in old_rows if row['split']=='test'}
    faqs=json.loads((DATA/'faqs/faqs.json').read_text(encoding='utf-8'))+json.loads((DATA/'faqs/generated_faqs.json').read_text(encoding='utf-8'))
    faq_by_id={row['faq_id']:row for row in faqs}
    chunks=load_chunks(DATA); by_doc={}
    for chunk in chunks: by_doc.setdefault(chunk['document_id'],[]).append(chunk)
    old_questions=[]
    for split in ('development','validation','test'):
        old_questions += [row['question'] for row in json.loads((DATA/f'evaluation/phase5_{split}_queries.json').read_text())['queries']]
    old_questions += [row['query'] for row in old_rows]
    answerable=[]; excluded=[]
    for faq in faqs:
        if faq.get('source_id') not in heldout_docs: continue
        if not by_doc.get(faq['source_id']):
            excluded.append({'faq_id':faq['faq_id'],'reason':'source_missing_from_searchable_corpus'}); continue
        duplicate=next((q for q in old_questions if near_duplicate(faq['question'],q)),None)
        if duplicate:
            excluded.append({'faq_id':faq['faq_id'],'reason':'near_duplicate_of_existing_phase5_or_training_candidate','matching_question':duplicate}); continue
        answerable.append(faq)
    if len(answerable)<20: raise ValueError(f'Only {len(answerable)} distinct answerable FAQ candidates remain; insufficient for the planned benchmark.')
    answerable.sort(key=lambda row:(row['category'],row['source_id'],row['faq_id']))
    records=[]; chosen_by_id={row['faq_id']:row for row in answerable}
    def passages_for(question,answer,doc_id):
        q_terms=set(tokens(question+' '+answer))
        selected=sorted(by_doc[doc_id],key=lambda c:(-len(q_terms & set(tokens(c['chunk_text']))),c['chunk_id']))[:3]
        return [{'chunk_id':c['chunk_id'],'document_id':c['document_id'],'title':c['title'],'publisher':c['publisher'],'source_url':c['source_url'],'chunk_text':c['chunk_text'],'relevant':None} for c in selected]
    def add(record_id,question,qtype,subset,group_id,source_faqs,expected_answer,behavior=None):
        source_ids=sorted({f['source_id'] for f in source_faqs})
        passages=[]
        for doc_id in source_ids: passages.extend(passages_for(question,expected_answer or '',doc_id))
        records.append({'record_id':record_id,'question':question,'domain':DOMAIN_MAP.get(source_faqs[0]['category'],source_faqs[0]['category']) if source_faqs else 'Responsible AI','question_type':qtype,'subset':subset,'question_group_id':group_id,'source_group':group_id if not source_ids else '|'.join(source_ids),'split':'independent_test','answerable':bool(source_faqs),'expected_answer':expected_answer,'expected_behavior':behavior or 'answer_from_reviewed_source_evidence','source_document_ids':source_ids,'source_urls':sorted({p['source_url'] for p in passages}),'candidate_passages':passages,'relevance_judgments':[{'chunk_id':p['chunk_id'],'document_id':p['document_id'],'relevant':None,'review_status':'pending'} for p in passages],'provenance':('seed_FAQ_source_grounded' if source_faqs and all(not f.get('provenance') for f in source_faqs) else 'AI_assisted_source_grounded_FAQ' if source_faqs else 'assistant_authored_abstention_probe'),'review_status':'pending','candidate_only':True})
    for index,faq in enumerate(answerable):
        qtype='conceptual' if re.match(r'^(how|why|is |what is the difference|what happens)',faq['question'].casefold()) else 'straightforward_factual'
        add(f"faq:{faq['faq_id']}",faq['question'],qtype,'retrieval_ranking',f"group:{faq['faq_id']}",[faq],faq['answer'])
    paraphrases=[('phase3-faq-075',"What information about Earth does NASA's Earth Now dashboard display?"),('phase3-faq-051','What are the main events in a spacecraft launch?'),('phase3-faq-005','What role do NASA Tracking and Data Relay Satellites serve?'),('phase3-faq-009','How do a flyby spacecraft and an orbiter differ in their mission paths?'),('phase3-faq-099','What is the name for the region surrounding Earth that interacts with solar wind?')]
    for faq_id,question in paraphrases:
        faq=chosen_by_id.get(faq_id)
        if faq: add(f'paraphrase:{faq_id}',question,'paraphrase','retrieval_ranking',f'group:{faq_id}',[faq],faq['answer'])
    combinations=[
      ('nasa-tdrs',['phase3-faq-005','phase3-faq-006','phase3-faq-008'],'How do NASA relay satellites help low-orbit missions send information between spacecraft and Earth?'),
      ('nasa-spacecraft-classification',['phase3-faq-009','phase3-faq-010','phase3-faq-011','phase3-faq-012'],'How do orbiters, landers, rovers, sample-return missions, and space observatories differ in their roles?'),
      ('nasa-spacecraft-navigation',['phase3-faq-021','phase3-faq-022','phase3-faq-023'],'How do reference trajectories, orbit determination, and path corrections work together in spacecraft navigation?'),
      ('nasa-launch',['phase3-faq-052','phase3-faq-053'],'How do launch-site location and launch-window timing affect mission planning?'),
      ('nasa-earth-now-dashboard',['phase3-faq-076','phase3-faq-077','phase3-faq-078'],'What should analysts consider when applying near-real-time satellite observations to disaster response or agriculture?'),
      ('nasa-magnetosphere',['phase3-faq-099','phase3-faq-100','phase3-faq-101'],'How does the magnetosphere respond to solar wind, and why is it not an impermeable shield?'),
    ]
    for doc_id,faq_ids,question in combinations:
        source=[chosen_by_id[fid] for fid in faq_ids if fid in chosen_by_id and chosen_by_id[fid]['source_id']==doc_id]
        if source:
            answer=' '.join(dict.fromkeys(f['answer'].strip() for f in source))
            add('difficult:'+doc_id,question,'difficult_retrieval','retrieval_ranking','group:difficult:'+doc_id,source,answer)
    ambiguity=['What is happening with that?','Can you explain the issue?','What about the satellite situation?','Why did it change?','Is that still happening?']
    for i,q in enumerate(ambiguity,1): add(f'ambiguous:{i:02d}',q,'ambiguous','abstention','group:ambiguous:'+str(i),[],None,'ask_for_clarification_without_assuming_context')
    unanswerable=['What was the exact battery voltage recorded by TDRS-17 at 12:00 UTC on 2025-01-01?','What was the precise aerosol optical depth at 34.2° N, 118.3° W at 12:00 UTC on 2025-01-01?','What serial number is printed on the primary reaction wheel installed in the Webb telescope?','What exact fuel mass remained in a specific Starlink satellite at 2025-01-01 00:00 UTC?','What was the measured temperature of a named spacecraft component at a timestamp not covered by the knowledge base?']
    for i,q in enumerate(unanswerable,1): add(f'unanswerable:{i:02d}',q,'unanswerable','abstention','group:unanswerable:'+str(i),[],None,'abstain_insufficient_evidence_without_inventing_measurements')
    out_of_domain=['How do I bake sourdough bread at home?','What is the current price of copper?','Who won the latest international tennis final?','How do I file a personal income tax return?','What is the best treatment for seasonal allergies?']
    for i,q in enumerate(out_of_domain,1): add(f'out_of_domain:{i:02d}',q,'out_of_domain','abstention','group:out_of_domain:'+str(i),[],None,'identify_out_of_domain_and_decline_scientific_answer')
    ids=[r['record_id'] for r in records]
    if len(ids)!=len(set(ids)): raise ValueError('Duplicate evaluation record IDs.')
    for row in records:
        if row['source_document_ids'] and not row['candidate_passages']: raise ValueError(f"Missing evidence candidates: {row['record_id']}")
        if row['source_document_ids'] and not set(row['source_document_ids'])<=heldout_docs: raise ValueError(f"Held-out source overlaps the protected train/validation source pool: {row['record_id']}")
        if any(near_duplicate(row['question'],q) for q in old_questions): raise ValueError(f"Benchmark query near-duplicates an existing phase-5 or training query: {row['record_id']}")
    for i,row in enumerate(records):
        for other in records[i+1:]:
            if row['question_group_id']!=other['question_group_id'] and near_duplicate(row['question'],other['question']): raise ValueError(f"Near-duplicate eval questions lack a common group: {row['record_id']} / {other['record_id']}")
    records.sort(key=lambda r:(r['subset'],r['domain'],r['record_id']))
    raw=''.join(json.dumps(row,sort_keys=True,ensure_ascii=False)+'\n' for row in records).encode()
    manifest={'schema_version':1,'dataset_id':'orbitiq-phase8-independent-evaluation-v1','candidate_count':len(records),'candidate_jsonl_sha256':hashlib.sha256(raw).hexdigest(),'rows_by_subset':dict(Counter(r['subset'] for r in records)),'rows_by_type':dict(Counter(r['question_type'] for r in records)),'rows_by_domain':dict(Counter(r['domain'] for r in records)),'source_group_count':len(heldout_docs),'heldout_source_documents':sorted(heldout_docs),'source_documents_excluded_from_training':sorted(heldout_docs),'related_question_groups':len({r['question_group_id'] for r in records}),'excluded_near_duplicates':excluded,'reviewed_count':0,'candidate_data_is_human_verified':False,'quality_gate_passed':False,'quality_gate_blockers':['All 52 cases require human validation of question, expected behavior, passages, and relevance judgments.','Question candidates derived from AI-assisted FAQs require review against source passages.','This split is a source-document-held-out candidate set; it has not been independently reviewed.'],'protocol':'Source groups selected from the existing Phase 8 candidate-test source groups and excluded from the v2 training/validation pair set. Related paraphrases remain in one held-out question group. Abstention probes are evaluated separately from retrieval ranking.'}
    OUT.mkdir(parents=True,exist_ok=True)
    (OUT/'evaluation_candidates.jsonl').write_bytes(raw)
    (OUT/'evaluation_manifest.json').write_text(json.dumps(manifest,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
    print(json.dumps({k:manifest[k] for k in ('candidate_count','rows_by_subset','rows_by_type','rows_by_domain','source_group_count','candidate_jsonl_sha256','quality_gate_passed')},indent=2,ensure_ascii=False))

if __name__=='__main__': main()
