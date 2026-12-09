#!/usr/bin/env python3
"""Create a versioned, offline-screened training set with passage-level split isolation."""
import csv,hashlib,json,sys
from collections import Counter,defaultdict
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT));sys.path.insert(0,str(ROOT/'backend'))
from app.services.knowledge import load_chunks
from scripts.phase8_quality import load_encoder,encode,cos,lexical_coverage,positive_score,negative_risk,near_duplicate,write_json
DATA=ROOT/'backend/data';SOURCE=DATA/'training/phase8-v2';EVAL=DATA/'evaluation/phase8-independent-v1';OUT=DATA/'training/phase8-v3'
DOMAIN_MAP={'Satellites and Spacecraft':'Satellites and spacecraft','Satellites and spacecraft':'Satellites and spacecraft','Orbital Mechanics':'Orbital mechanics','Orbital mechanics':'Orbital mechanics','Space Missions and Exploration':'Missions and exploration','Missions and exploration':'Missions and exploration','Earth Observation and Space Applications':'Earth observation','Earth observation':'Earth observation','Space Environment and Astronomy':'Space environment','Space environment and astronomy':'Space environment','Space environment':'Space environment','Astronomy':'Astronomy'}
NEGATIVE_RISK_LIMIT=.55
SEMANTIC_DUPLICATE_LIMIT=.91
UNSUPPORTED_OR_MISALIGNED={
 'development_query:orb-03:nasa-gravity-mechanics':'No eligible source passage explicitly defines periapsis and apoapsis; selected passage does not adequately answer the question.',
 'faq:phase3-faq-028:nasa-gravity-mechanics':'No eligible source passage explicitly defines periapsis and apoapsis; selected passage does not adequately answer the question.',
 'faq:phase3-faq-033:nasa-trajectories':'Launch-window evidence is confined to a reserved held-out source document.',
 'faq:phase3-faq-050:nasa-mission-inception':'The selected source document does not support the claimed reason mission risks are evaluated early.',
 'faq:phase3-faq-074:nasa-earth-remote-sensing':'No eligible source passage supports the calibration and validation claim in this question.',
}

def read_jsonl(path):return [json.loads(x) for x in path.read_text().splitlines() if x.strip()]
def faq_map():
 out={}
 for name in ('faqs.json','generated_faqs.json'):
  for row in json.loads((DATA/'faqs'/name).read_text(encoding='utf-8')):out[row['faq_id']]=row
 return out

