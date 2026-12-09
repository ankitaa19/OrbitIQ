#!/usr/bin/env python3
"""Expand review-pending contrastive pairs while reserving held-out source groups."""
import csv,hashlib,json,re,sys
from collections import Counter,defaultdict
from difflib import SequenceMatcher
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]; sys.path.insert(0,str(ROOT/'backend'))
from app.services.knowledge import load_chunks
DATA=ROOT/'backend/data'; V1=DATA/'training/phase8'; OUT=DATA/'training/phase8-v2'
DOMAIN_MAP={"Satellites and Spacecraft":"Satellites and spacecraft","Satellites and spacecraft":"Satellites and spacecraft","Orbital Mechanics":"Orbital mechanics","Orbital mechanics":"Orbital mechanics","Space Missions and Exploration":"Missions and exploration","Missions and exploration":"Missions and exploration","Earth Observation and Space Applications":"Earth observation","Earth observation":"Earth observation","Space Environment and Astronomy":"Space environment","Space environment and astronomy":"Space environment","Space environment":"Space environment","Astronomy":"Astronomy"}
STOP={"a","an","and","are","as","at","be","by","does","for","from","how","in","is","it","of","on","or","the","to","what","when","where","which","why","with"}
def tokens(text):return [w for w in re.findall(r'[a-z0-9]+',text.casefold()) if len(w)>1 and w not in STOP]
def near_duplicate(a,b):
 if SequenceMatcher(None,a.casefold(),b.casefold()).ratio()>=.82:return True
 x,y=tokens(a),tokens(b);x=set(zip(x,x[1:],x[2:],x[3:]));y=set(zip(y,y[1:],y[2:],y[3:]));return bool(x and y and len(x&y)/len(x|y)>=.45)
def new_split(source_id):
 n=int(hashlib.sha256(f'phase8-v2:{source_id}'.encode()).hexdigest()[:8],16)%10
 return 'validation' if n<2 else 'train'
