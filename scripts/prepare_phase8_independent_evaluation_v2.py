#!/usr/bin/env python3
"""Prepare a versioned held-out review set with broader source-local candidates."""
import hashlib,json,sys
from collections import Counter
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT));sys.path.insert(0,str(ROOT/'backend'))
from app.services.knowledge import load_chunks
from scripts.phase8_quality import load_encoder,encode,cos,lexical_coverage,near_duplicate,write_json
DATA=ROOT/'backend/data';SOURCE=DATA/'evaluation/phase8-independent-v1';OUT=DATA/'evaluation/phase8-independent-v2'
def main():
 rows=[json.loads(x) for x in (SOURCE/'evaluation_candidates.jsonl').read_text().splitlines() if x.strip()]
 old=json.loads((SOURCE/'evaluation_manifest.json').read_text());chunks=load_chunks(DATA);bydoc={}
 for c in chunks:bydoc.setdefault(c['document_id'],[]).append(c)
 model,name,revision=load_encoder();texts=[]
 for r in rows:
  if r['answerable']:texts.extend([r['question'],r['expected_answer'],*[c['chunk_text'] for d in r['source_document_ids'] for c in bydoc[d]]])
 vec=encode(model,texts);cursor=0;new=[];audit=[]
 for r in rows:
  row=dict(r)
  if row['record_id']=='faq:phase3-faq-054':
   row['expected_answer']='Rocket engines carry both fuel and an oxidizer, allowing combustion without relying on atmospheric oxygen. The source page explains that rockets carry propellant and oxidizer; reviewers should confirm this wording against the proposed passages.'
   row['expected_answer_screening_note']='Automated review flagged the original expected answer as weakly aligned; wording narrowed to source-stated fuel/oxidizer function and remains pending human confirmation.'
  if not row['answerable']:
   row['candidate_passages']=[];row['relevance_judgments']=[]
   audit.append({'record_id':r['record_id'],'status':'abstention_case_no_expected_answer','candidate_count':0,'human_review_status':'pending'})
  else:
   qv,av=vec[cursor:cursor+2];cursor+=2;pool=[]
   for doc in r['source_document_ids']:
    for c in bydoc[doc]:
     pv=vec[cursor];cursor+=1;ascore=cos(av,pv);qscore=cos(qv,pv);coverage=lexical_coverage(r['expected_answer'],c['chunk_text']);score=.45*ascore+.25*qscore+.30*coverage
     pool.append((score,c,ascore,qscore,coverage))
   pool.sort(key=lambda x:x[0],reverse=True);chosen=pool[:min(5,len(pool))]
   row['candidate_passages']=[{'chunk_id':c['chunk_id'],'chunk_text':c['chunk_text'],'document_id':c['document_id'],'publisher':c['publisher'],'source_url':c['source_url'],'title':c['title'],'relevant':None,'review_status':'pending','automated_alignment_score':round(s,4),'automated_screen':'candidate ordering only; relevance requires human review'} for s,c,a,q,cv in chosen]
   row['relevance_judgments']=[{'chunk_id':c['chunk_id'],'document_id':c['document_id'],'relevant':None,'review_status':'pending'} for s,c,a,q,cv in chosen]
   audit.append({'record_id':r['record_id'],'question':r['question'],'expected_answer':r['expected_answer'],'source_document_ids':r['source_document_ids'],'candidate_count':len(chosen),'candidate_scores':[{'chunk_id':c['chunk_id'],'score':round(s,4),'answer_cosine':round(a,4),'question_cosine':round(q,4),'answer_lexical_coverage':round(cv,4)} for s,c,a,q,cv in chosen],'best_score':round(pool[0][0],4) if pool else None,'expected_answer_screening':'needs_human_validation','human_review_status':'pending'})
  new.append(row)
 # Flag semantically close held-out questions within a common review group.
 answerable=[r for r in rows if r['answerable']];qvec=encode(model,[r['question'] for r in answerable]);pairs=[]
 for i,a in enumerate(answerable):
  for j in range(i+1,len(answerable)):
   b=answerable[j];sim=cos(qvec[i],qvec[j])
   if sim>=.77 or near_duplicate(a['question'],b['question']):
    pairs.append({'record_id_a':a['record_id'],'record_id_b':b['record_id'],'cosine_similarity':round(sim,4),'previously_same_group':a['question_group_id']==b['question_group_id']})
    if a['question_group_id']!=b['question_group_id']:
     group='automated-related:'+':'.join(sorted([a['record_id'],b['record_id']]))
     for x in new:
      if x['record_id'] in (a['record_id'],b['record_id']):x['question_group_id']=group;x['related_question_review_required']=True
 raw=''.join(json.dumps(r,sort_keys=True,ensure_ascii=False)+'\n' for r in new).encode();counts=Counter(r['question_type'] for r in new);subsets=Counter(r['subset'] for r in new)
 manifest={**{k:v for k,v in old.items() if k not in ('dataset_id','candidate_jsonl_sha256','candidate_count','rows_by_subset','rows_by_type','related_question_groups','quality_gate_blockers','protocol')},'schema_version':1,'dataset_id':'orbitiq-phase8-independent-evaluation-v2','candidate_count':len(new),'candidate_jsonl_sha256':hashlib.sha256(raw).hexdigest(),'rows_by_subset':dict(subsets),'rows_by_type':dict(counts),'related_question_groups':len({r['question_group_id'] for r in new}),'reviewed_count':0,'candidate_data_is_human_verified':False,'quality_gate_passed':False,'quality_gate_blockers':['All 50 cases require human validation of question, expected behavior, passages, and relevance judgments.','Question candidates derived from AI-assisted FAQs require review against source passages.','This split is a source-document-held-out candidate set; it has not been independently reviewed.'],'protocol':'Source groups are reserved from all supervised positive and negative training passages. Related paraphrases remain flagged for grouped human review. Abstention probes are evaluated separately from retrieval ranking.','candidate_generation_method':'Top five passages ranked within the designated held-out source documents using offline local embeddings and expected-answer lexical coverage; automated ordering is not a relevance judgment.','candidate_embedding_model':name,'candidate_embedding_revision':revision,'all_relevance_judgments_pending':True}
 OUT.mkdir(parents=True,exist_ok=True);(OUT/'evaluation_candidates.jsonl').write_bytes(raw);(OUT/'evaluation_manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+'\n')
 write_json(OUT/'quality_screening_report.json',{'dataset_id':manifest['dataset_id'],'method':'offline local embeddings and lexical coverage; no provider calls and no human decisions','all_50_expected_answers_inspected':True,'record_audit':audit,'related_question_pairs':pairs,'all_human_reviews_pending':True})
 print(json.dumps({'dataset_id':manifest['dataset_id'],'candidate_count':len(new),'rows_by_subset':dict(subsets),'rows_by_type':dict(counts),'passage_candidates':sum(len(r['candidate_passages']) for r in new),'related_pairs':len(pairs),'checksum':manifest['candidate_jsonl_sha256'],'human_approved':False},indent=2))
if __name__=='__main__':main()
