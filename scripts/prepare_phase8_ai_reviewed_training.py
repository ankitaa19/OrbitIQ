#!/usr/bin/env python3
"""Offline AI-assisted semantic screening; outputs recommendations, never human approvals."""
import hashlib,json,sys
from collections import Counter
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT));sys.path.insert(0,str(ROOT/'backend'))
from app.evaluation.dataset_protocol import validate_training_dataset
from scripts.phase8_quality import load_encoder,encode,cos,near_duplicate,write_json
from app.services.knowledge import load_chunks
DATA=ROOT/'backend/data';SRC=DATA/'training/phase8-v3';OUT=DATA/'training/phase8-v3-ai-assisted'
POSITIVE_MIN=.36;NEGATIVE_MAX=.48

def main():
 errors=validate_training_dataset(DATA)
 if errors:raise SystemExit('Base training protocol failed: '+'; '.join(errors))
 source=json.loads((SRC/'training_manifest.json').read_text());rows=[json.loads(x) for x in (SRC/'training_candidates.jsonl').read_text().splitlines()];chunks=load_chunks(DATA);byid={x['chunk_id']:x for x in chunks}
 model,name,revision=load_encoder();qv=encode(model,[r['query'] for r in rows]);pv=encode(model,[r['positive_passage'] for r in rows]);negtexts=[n['passage'] for r in rows for n in r['negative_candidates']];nv=encode(model,negtexts);faq=[]
 for f in ('faqs.json','generated_faqs.json'):faq.extend(json.loads((DATA/'faqs'/f).read_text()))
 fmap={x['faq_id']:x for x in faq};results=[];neg_i=0
 for i,row in enumerate(rows):
  pos=row['positive_alignment_screen']['score'];negative=[]
  for n in row['negative_candidates']:
   c=byid[n['chunk_id']];score=cos(qv[i],nv[neg_i]);neg_i+=1
   valid=(c['document_id']==n['document_id'] and c['chunk_text']==n['passage'] and c['source_url']==n['source_url'])
   negative.append({'chunk_id':n['chunk_id'],'document_id':n['document_id'],'source_url':n['source_url'],'relevance_risk':round(score,4),'metadata_integrity':valid,'recommendation':'retain_as_exploratory_negative_candidate' if score<NEGATIVE_MAX and valid else 'exclude_or_human_inspect','human_judgment':'pending'})
  faqrow=fmap.get(row.get('origin_id'));answer=faqrow.get('answer') if faqrow else None
  passage_chunks=[byid[cid] for cid in row.get('positive_source_chunk_ids',[row['positive_chunk_id']])]
  positive_integrity=all(c['document_id']==row['positive_document_id'] and c['source_url']==row['positive_source_url'] for c in passage_chunks)
  duplicate_matches=row.get('quality_screen',{}).get('similar_question_matches',[])
  eligible=pos>=POSITIVE_MIN and positive_integrity and len(negative)>=1 and all(x['metadata_integrity'] and x['relevance_risk']<NEGATIVE_MAX for x in negative)
  if not positive_integrity:reason='Positive passage source metadata does not match the reviewed corpus.'
  elif pos<POSITIVE_MIN:reason=f'Positive semantic alignment score {pos:.3f} is below the conservative {POSITIVE_MIN:.2f} threshold.'
  elif any(not x['metadata_integrity'] for x in negative):reason='A negative passage failed corpus metadata integrity.'
  elif any(x['relevance_risk']>=NEGATIVE_MAX for x in negative):reason='At least one candidate negative has elevated semantic overlap risk.'
  else:reason='Corpus lineage is intact; positive alignment and both negative-risk screens meet exploratory thresholds. Scientific correctness, sufficiency, and negative irrelevance still need human confirmation.'
  enriched={**row,'ai_assisted_review':{'reviewer_type':'local_model_assisted_automated_screen','model':name,'revision':revision,'review_status':'ai_assisted_recommendation_human_review_pending','question_clarity':'not conclusively judgeable by embedding similarity; pending human review','scientific_accuracy':'not asserted by automated screen; pending human review','positive_passage_answers_question_recommendation':'alignment_screen_pass' if pos>=POSITIVE_MIN else 'alignment_screen_fail','positive_passage_sufficiency':'not determined; pending human review','positive_alignment_score':pos,'positive_source_metadata_integrity':positive_integrity,'source_backed_expected_faq_answer_available':bool(answer),'negative_reviews':negative,'related_question_matches':duplicate_matches,'exploratory_eligible':eligible,'decision':'recommend_for_exploratory_only' if eligible else 'exclude_from_exploratory_until_repaired_or_reviewed','justification':reason,'human_approval':False}}
  results.append(enriched)
 eligible=[x for x in results if x['ai_assisted_review']['exploratory_eligible']]
 counts=Counter((x['split'],x['ai_assisted_review']['decision']) for x in results)
 # High confidence semantic near-duplicates in same split are not both used by training.
 embeddings=encode(model,[x['query'] for x in eligible]);pairs=[];remove=set()
 for i,a in enumerate(eligible):
  for j in range(i+1,len(eligible)):
   b=eligible[j];s=cos(embeddings[i],embeddings[j])
   if s>=.91 or near_duplicate(a['query'],b['query']):
    pairs.append({'record_id_a':a['record_id'],'record_id_b':b['record_id'],'cosine_similarity':round(s,4),'split_a':a['split'],'split_b':b['split'],'status':'related_question_human_review_pending'})
    if s>=.96:remove.add(b['record_id'])
 for x in results:
  if x['record_id'] in remove:x['ai_assisted_review']['exploratory_eligible']=False;x['ai_assisted_review']['decision']='exclude_near_duplicate_from_exploratory';x['ai_assisted_review']['justification']='High similarity to another eligible training question; retained only once pending human review.'
 eligible=[x for x in results if x['ai_assisted_review']['exploratory_eligible']]
 counts_split=Counter(x['split'] for x in eligible)
 if counts_split['train']<20 or counts_split['validation']<5:raise SystemExit(f'AI-assisted exploratory minimum not met: {dict(counts_split)}')
 raw=''.join(json.dumps(x,sort_keys=True,ensure_ascii=False)+'\n' for x in sorted(results,key=lambda x:x['record_id'])).encode();eraw=''.join(json.dumps(x,sort_keys=True,ensure_ascii=False)+'\n' for x in sorted(eligible,key=lambda x:x['record_id'])).encode()
 # Group isolation and reserved-source check are computed only over examples eligible for loss.
 held=json.loads((DATA/'evaluation/phase8-independent-v2/evaluation_manifest.json').read_text());reserved=set(held['source_documents_excluded_from_training']);assign={};
 for r in eligible:
  for doc in [r['positive_document_id'],*[n['document_id'] for n in r['negative_candidates']]]:
   if doc in reserved:raise SystemExit(f'Reserved heldout source in AI training review: {doc}')
   if doc in assign and assign[doc]!=r['split']:raise SystemExit(f'Source group crosses split through a loss passage: {doc}')
   assign[doc]=r['split']
 OUT.mkdir(parents=True,exist_ok=True);(OUT/'training_candidates_ai_reviewed.jsonl').write_bytes(raw);(OUT/'exploratory_training_rows.jsonl').write_bytes(eraw)
 manifest={'schema_version':1,'dataset_id':'orbitiq-phase8-training-v3-ai-assisted-review-v1','source_dataset_id':source['dataset_id'],'source_dataset_sha256':source['candidate_jsonl_sha256'],'reviewed_all_candidates':len(results),'ai_recommended_exploratory_eligible':len(eligible),'ai_screened_out':len(results)-len(eligible),'eligible_rows_by_split':dict(counts_split),'ai_reviewed_jsonl_sha256':hashlib.sha256(raw).hexdigest(),'eligible_training_jsonl_sha256':hashlib.sha256(eraw).hexdigest(),'negative_candidates_in_loss_pool':sum(len(x['negative_candidates']) for x in eligible),'reserved_source_leakage_count':0,'source_group_assignments':dict(sorted(assign.items())),'used_source_documents_by_split':{s:sorted(d for d,v in assign.items() if v==s) for s in ('train','validation')},'review_provenance':{'reviewer_type':'AI-assisted local embedding and deterministic corpus-integrity screening','model':name,'revision':revision,'provider_calls':0,'human_approval':False,'all_human_review_statuses':'pending','limitations':'Embedding alignment is not entailment or scientific verification. Automated review recommends exploratory use only; human release approval remains required.'},'thresholds':{'positive_alignment_min':POSITIVE_MIN,'negative_question_similarity_max':NEGATIVE_MAX,'high_confidence_duplicate':.96},'related_question_pair_count':len(pairs),'related_question_pairs':pairs,'split_protocol':'Every positive and negative passage used in the exploratory loss is non-held-out, corpus-backed, and source-group assigned to only one split. Held-out cases and labels are not loaded by training or validation selection.','exploratory_gate_passed':True,'human_release_gate_passed':False}
 (OUT/'manifest.json').write_text(json.dumps(manifest,indent=2,ensure_ascii=False)+'\n');write_json(OUT/'review_summary.json',{'manifest':manifest,'records':[{'record_id':r['record_id'],'split':r['split'],'decision':r['ai_assisted_review']['decision'],'eligible':r['ai_assisted_review']['exploratory_eligible'],'justification':r['ai_assisted_review']['justification'],'positive_score':r['ai_assisted_review']['positive_alignment_score'],'negative_risks':[n['relevance_risk'] for n in r['ai_assisted_review']['negative_reviews']]} for r in results]})
 print(json.dumps({'dataset_id':manifest['dataset_id'],'reviewed':len(results),'eligible':len(eligible),'eligible_by_split':dict(counts_split),'excluded':len(results)-len(eligible),'negative_loss_candidates':manifest['negative_candidates_in_loss_pool'],'checksum':manifest['eligible_training_jsonl_sha256'],'reserved_leakage':0,'human_approved':False},indent=2))
if __name__=='__main__':main()