def main():
 old=[json.loads(x) for x in (V1/'training_candidates.jsonl').read_text().splitlines() if x.strip()]
 old_manifest=json.loads((V1/'training_manifest.json').read_text())
 eval_manifest=json.loads((DATA/'evaluation/phase8-independent-v1/evaluation_manifest.json').read_text())
 reserved=set(eval_manifest['source_documents_excluded_from_training'])
 chunks=load_chunks(DATA);by_doc=defaultdict(list)
 for c in chunks:by_doc[c['document_id']].append(c)
 docs_manifest=json.loads((DATA/'documents/sources.json').read_text())['sources']
 category_by_doc={row['document_id']:DOMAIN_MAP.get(row.get('coverage_domain'),row.get('category','Uncategorized')) for row in docs_manifest}
 candidates=[];excluded=[];used_questions=[];assignments={}
 def split_for(doc_id):
  if doc_id not in assignments:
   assignments[doc_id]=new_split(doc_id)
  return assignments[doc_id]
 # Preserve original train/validation candidates, but never put held-out source groups into supervision.
 old_split={}
 for row in old:
  old_split[row['source_group']]=row['split']
  if row['source_group'] in reserved:
   excluded.append({'record_id':row['pair_id'],'reason':'source_group_reserved_for_independent_heldout'})
   continue
  if row['split']=='test':
   excluded.append({'record_id':row['pair_id'],'reason':'prior_candidate_test_rows_are_not_supervision'})
   continue
  doc=row['positive_document_id']; domain=DOMAIN_MAP.get(row['domain'],row['domain'])
  candidates.append({'record_id':row['pair_id'],'pair_id':row['pair_id'],'query':row['query'],'domain':domain,'positive_document_id':doc,'positive_chunk_id':row['positive_chunk_id'],'positive_passage':row['positive_passage'],'positive_source_url':row['positive_source_url'],'positive_term_overlap':row['positive_term_overlap'],'negative_candidates':row['negative_candidates'],'split':row['split'],'source_group':doc,'provenance':row['provenance'],'origin_id':row.get('origin_id'),'query_review_status':row['query_review_status'],'training_eligible':False,'candidate_generation':'preserved_phase8_v1_source_grounded_candidate'})
  used_questions.append(row['query'])
  assignments[doc]=row['split']
 # Add distinct existing AI-assisted FAQ questions from non-held-out documents only.
 faqs=json.loads((DATA/'faqs/generated_faqs.json').read_text(encoding='utf-8'))
 for faq in sorted(faqs,key=lambda x:x['faq_id']):
  doc=faq.get('source_id')
  if doc in reserved:
   excluded.append({'record_id':f"faq:{faq['faq_id']}:{doc}",'reason':'source_group_reserved_for_independent_heldout'});continue
  if not by_doc.get(doc):
   excluded.append({'record_id':f"faq:{faq['faq_id']}:{doc}",'reason':'source_not_in_searchable_corpus'});continue
  match=next((q for q in used_questions if near_duplicate(faq['question'],q)),None)
  if match:
   excluded.append({'record_id':f"faq:{faq['faq_id']}:{doc}",'reason':'exact_or_near_duplicate_question','matching_question':match});continue
  domain=DOMAIN_MAP.get(faq.get('category'),faq.get('category','Uncategorized'))
  q_terms=set(tokens(faq['question']+' '+faq['answer']))
  positive=max(by_doc[doc],key=lambda c:(len(q_terms&set(tokens(c['chunk_text']))),len(c['chunk_text'])))
  overlap=len(q_terms&set(tokens(positive['chunk_text'])))/max(1,len(q_terms))
  potential=[c for c in chunks if c['document_id']!=doc and DOMAIN_MAP.get(c.get('coverage_domain',c.get('category')),c.get('category'))==domain]
  negatives=sorted(potential,key=lambda c:(-len(set(tokens(faq['question']))&set(tokens(c['chunk_text']))),c['chunk_id']))[:2]
  if len(negatives)<2:
   excluded.append({'record_id':f"faq:{faq['faq_id']}:{doc}",'reason':'fewer_than_two_same_domain_negative_candidates'});continue
  split=split_for(doc)
  record_id=f"faq:{faq['faq_id']}:{doc}"
  candidates.append({'record_id':record_id,'pair_id':record_id,'query':faq['question'],'domain':domain,'positive_document_id':doc,'positive_chunk_id':positive['chunk_id'],'positive_passage':positive['chunk_text'],'positive_source_url':positive['source_url'],'positive_term_overlap':round(overlap,4),'negative_candidates':[{'chunk_id':c['chunk_id'],'document_id':c['document_id'],'passage':c['chunk_text'],'source_url':c['source_url'],'label_status':'candidate_not_verified_as_negative'} for c in negatives],'split':split,'source_group':doc,'provenance':'AI_assisted_source_grounded_FAQ','origin_id':faq['faq_id'],'query_review_status':'AI_assisted_pending_human_question_and_passage_review','training_eligible':False,'candidate_generation':'existing_generated_faq_exact_source_document'})
  used_questions.append(faq['question'])
 source_splits=defaultdict(set)
 for row in candidates:source_splits[row['source_group']].add(row['split'])
 if any(len(v)>1 for v in source_splits.values()):raise ValueError('Source document split leakage found.')
 for i,row in enumerate(candidates):
  for other in candidates[i+1:]:
   if row['split']!=other['split'] and row['domain']==other['domain'] and near_duplicate(row['query'],other['query']):raise ValueError(f"Near-duplicate questions cross splits: {row['record_id']} / {other['record_id']}")
  if row['source_group'] in reserved:raise ValueError(f"Held-out source leaked into training candidate rows: {row['record_id']}")
 candidates.sort(key=lambda r:r['record_id'])
 raw=''.join(json.dumps(r,sort_keys=True,ensure_ascii=False)+'\n' for r in candidates).encode()
 manifest={'schema_version':1,'dataset_id':'orbitiq-phase8-training-v2','candidate_count':len(candidates),'candidate_jsonl_sha256':hashlib.sha256(raw).hexdigest(),'rows_by_split':dict(Counter(r['split'] for r in candidates)),'domain_counts':dict(Counter(r['domain'] for r in candidates)),'provenance_counts':dict(Counter(r['provenance'] for r in candidates)),'source_document_count':len(source_splits),'source_group_leakage':{},'heldout_source_documents_excluded':sorted(reserved),'excluded_record_count':len(excluded),'excluded_reasons':dict(Counter(r['reason'] for r in excluded)),'excluded_records':excluded,'hard_negative_candidates':sum(len(r['negative_candidates']) for r in candidates),'hard_negative_reviews_pending':sum(len(r['negative_candidates']) for r in candidates),'positive_passage_reviews_pending':len(candidates),'question_accuracy_reviews_pending':len(candidates),'candidate_data_is_human_verified':False,'training_gate_passed':False,'training_gate_policy':'Exploratory training requires >=20 approved train pairs and >=5 approved validation pairs, with each used pair having all negatives reviewed and at least one retained irrelevant negative. Independent held-out review is reserved for final evaluation/release and does not block a small exploratory training run.','quality_notes':['All content comes from existing project queries, seed FAQs, generated source-grounded FAQs, and exact corpus passages.','AI-assisted FAQ candidates remain pending question accuracy and passage-alignment review.','All 8 source groups reserved for the independent candidate benchmark are excluded from this supervised dataset.','Source-group split isolation and near-duplicate cross-split checks passed.','No original phase 5 or phase 8 v1 evaluation artifact was modified.']}
 OUT.mkdir(parents=True,exist_ok=True);(OUT/'training_candidates.jsonl').write_bytes(raw);(OUT/'training_manifest.json').write_text(json.dumps(manifest,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
 fields=['record_id','split','domain','query','positive_document_id','positive_chunk_id','positive_source_url','positive_passage','positive_term_overlap','scientifically_accurate','positive_answers_question','positive_sufficient_evidence','question_ambiguous','decision','negative_reviews','corrected_question','corrected_positive_passage','reviewer_id','comments']
 with (OUT/'training_review_template.csv').open('w',encoding='utf-8-sig',newline='') as f:
  w=csv.DictWriter(f,fieldnames=fields);w.writeheader()
  for row in candidates:w.writerow({'record_id':row['record_id'],'split':row['split'],'domain':row['domain'],'query':row['query'],'positive_document_id':row['positive_document_id'],'positive_chunk_id':row['positive_chunk_id'],'positive_source_url':row['positive_source_url'],'positive_passage':row['positive_passage'],'positive_term_overlap':row['positive_term_overlap'],'decision':'pending','negative_reviews':json.dumps([{'chunk_id':n['chunk_id'],'document_id':n['document_id'],'source_url':n['source_url'],'passage':n['passage'],'is_irrelevant':None} for n in row['negative_candidates']],ensure_ascii=False)})
 print(json.dumps({k:manifest[k] for k in ('candidate_count','rows_by_split','domain_counts','provenance_counts','source_document_count','excluded_record_count','excluded_reasons','hard_negative_candidates','candidate_jsonl_sha256')},indent=2,ensure_ascii=False))
if __name__=='__main__':main()
