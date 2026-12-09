#!/usr/bin/env python3
"""Run local-only passage alignment, negative-risk, and question similarity screens."""
import hashlib,json,sys
from collections import Counter,defaultdict
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
sys.path.insert(0,str(ROOT/'backend'))
from app.services.knowledge import load_chunks
from scripts.phase8_quality import load_encoder,encode,cos,lexical_coverage,positive_score,negative_risk,near_duplicate,write_json
DATA=ROOT/'backend/data';TR=DATA/'training/phase8-v2/training_candidates.jsonl';TM=DATA/'training/phase8-v2/training_manifest.json';EV=DATA/'evaluation/phase8-independent-v1/evaluation_candidates.jsonl';EM=DATA/'evaluation/phase8-independent-v1/evaluation_manifest.json'
def read_jsonl(p):return [json.loads(x) for x in p.read_text().splitlines() if x.strip()]
def audit():
 train=read_jsonl(TR);held=read_jsonl(EV);tman=json.loads(TM.read_text());eman=json.loads(EM.read_text());reserved=set(eman['source_documents_excluded_from_training']);chunks=load_chunks(DATA);byid={c['chunk_id']:c for c in chunks};bydoc=defaultdict(list)
 for c in chunks:bydoc[c['document_id']].append(c)
 faqs=[]
 for name in ('faqs.json','generated_faqs.json'):faqs.extend(json.loads((DATA/'faqs'/name).read_text()))
 faq_by_id={r['faq_id']:r for r in faqs}
 model,model_name,revision=load_encoder()
 qtexts=[r['query'] for r in train];pos_texts=[r['positive_passage'] for r in train];neg_texts=[n['passage'] for r in train for n in r['negative_candidates']]
 answer_by_row=[(faq_by_id.get(r.get('origin_id')) or {}).get('answer','') for r in train]
 old_vec=encode(model,qtexts+pos_texts+neg_texts)
 n=len(train);qv=old_vec[:n];pv=old_vec[n:2*n];nv=old_vec[2*n:]
 # Inspect every current positive against every passage in its own source document.
 all_docpassages=[];doc_offsets=[]
 for r in train:
  start=len(all_docpassages);all_docpassages.extend(bydoc[r['positive_document_id']]);doc_offsets.append((start,len(all_docpassages)))
 dpv=encode(model,[c['chunk_text'] for c in all_docpassages])
 answer_ids=[i for i,a in enumerate(answer_by_row) if a]
 av=encode(model,[answer_by_row[i] for i in answer_ids]);answer_vec={i:av[k] for k,i in enumerate(answer_ids)}
 positive_audit=[];passage_offset=0
 for i,r in enumerate(train):
  start,end=doc_offsets[i];docpass=all_docpassages[start:end];q_scores=qv[i]@dpv[start:end].T
  ans_scores=answer_vec[i]@dpv[start:end].T if i in answer_vec else None
  cover=[lexical_coverage(answer_by_row[i] or r['query'],c['chunk_text']) for c in docpass]
  scores=[positive_score(float(q_scores[j]),float(ans_scores[j]) if ans_scores is not None else None,cover[j]) for j in range(len(docpass))]
  best=int(np.argmax(scores));cur=next((j for j,c in enumerate(docpass) if c['chunk_id']==r['positive_chunk_id']),0)
  positive_audit.append({'record_id':r['record_id'],'split':r['split'],'domain':r['domain'],'question':r['query'],'expected_faq_answer':answer_by_row[i] or None,'selected_chunk_ids':r.get('positive_source_chunk_ids',[r['positive_chunk_id']]),'selected_passage':r['positive_passage'],'selected_query_cosine':round(float(q_scores[cur]),4),'selected_answer_cosine':round(float(ans_scores[cur]),4) if ans_scores is not None else None,'selected_lexical_coverage':round(cover[cur],4),'selected_alignment_score':round(scores[cur],4),'best_same_document_chunk_id':docpass[best]['chunk_id'],'best_same_document_score':round(scores[best],4),'best_same_document_query_cosine':round(float(q_scores[best]),4),'best_same_document_answer_cosine':round(float(ans_scores[best]),4) if ans_scores is not None else None,'selection_gap':round(scores[best]-scores[cur],4),'automated_status':'review_required' if scores[cur]<.40 or scores[best]-scores[cur]>.07 else 'screened_no_large_mismatch_detected','human_review_status':'pending'})
 # Audit every existing negative: reservation, split membership, and semantic relevance risk.
 source_split=defaultdict(set)
 for r in train:source_split[r['positive_document_id']].add(r['split'])
 negative_audit=[];negative_offset=0
 for i,r in enumerate(train):
  for j,neg in enumerate(r['negative_candidates']):
   source=neg['document_id'];qscore=cos(qv[i],nv[negative_offset]);pscore=cos(pv[i],nv[negative_offset]);anscore=cos(answer_vec[i],nv[negative_offset]) if i in answer_vec else None;coverage=lexical_coverage(answer_by_row[i] or r['query'],neg['passage']);risk=negative_risk(qscore,anscore,coverage)
   reason=[]
   if source in reserved:reason.append('reserved_heldout_source')
   if source==r['positive_document_id']:reason.append('same_positive_document')
   if source_split.get(source) and r['split'] not in source_split[source]:reason.append('source_assigned_to_other_split')
   if risk>=.55 or qscore>=max(.50,cos(qv[i],pv[i])-.05):reason.append('potential_false_negative_semantic_overlap')
   negative_audit.append({'record_id':r['record_id'],'split':r['split'],'negative_chunk_id':neg['chunk_id'],'negative_document_id':source,'source_reserved':source in reserved,'question_cosine':round(qscore,4),'positive_cosine':round(pscore,4),'answer_cosine':round(anscore,4) if anscore is not None else None,'lexical_coverage':round(coverage,4),'relevance_risk_score':round(risk,4),'flags':reason,'human_label':'pending'})
   negative_offset+=1
 # All-pairs semantic similarity; preserve within-split and cross-split findings.
 sims=qv@qv.T;question_pairs=[]
 for i in range(n):
  for j in range(i+1,n):
   sim=float(sims[i,j]);text_near=near_duplicate(train[i]['query'],train[j]['query'])
   if sim>=.77 or text_near:
    question_pairs.append({'record_id_a':train[i]['record_id'],'record_id_b':train[j]['record_id'],'question_a':train[i]['query'],'question_b':train[j]['query'],'split_a':train[i]['split'],'split_b':train[j]['split'],'cosine_similarity':round(sim,4),'text_near_duplicate':text_near,'same_split':train[i]['split']==train[j]['split'],'screen_status':'potential_duplicate_or_close_paraphrase_review_pending'})
 # Existing held-out answers against all proposed supporting passages plus best alternatives from the same reserved source groups.
 answerable=[r for r in held if r['answerable']];held_questions=[r['question'] for r in held];held_vec=encode(model,held_questions);heldout_audit=[];all_pass=[]
 for row in answerable:
  source_docs=row['source_document_ids'];passages=[]
  for doc in source_docs:passages.extend(bydoc[doc])
  all_pass.extend(passages)
 hpass=encode(model,[c['chunk_text'] for c in all_pass]) if all_pass else np.empty((0,384));off=0
 for r in held:
  if not r['answerable']:
   heldout_audit.append({'record_id':r['record_id'],'question':r['question'],'expected_behavior':r['expected_behavior'],'candidate_passage_count':len(r['candidate_passages']),'automated_status':'abstention_case_no_expected_answer','human_review_status':'pending'});continue
  docs=r['source_document_ids'];count=sum(len(bydoc[d]) for d in docs);passages=all_pass[off:off+count];vectors=hpass[off:off+count];off+=count
  av=encode(model,[r['expected_answer']])[0];qidx=next(i for i,x in enumerate(held) if x['record_id']==r['record_id']);
  candidates=[]
  for c,v in zip(passages,vectors):
   ans=cos(av,v);qsim=cos(held_vec[qidx],v);cover=lexical_coverage(r['expected_answer'],c['chunk_text']);candidates.append({'chunk_id':c['chunk_id'],'document_id':c['document_id'],'source_url':c['source_url'],'answer_cosine':round(ans,4),'question_cosine':round(qsim,4),'answer_lexical_coverage':round(cover,4),'alignment_score':round(.45*ans+.25*qsim+.30*cover,4)})
  candidates.sort(key=lambda x:x['alignment_score'],reverse=True);old_ids={p['chunk_id'] for p in r['candidate_passages']};old_ranked=[x for x in candidates if x['chunk_id'] in old_ids]
  heldout_audit.append({'record_id':r['record_id'],'question':r['question'],'question_type':r['question_type'],'expected_answer':r['expected_answer'],'source_document_ids':docs,'original_candidate_passages':old_ranked,'best_same_source_alternatives':candidates[:6],'original_best_alignment_score':max((x['alignment_score'] for x in old_ranked),default=None),'best_available_alignment_score':candidates[0]['alignment_score'] if candidates else None,'automated_status':'review_required' if not old_ranked or max((x['alignment_score'] for x in old_ranked),default=0)<.35 else 'screened_candidate_support_found','human_relevance_status':'pending'})
 # Group held-out similarity and include prescribed and ungrouped relations.
 held_qv=held_vec;sims_h=held_qv@held_qv.T;held_pairs=[]
 for i in range(len(held)):
  for j in range(i+1,len(held)):
   sim=float(sims_h[i,j]);same=held[i]['question_group_id']==held[j]['question_group_id'];near=near_duplicate(held[i]['question'],held[j]['question'])
   if sim>=.77 or near:held_pairs.append({'record_id_a':held[i]['record_id'],'record_id_b':held[j]['record_id'],'similarity':round(sim,4),'same_declared_group':same,'text_near_duplicate':near,'screen_status':'declared_related_group' if same else 'related_question_group_review_required'})
 leaks=[x for x in negative_audit if x['source_reserved']]
 risk=[x for x in negative_audit if 'potential_false_negative_semantic_overlap' in x['flags']]
 lowpos=[x for x in positive_audit if x['automated_status']=='review_required']
 report={'schema_version':1,'audit_id':'orbitiq-phase8-v2-offline-screen-v1','method':'Local SentenceTransformer cosine similarity and lexical coverage only; deterministic screening, not entailment and not human approval.','embedding_model':model_name,'embedding_revision':revision,'input_training_records':len(train),'input_heldout_records':len(held),'reserved_heldout_source_documents':sorted(reserved),'training_positive_reserved_source_count':sum(x['positive_document_id'] in reserved for x in train),'negative_candidate_count':len(negative_audit),'reserved_source_negative_count':len(leaks),'reserved_source_negative_by_split':dict(Counter(x['split'] for x in leaks)),'records_with_reserved_negative':len({x['record_id'] for x in leaks}),'potential_false_negative_candidate_count':len(risk),'question_similarity_candidate_pairs':len(question_pairs),'question_similarity_pairs_within_split':sum(x['same_split'] for x in question_pairs),'question_similarity_pairs_cross_split':sum(not x['same_split'] for x in question_pairs),'positive_passage_low_or_mismatch_count':len(lowpos),'heldout_answerable_records_audited':len(answerable),'heldout_abstention_records_audited':len(held)-len(answerable),'heldout_candidate_passages_in_original_dataset':sum(len(r['candidate_passages']) for r in held),'heldout_question_similarity_pairs':len(held_pairs),'all_human_reviews_pending':True,'training_positive_audit':positive_audit,'negative_candidate_audit':negative_audit,'training_question_similarity_pairs':question_pairs,'heldout_answer_passage_audit':heldout_audit,'heldout_question_similarity_pairs_detail':held_pairs,'original_training_manifest_sha256':tman['candidate_jsonl_sha256'],'original_heldout_manifest_sha256':eman['candidate_jsonl_sha256']}
 out=DATA/'evaluation/phase8-quality-audit-v2.json';write_json(out,report)
 print(json.dumps({k:report[k] for k in ('audit_id','input_training_records','input_heldout_records','negative_candidate_count','reserved_source_negative_count','reserved_source_negative_by_split','records_with_reserved_negative','potential_false_negative_candidate_count','question_similarity_candidate_pairs','question_similarity_pairs_within_split','positive_passage_low_or_mismatch_count','heldout_answerable_records_audited','heldout_abstention_records_audited','heldout_candidate_passages_in_original_dataset','heldout_question_similarity_pairs')},indent=2))
 print('Audit written:',out)
if __name__=='__main__':audit()
