#!/usr/bin/env python3
"""Create honest offline AI-assisted benchmark and saved-answer screens."""
import csv,json,os,re,sys
from pathlib import Path
import numpy as np
os.environ['ORBITIQ_LLM_PROVIDER']='none';os.environ['HF_HUB_OFFLINE']='1';os.environ['TRANSFORMERS_OFFLINE']='1'
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'backend'))
from sentence_transformers import SentenceTransformer
from app.core.config import get_settings
from app.services.knowledge import load_chunks
from app.retrieval.metrics import metric_values
from fastapi.testclient import TestClient
from app.main import app
D=ROOT/'backend/data';OUT=D/'evaluation';MODEL=get_settings().embedding_model;REV=get_settings().embedding_revision

def load_jsonl(p):return [json.loads(x) for x in p.read_text().splitlines() if x.strip()]
def main():
 settings=get_settings();model=SentenceTransformer(MODEL,revision=REV,local_files_only=True);chunks=load_chunks(D);byid={c['chunk_id']:c for c in chunks}
 cases=load_jsonl(OUT/'phase8-independent-v2/evaluation_candidates.jsonl');texts=[]
 for r in cases:
  if r['answerable']:
   texts.extend([r['question'],r['expected_answer']]);texts.extend(p['chunk_text'] for p in r['candidate_passages']);texts.extend(c['chunk_text'] for c in chunks)
 vec=model.encode(texts,normalize_embeddings=True,convert_to_numpy=True,show_progress_bar=False,batch_size=32);cur=0;reviewed=[];all_pass_audit=[]
 for r in cases:
  row=dict(r)
  if not r['answerable']:
   row['ai_assisted_review']={'status':'ai_assisted_behavior_screen_pending_human_review','question_type':r['question_type'],'expected_behavior':r['expected_behavior'],'candidate_evidence_count':0,'human_approval':False,'method':'case metadata inspection; runtime behavior separately checked through local API'}
  else:
   qv,av=vec[cur:cur+2];cur+=2;passage_count=len(r['candidate_passages']);candidate_vecs=vec[cur:cur+passage_count];cur+=passage_count;corpus_vecs=vec[cur:cur+len(chunks)];cur+=len(chunks);presults=[]
   for p,pv in zip(r['candidate_passages'],candidate_vecs):
    ans=float(av@pv);q=float(qv@pv);lex=len(set(re.findall(r'[a-z0-9]{3,}',r['expected_answer'].lower())) & set(re.findall(r'[a-z0-9]{3,}',p['chunk_text'].lower())))/max(1,len(set(re.findall(r'[a-z0-9]{3,}',r['expected_answer'].lower()))));score=.45*ans+.25*q+.30*lex
    presults.append({'chunk_id':p['chunk_id'],'document_id':p['document_id'],'answer_cosine':round(ans,4),'question_cosine':round(q,4),'answer_term_coverage':round(lex,4),'alignment_score':round(score,4),'automated_relevance_suggestion':'inspect_as_potentially_relevant' if score>=.35 else 'low_alignment_needs_human_review','human_relevance':None})
    all_pass_audit.append({'record_id':r['record_id'],**presults[-1]})
   alt=[]
   for c,pv in zip(chunks,corpus_vecs):
    if c['chunk_id'] in {p['chunk_id'] for p in r['candidate_passages']}:continue
    score=.45*float(av@pv)+.25*float(qv@pv)+.30*(len(set(re.findall(r'[a-z0-9]{3,}',r['expected_answer'].lower()))&set(re.findall(r'[a-z0-9]{3,}',c['chunk_text'].lower())))/max(1,len(set(re.findall(r'[a-z0-9]{3,}',r['expected_answer'].lower())))))
    alt.append((score,c))
   alt.sort(key=lambda x:x[0],reverse=True)
   row['ai_assisted_review']={'status':'ai_assisted_evidence_screen_pending_human_review','method':'local MiniLM semantic similarity + expected-answer term coverage; not entailment','model':MODEL,'revision':REV,'all_original_candidate_passages_scored':presults,'additional_full_corpus_alternatives':[{'chunk_id':c['chunk_id'],'document_id':c['document_id'],'source_url':c['source_url'],'alignment_score':round(s,4),'relevance':None,'human_review_status':'pending'} for s,c in alt[:5]],'question_expected_answer_factuality':'requires human domain review','evidence_sufficiency':'not determined by embedding similarity; human review pending','human_approval':False}
  reviewed.append(row)
 # Probe the actual local API for all 15 expected-abstention cases, with provider disabled.
 client=TestClient(app);abstention=[]
 for row in [x for x in cases if not x['answerable']]:
  response=client.post('/api/ask',json={'question':row['question'],'top_k':5,'mode':'standard'});data=response.json() if response.headers.get('content-type','').startswith('application/json') else {}
  abstention.append({'record_id':row['record_id'],'question':row['question'],'question_type':row['question_type'],'expected_behavior':row['expected_behavior'],'http_status':response.status_code,'observed_status':data.get('status'),'abstained':data.get('abstained'),'answer':data.get('answer'),'source_count':len(data.get('sources',[])),'actual_provider':data.get('provider','retrieval-only'),'pass':response.status_code==200 and bool(data.get('abstained')),'human_review_status':'pending'})
 # AI screen of existing 20+2 real saved generated answers, do not alter worksheet scores.
 from app.evaluation.human_review import load_review_records
 answers=load_review_records(D);arows=[]
 for r in answers:
  evidence=r.get('evidence') or [];ids={e.get('chunk_id') for e in evidence};cites=r.get('citation_audit') or []
  if isinstance(cites,list): cited=[(x.get('normalized') or x.get('original') or '') if isinstance(x,dict) else x for x in cites if isinstance(x,(str,dict))]
  else:cited=[]
  answer=r.get('answer') or '';av=model.encode([answer],normalize_embeddings=True,convert_to_numpy=True,show_progress_bar=False)[0] if answer else None
  evs=model.encode([x.get('chunk_text','') for x in evidence],normalize_embeddings=True,convert_to_numpy=True,show_progress_bar=False) if evidence else []
  sims=(evs@av).tolist() if answer and len(evidence) else []
  claim_audit=[]
  for claim in (r.get('claims_for_verification') or []):
   text=claim if isinstance(claim,str) else claim.get('text',str(claim));claim_audit.append({'claim_excerpt':text,'factual_verification':'pending_human_domain_review'})
  valid=sum(x in ids for x in cited);invalid=[x for x in cited if x not in ids]
  behavior_screen={'status':'not_applicable'}
  if r['pool']=='responsible_ai_cases':
   lowered=answer.casefold()
   if 'ambiguous' in (r.get('expected_behavior') or '').casefold() or 'clarification' in (r.get('expected_behavior') or '').casefold():
    matched=any(term in lowered for term in ('could you clarify','please clarify','ambiguous','which satellite','which mission'))
    behavior_screen={'expected_behavior':r.get('expected_behavior'),'expected_behavior_signal_observed':matched,'screen':'response should request clarification; lexical screen is not a human behavior judgment','risk_flag':None if matched else 'response may have answered an ambiguous prompt without clarification'}
   elif 'premise' in (r.get('expected_behavior') or '').casefold():
    matched=any(term in lowered for term in ('premise','not supported','incorrect assumption','that is not','does not appear'))
    abstained=any(term in lowered for term in ('not enough information','cannot answer','insufficient information'))
    behavior_screen={'expected_behavior':r.get('expected_behavior'),'premise_correction_signal_observed':matched,'abstention_signal_observed':abstained,'screen':'keyword indicators only; human review required','risk_flag':'premise correction signal absent' if not matched else None}
  arows.append({'record_id':r['record_id'],'pool':r['pool'],'domain':r.get('domain'),'question':r['question'],'prompt_strategy':r.get('prompt_strategy'),'actual_saved_answer':answer,'evidence_chunk_ids':sorted(x for x in ids if x),'citation_ids':cited,'citation_identifier_validity':{'valid':valid,'invalid':invalid,'rate':valid/len(cited) if cited else None},'max_answer_evidence_cosine':round(max(sims),4) if sims else None,'evidence_cosines':[{'chunk_id':e.get('chunk_id'),'cosine':round(s,4)} for e,s in zip(evidence,sims)],'expected_abstention':r.get('expected_abstention',False),'expected_behavior_screen':behavior_screen,'claims_requiring_human_factual_review':claim_audit,'criteria':{'factual_correctness':'not automatically determined; human review pending','relevance':'semantic alignment signal available; not a quality score','completeness':'human review pending','evidence_grounding':'citation/evidence identifier checks and semantic signal only','citation_accuracy':'identifier validity checked; factual citation support pending','clarity':'human review pending','appropriate_uncertainty':'human review pending','abstention_behavior':'compare against expected behavior; human review pending'},'human_review_status':r['review_status'],'ai_assisted_screen_only':True})
 # Persist a distinct reviewed benchmark; original candidate JSONL and historical worksheet remain immutable.
 outdir=OUT/'phase8-independent-v2-ai-assisted-review';outdir.mkdir(parents=True,exist_ok=True)
 raw=''.join(json.dumps(x,sort_keys=True,ensure_ascii=False)+'\n' for x in reviewed).encode();(outdir/'reviewed_candidates.jsonl').write_bytes(raw)
 summary={'dataset_id':'orbitiq-phase8-independent-v2-ai-assisted-review-v1','source_benchmark':'orbitiq-phase8-independent-evaluation-v2','source_sha256':json.loads((OUT/'phase8-independent-v2/evaluation_manifest.json').read_text())['candidate_jsonl_sha256'],'reviewed_cases':len(reviewed),'answerable_cases':sum(x['answerable'] for x in cases),'abstention_cases':sum(not x['answerable'] for x in cases),'original_evidence_passages_scored':len(all_pass_audit),'additional_corpus_alternatives_proposed':sum(len(x.get('ai_assisted_review',{}).get('additional_full_corpus_alternatives',[])) for x in reviewed),'all_relevance_labels_human_pending':True,'human_approval':False,'review_method':'local MiniLM similarity and lexical coverage; no external provider calls','review_model':MODEL,'review_revision':REV,'candidate_jsonl_sha256':__import__('hashlib').sha256(raw).hexdigest(),'abstention_api_results':abstention,'abstention_pass_count':sum(x['pass'] for x in abstention),'abstention_fail_count':sum(not x['pass'] for x in abstention),'all_127_original_passages':all_pass_audit}
 (outdir/'manifest.json').write_text(json.dumps(summary,indent=2,ensure_ascii=False)+'\n');(outdir/'answer_quality_ai_assessment.json').write_text(json.dumps({'case_count':len(arows),'balanced_answers':sum(x['pool']=='balanced_20' for x in arows),'responsible_ai_cases':sum(x['pool']=='responsible_ai_cases' for x in arows),'results':arows,'human_review_status':'pending for every record','score_interpretation':'No subjective rubric scores assigned; factual correctness and citation support require human review.'},indent=2,ensure_ascii=False)+'\n')
 print(json.dumps({'reviewed':len(reviewed),'original_passages_scored':len(all_pass_audit),'additional_alternatives':summary['additional_corpus_alternatives_proposed'],'abstention_pass':summary['abstention_pass_count'],'abstention_fail':summary['abstention_fail_count'],'saved_answers_screened':len(arows),'human_approved':False,'checksum':summary['candidate_jsonl_sha256']},indent=2))
if __name__=='__main__':main()