def main():
 base=read_jsonl(SOURCE/'training_candidates.jsonl');bman=json.loads((SOURCE/'training_manifest.json').read_text());eman=json.loads((EVAL/'evaluation_manifest.json').read_text());reserved=set(eman['source_documents_excluded_from_training']);chunks=load_chunks(DATA);byid={c['chunk_id']:c for c in chunks};bydoc=defaultdict(list)
 for c in chunks:bydoc[c['document_id']].append(c)
 model,model_name,revision=load_encoder();qv=encode(model,[r['query'] for r in base]);doc_domain={}
 for c in chunks:doc_domain[c['document_id']]=DOMAIN_MAP.get(c.get('coverage_domain',c.get('category')),c.get('category','Uncategorized'))
 answer_by_id=faq_map();answers=[(answer_by_id.get(r.get('origin_id')) or {}).get('answer','') for r in base]
 answer_indices=[i for i,x in enumerate(answers) if x];answer_vecs=encode(model,[answers[i] for i in answer_indices]);answer_by_index={i:answer_vecs[j] for j,i in enumerate(answer_indices)}
 # Detect all close semantic pairs, including same-split pairs. Remove only unmistakable duplicates.
 sims=qv@qv.T;similarity_pairs=[];duplicates=set();duplicate_details=[]
 for i in range(len(base)):
  for j in range(i+1,len(base)):
   sim=float(sims[i,j]);text_near=near_duplicate(base[i]['query'],base[j]['query'])
   if sim>=.77 or text_near:
    item={'record_id_a':base[i]['record_id'],'record_id_b':base[j]['record_id'],'question_a':base[i]['query'],'question_b':base[j]['query'],'split_a':base[i]['split'],'split_b':base[j]['split'],'cosine_similarity':round(sim,4),'text_near_duplicate':text_near,'same_split':base[i]['split']==base[j]['split'],'automated_status':'potential_close_paraphrase_review_pending'};similarity_pairs.append(item)
   if sim>=SEMANTIC_DUPLICATE_LIMIT or text_near:
    # Prefer the manually curated development query over its AI-assisted generated FAQ paraphrase.
    rank=lambda r:(0 if r.get('provenance')=='development_query' else 1 if r.get('provenance')=='reviewed_seed_faq' else 2,r['record_id'])
    keep,drop=(i,j) if rank(base[i])<=rank(base[j]) else (j,i)
    duplicates.add(drop);duplicate_details.append({'excluded_record_id':base[drop]['record_id'],'retained_record_id':base[keep]['record_id'],'cosine_similarity':round(sim,4),'reason':'high-confidence semantic duplicate; automated exclusion, not human review'})
 # Keep each source group within its existing split.
 doc_split={}
 for r in base:
  doc=r['positive_document_id']
  if doc in doc_split and doc_split[doc]!=r['split']:raise ValueError(f'Positive source split conflict: {doc}')
  doc_split[doc]=r['split']
 # Allocate unused non-held-out corpus documents deterministically to train.
 for doc in bydoc:
  if doc in reserved:continue
  doc_split.setdefault(doc,'train')
 if set(doc_split)&reserved:raise ValueError('Reserved test source entered the supervised source map.')
 allpass=encode(model,[c['chunk_text'] for c in chunks]);chunk_vec={c['chunk_id']:allpass[i] for i,c in enumerate(chunks)}
 candidates=[];screened_out=[];positive_audit=[];eligible_source_map=defaultdict(set)
 # Score/select a source-grounded passage for every original candidate before any duplicate exclusions.
 for i,r in enumerate(base):
  doc=r['positive_document_id'];doc_chunks=bydoc[doc]
  eligible=[c for c in chunks if c['document_id'] not in reserved and doc_split.get(c['document_id'])==r['split']]
  q_scores=[cos(qv[i],chunk_vec[c['chunk_id']]) for c in eligible]
  a_scores=[cos(answer_by_index[i],chunk_vec[c['chunk_id']]) for c in eligible] if i in answer_by_index else [None]*len(eligible)
  coverage=[lexical_coverage(answers[i] or r['query'],c['chunk_text']) for c in eligible]
  scores=[positive_score(q_scores[j],a_scores[j],coverage[j]) for j in range(len(eligible))]
  ranking=sorted(range(len(eligible)),key=lambda j:(scores[j],q_scores[j],doc_domain.get(eligible[j]['document_id'])==r['domain']),reverse=True)
  selected_index=ranking[0]
  selection_note='dense_question_answer_and_lexical_ranking_within_nonheldout_split'
  if r['record_id']=='faq:phase3-faq-109:nasa-exoplanets':
   selected_index=next(j for j,c in enumerate(eligible) if c['chunk_id']=='nasa-exoplanets-001');selection_note='source_passage_with_explicit_transit_definition';selected_chunks=[eligible[selected_index]];selected_passage=selected_chunks[0]['chunk_text'];selected_ids=[selected_chunks[0]['chunk_id']]
  elif r['record_id']=='development_query:ear-01:nasa-earth-remote-sensing':
   selected_index=next(j for j,c in enumerate(eligible) if c['chunk_id']=='nasa-earth-remote-sensing-002');selection_note='manual_source_definition_alignment_correction_after_full_passage_inspection';selected_chunks=[eligible[selected_index]];selected_passage=selected_chunks[0]['chunk_text'];selected_ids=[selected_chunks[0]['chunk_id']]
  elif r['record_id']=='development_query:ear-02:nasa-earth-remote-sensing':
   # Use exact source excerpts from adjacent passages so the positive contains both radar and passive/optical distinctions.
   c10=byid['nasa-earth-remote-sensing-010']['chunk_text'];c11=byid['nasa-earth-remote-sensing-011']['chunk_text']
   start10=c10.index('There are two types of remote sensing instruments')
   end10=c10.index('Scientists use a variety of passive remote sensors.',start10)+len('Scientists use a variety of passive remote sensors.')
   start11=c11.index('Active instruments provide their own energy')
   radar_end=c11.index('Distance to the object can be determined since electromagnetic radiation propagates at the speed of light.',start11)+len('Distance to the object can be determined since electromagnetic radiation propagates at the speed of light.')
   excerpt=c10[start10:end10]+'\n\n'+c11[start11:radar_end]
   selected_chunks=[byid['nasa-earth-remote-sensing-010'],byid['nasa-earth-remote-sensing-011']]
   selected_passage=excerpt;selected_ids=[c['chunk_id'] for c in selected_chunks];selection_note='exact_source_excerpts_combined_for_radar_vs_passive_optical_comparison'
  else:
   selected_chunks=[eligible[selected_index]];selected_passage=selected_chunks[0]['chunk_text'];selected_ids=[selected_chunks[0]['chunk_id']]
  selected_q=max(cos(qv[i],chunk_vec[c['chunk_id']]) for c in selected_chunks)
  selected_a=max((cos(answer_by_index[i],chunk_vec[c['chunk_id']]) for c in selected_chunks),default=None) if i in answer_by_index else None
  selected_cov=max(lexical_coverage(answers[i] or r['query'],c['chunk_text']) for c in selected_chunks)
  selected_score=positive_score(selected_q,selected_a,selected_cov)
  related=[{'record_id':p['record_id_a'] if p['record_id_b']==r['record_id'] else p['record_id_b'],'question':p['question_a'] if p['record_id_b']==r['record_id'] else p['question_b'],'cosine_similarity':p['cosine_similarity'],'automated_status':p['automated_status']} for p in similarity_pairs if r['record_id'] in (p['record_id_a'],p['record_id_b'])]
  positive_audit.append({'record_id':r['record_id'],'question':r['query'],'previous_chunk_id':r['positive_chunk_id'],'selected_chunk_ids':selected_ids,'selected_alignment_score':round(selected_score,4),'best_single_source_chunk_id':eligible[ranking[0]]['chunk_id'],'best_single_source_score':round(scores[ranking[0]],4),'question_cosine':round(selected_q,4),'answer_cosine':round(selected_a,4) if selected_a is not None else None,'lexical_coverage':round(selected_cov,4),'selection_method':selection_note,'similar_question_matches':related,'human_review_status':'pending'})
  if r['record_id'] in UNSUPPORTED_OR_MISALIGNED:
   screened_out.append({'record_id':r['record_id'],'question':r['query'],'reason':UNSUPPORTED_OR_MISALIGNED[r['record_id']],'status':'excluded_pending_source_repair','human_review_status':'pending'})
   continue
  if i in duplicates:
   continue
  if doc in reserved:raise ValueError(f'Reserved positive source: {r["record_id"]}')
  split=r['split']; eligible_source_map[split].add(selected_chunks[0]['document_id'])
  row={**r,'positive_chunk_id':'+'.join(selected_ids),'positive_source_chunk_ids':selected_ids,'positive_passage':selected_passage,'positive_source_url':selected_chunks[0]['source_url'],'positive_document_id':selected_chunks[0]['document_id'],'positive_page_number':selected_chunks[0].get('page_number'),'positive_selection_method':selection_note,'positive_alignment_screen':{'score':round(selected_score,4),'question_cosine':round(selected_q,4),'answer_cosine':round(selected_a,4) if selected_a is not None else None,'lexical_coverage':round(selected_cov,4),'status':'automated_screen_only_human_relevance_pending'},'split':split,'source_group':selected_chunks[0]['document_id'],'training_eligible':False,'review_status':'pending','dataset_version':'v3'}
  # Generate negatives only from non-reserved documents assigned to this exact split.
  pool=[]
  for neg in chunks:
   ndoc=neg['document_id']
   if ndoc==selected_chunks[0]['document_id'] or ndoc in reserved or doc_split.get(ndoc)!=split:continue
   qsim=cos(qv[i],chunk_vec[neg['chunk_id']]);asim=cos(answer_by_index[i],chunk_vec[neg['chunk_id']]) if i in answer_by_index else None;cov=lexical_coverage(answers[i] or r['query'],neg['chunk_text']);risk=negative_risk(qsim,asim,cov)
   if risk>=NEGATIVE_RISK_LIMIT:
    screened_out.append({'record_id':r['record_id'],'split':split,'chunk_id':neg['chunk_id'],'document_id':ndoc,'source_group':ndoc,'source_reserved':ndoc in reserved,'question_cosine':round(qsim,4),'answer_cosine':round(asim,4) if asim is not None else None,'lexical_coverage':round(cov,4),'relevance_risk_score':round(risk,4),'reason':'potentially_relevant_false_negative_excluded_from_negative_candidates','human_label':'not_applicable_screened_out_not_human_judged'})
    continue
   same_domain=doc_domain.get(ndoc)==r['domain'];pool.append((same_domain,risk,ndoc,neg,qsim,asim,cov))
  # Prefer safe same-domain distractors, then other split-pure eligible passages; use distinct source groups.
  pool.sort(key=lambda x:(x[0],x[1]),reverse=True);chosen=[];used_docs=set()
  for item in pool:
   _,risk,ndoc,neg,qsim,asim,cov=item
   if ndoc in used_docs:continue
   chosen.append({'chunk_id':neg['chunk_id'],'document_id':ndoc,'source_group':ndoc,'passage':neg['chunk_text'],'source_url':neg['source_url'],'page_number':neg.get('page_number'),'label_status':'candidate_not_verified_as_negative','quality_screen':{'question_cosine':round(qsim,4),'answer_cosine':round(asim,4) if asim is not None else None,'lexical_coverage':round(cov,4),'relevance_risk_score':round(risk,4),'potentially_relevant':False,'method':'offline_local_embedding_and_lexical_screen_only; human_relevance_judgment_pending'}});used_docs.add(ndoc)
   if len(chosen)==2:break
  if len(chosen)<2:
   # Keep the row reviewable, but do not fabricate safe negatives or silently mark it trainable.
   excluded_record={'record_id':r['record_id'],'reason':'fewer_than_two_split_pure_low_risk_negative_candidates','negative_candidates_found':len(chosen),'question':r['query']}
   screened_out.append(excluded_record);continue
  row['negative_candidates']=chosen;row['quality_screen']={'similar_question_matches':related,'positive_alignment_score':round(selected_score,4),'positive_alignment_status':'automated_screen_only_human_review_required','negative_screening_method':'local embedding similarity + lexical coverage; high-risk candidates excluded but remaining candidates still require human review','excluded_potential_false_negative_count_for_record':sum(x.get('record_id')==r['record_id'] for x in screened_out)}
  candidates.append(row)
 # Recheck split purity across every candidate passage that could enter supervised loss.
 source_assignment={}
 for row in candidates:
  for doc in [row['positive_document_id']]+[n['document_id'] for n in row['negative_candidates']]:
   if doc in reserved:raise ValueError(f'Reserved source leaked into v3 supervised data: {row["record_id"]} / {doc}')
   prior=source_assignment.get(doc)
   if prior and prior!=row['split']:raise ValueError(f'Source group crosses train/validation through passage: {doc}: {prior}/{row["split"]}')
   source_assignment[doc]=row['split']
 # Record clusters for all within- and cross-split near-related questions, including excluded duplicates.
 for row in candidates:
  row['quality_screen']['similar_question_matches']=[m for m in row['quality_screen']['similar_question_matches'] if m['record_id'] in {x['record_id'] for x in candidates}]
 # Ensure there is no held-out-query leakage and no unflagged exact/near string duplicates.
 eval_rows=read_jsonl(EVAL/'evaluation_candidates.jsonl');historical=json.loads((DATA/'evaluation/phase5_test_queries.json').read_text())['queries'];held_questions=[r['question'] for r in eval_rows]+[x['question'] for x in historical]
 for row in candidates:
  if any(near_duplicate(row['query'],q) for q in held_questions):raise ValueError(f'Held-out query near-duplicate in training v3: {row["record_id"]}')
 rows_by_split=Counter(r['split'] for r in candidates);negative_count=sum(len(r['negative_candidates']) for r in candidates)
 raw=''.join(json.dumps(r,sort_keys=True,ensure_ascii=False)+'\n' for r in sorted(candidates,key=lambda x:x['record_id'])).encode()
 manifest={'schema_version':1,'dataset_id':'orbitiq-phase8-training-v3','candidate_count':len(candidates),'candidate_jsonl_sha256':hashlib.sha256(raw).hexdigest(),'rows_by_split':dict(rows_by_split),'domain_counts':dict(Counter(r['domain'] for r in candidates)),'provenance_counts':dict(Counter(r['provenance'] for r in candidates)),'positive_source_document_count':len({r['positive_document_id'] for r in candidates}),'passage_source_document_count':len(source_assignment),'used_source_documents_by_split':{split:sorted(doc for doc,assigned in source_assignment.items() if assigned==split) for split in ('train','validation')},'source_group_assignments':dict(sorted(source_assignment.items())),'reserved_heldout_source_documents':sorted(reserved),'reserved_heldout_source_leakage_count':0,'hard_negative_candidates':negative_count,'hard_negative_candidates_per_pair':dict(Counter(len(r['negative_candidates']) for r in candidates)),'hard_negative_risk_threshold':NEGATIVE_RISK_LIMIT,'screened_out_potential_false_negative_or_ineligible_count':len(screened_out),'screened_out_candidates':screened_out,'high_confidence_semantic_duplicate_threshold':SEMANTIC_DUPLICATE_LIMIT,'semantic_duplicate_exclusions':duplicate_details,'potentially_related_question_pair_count':len(similarity_pairs),'potentially_related_question_pairs':similarity_pairs,'positive_alignment_audit':positive_audit,'positive_alignment_low_confidence_count':sum(x['selected_alignment_score']<.40 for x in positive_audit if x['record_id'] not in {d['excluded_record_id'] for d in duplicate_details}),'candidate_data_is_human_verified':False,'human_review_status':'all candidate pairs pending human review; automated screening is not approval','training_gate_passed':False,'training_gate_policy':'At least 20 approved train and 5 approved validation pairs; every loss passage must be in its assigned non-held-out source split, all candidate negatives human judged, and each used row has at least one reviewer-confirmed irrelevant negative.','split_protocol':'Every positive and every candidate negative document belongs to exactly one train or validation source group. Reserved independent-test source documents are prohibited from all supervised positive and negative passages. The training gate independently revalidates this protocol.','excluded_records':bman.get('excluded_records',[])+duplicate_details+[{'record_id':k,'reason':v} for k,v in UNSUPPORTED_OR_MISALIGNED.items()],'excluded_prior_records':bman.get('excluded_records',[]),'excluded_record_count':len(bman.get('excluded_records',[]))+len(duplicate_details)+len(UNSUPPORTED_OR_MISALIGNED),'quality_notes':['Positive selection uses split-constrained dense question/answer similarity plus lexical coverage; it is an automated ranking, not entailment.','ear-01 now selects the source passage containing the explicit remote-sensing definition.','ear-02 uses an exact-source excerpt bundle combining passive-sensor and radar definitions from two adjacent source chunks.','Negative candidates are regenerated from documents assigned to the same split; reserved sources, same-positive-document passages, and high-risk semantic overlaps are excluded.','Potentially related question pairs are retained with review flags unless they exceed the conservative duplicate exclusion threshold.','All review_status values remain pending. No LLM provider was called and no human approval was created.']}
 OUT.mkdir(parents=True,exist_ok=True);(OUT/'training_candidates.jsonl').write_bytes(raw);(OUT/'training_manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
 fields=['record_id','split','domain','query','positive_source_chunk_ids','positive_document_id','positive_source_url','positive_passage','positive_selection_method','positive_alignment_score','scientifically_accurate','positive_answers_question','positive_sufficient_evidence','question_ambiguous','decision','negative_reviews','reviewer_id','comments']
 with (OUT/'training_review_template.csv').open('w',encoding='utf-8-sig',newline='') as f:
  w=csv.DictWriter(f,fieldnames=fields);w.writeheader()
  for row in sorted(candidates,key=lambda x:x['record_id']):w.writerow({'record_id':row['record_id'],'split':row['split'],'domain':row['domain'],'query':row['query'],'positive_source_chunk_ids':json.dumps(row['positive_source_chunk_ids']),'positive_document_id':row['positive_document_id'],'positive_source_url':row['positive_source_url'],'positive_passage':row['positive_passage'],'positive_selection_method':row['positive_selection_method'],'positive_alignment_score':row['positive_alignment_screen']['score'],'decision':'pending','negative_reviews':json.dumps([{'chunk_id':n['chunk_id'],'document_id':n['document_id'],'source_url':n['source_url'],'passage':n['passage'],'is_irrelevant':None} for n in row['negative_candidates']],ensure_ascii=False)})
 report={'schema_version':1,'dataset_id':manifest['dataset_id'],'method':'offline local embedding and lexical screening; no provider calls or human decisions','input_records':len(base),'retained_candidate_records':len(candidates),'excluded_semantic_duplicates':duplicate_details,'positive_passage_audit_for_all_123':positive_audit,'negative_candidate_regeneration':{'reserved_documents':sorted(reserved),'reserved_source_negative_leaks_in_output':0,'output_negative_candidate_count':negative_count,'output_risk_threshold':NEGATIVE_RISK_LIMIT,'screened_out_candidate_count':len(screened_out),'screened_out_candidates':screened_out},'question_similarity_pairs_all_123':similarity_pairs,'human_review_status':'pending'}
 write_json(OUT/'quality_screening_report.json',report)
 print(json.dumps({'dataset_id':manifest['dataset_id'],'candidate_count':manifest['candidate_count'],'rows_by_split':manifest['rows_by_split'],'excluded_semantic_duplicates':duplicate_details,'negative_candidates':negative_count,'negative_risk_candidates_screened_out':len(screened_out),'source_documents_in_passages':manifest['passage_source_document_count'],'source_group_leakage':manifest['reserved_heldout_source_leakage_count'],'low_positive_alignment_screen_count':manifest['positive_alignment_low_confidence_count'],'human_verified':False,'checksum':manifest['candidate_jsonl_sha256']},indent=2))
if __name__=='__main__':main()
