"""Run fixed prompt cases; quality scoring is left to a documented human rubric."""
import argparse,asyncio,json,sys,time,hashlib,datetime
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'backend'))
from app.core.config import get_settings
from app.services.knowledge import load_chunks
from app.retrieval.engine import RetrievalEngine
from app.rag.service import make_prompt,answer_with_metadata,requires_live_satellite_data,configured_context_char_budget
from app.prompts.templates import STRATEGIES
from app.services.llm import provider_available

def persist(out_file,result):
    tmp=out_file.with_suffix('.tmp')
    tmp.write_text(json.dumps(result,indent=2,ensure_ascii=False))
    tmp.replace(out_file)

def completed_case_matches(previous,row,provider,model):
    return bool(previous and previous.get('status') in ('generated','safety_abstention','evidence_abstention')
                and previous.get('prompt_hash')==row.get('prompt_hash')
                and previous.get('provider')==provider and previous.get('model')==model
                and previous.get('evidence_hash')==row.get('evidence_hash'))

def _seconds(value):
    if not value: return 0.0
    value=str(value).strip().lower()
    try:
        if value.endswith('ms'): return float(value[:-2])/1000
        if value.endswith('s'): return float(value[:-1])
        if value.endswith('m'): return float(value[:-1])*60
        return float(value)
    except ValueError: return 0.0

def quota_pacing_seconds(quota,usage,base_delay):
    """Use observed TPM headers and token usage to maintain a conservative budget."""
    quota=quota or {};usage=usage or {}
    try: limit=int(quota.get('x-ratelimit-limit-tokens',0))
    except (TypeError,ValueError): limit=0
    tokens=usage.get('total_tokens') or ((usage.get('input_tokens') or 0)+(usage.get('output_tokens') or 0))
    delay=float(base_delay)
    if limit and tokens: delay=max(delay,60*float(tokens)/(limit*0.70))
    try: remaining=int(quota.get('x-ratelimit-remaining-tokens',-1))
    except (TypeError,ValueError): remaining=-1
    if tokens and remaining>=0 and remaining < tokens*1.25:
        delay=max(delay,_seconds(quota.get('x-ratelimit-reset-tokens'))+1)
    return min(delay,3600)

async def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--output',help='Provider-specific result JSON path (relative to evaluation data or absolute).')
    parser.add_argument('--delay-seconds',type=float,default=20.0)
    parser.add_argument('--provider-usage-confirmed-free',action='store_true',help='Enable live generation only after confirming the account will not incur paid usage.')
    parser.add_argument('--prepare-only',action='store_true',help='Freeze all cases and evidence without calling an LLM provider.')
    args=parser.parse_args()
    settings=get_settings();data=settings.data_dir
    cases=json.loads((data/'evaluation/prompt_questions.json').read_text())
    engine=RetrievalEngine(load_chunks(data),settings.embedding_model,data/'indexes',model_revision=settings.embedding_revision)
    if args.output:
        out_file=Path(args.output)
        if not out_file.is_absolute(): out_file=data/'evaluation'/out_file
    else:
        out_file=data/'evaluation'/f'prompt_experiments-{settings.llm_provider}.json'
    saved=json.loads(out_file.read_text()) if out_file.exists() else {}
    existing={(row['case_id'],row['strategy']):row for row in saved.get('experiments',[]) if row.get('status') in ('generated','safety_abstention','evidence_abstention')}
    rows=[];halt_category=None
    for case in cases:
        retrieved=engine.search(case['question'],5,'dense')['dense']['results']
        for strategy in STRATEGIES:
            prompt=make_prompt(case['question'],retrieved,'standard',strategy,configured_context_char_budget(settings))
            row={'experiment_id':f"{case['id']}:{strategy}",'case_id':case['id'],'question':case['question'],'question_category':case['category'],'strategy':strategy,'prompt':prompt,'prompt_hash':hashlib.sha256(prompt.encode()).hexdigest(),'provider':settings.llm_provider,'model':settings.llm_model,'parameters':{'temperature':0.2},'source_chunk_ids':[x['chunk_id'] for x in retrieved],'evidence_hash':hashlib.sha256(json.dumps(retrieved,sort_keys=True).encode()).hexdigest(),'dataset_version':'orbitiq-194-chunks-v1','answer':None,'citations':[],'latency_ms':None,'input_tokens':None,'output_tokens':None,'timestamp':datetime.datetime.now(datetime.timezone.utc).isoformat()}
            previous=existing.get((case['id'],strategy))
            if completed_case_matches(previous,row,settings.llm_provider,settings.llm_model):
                rows.append(previous);persist(out_file,build_result(cases,rows,settings));continue
            if case.get('expected_abstention') and requires_live_satellite_data(case['question']):
                row.update(answer='OrbitIQ does not provide live satellite tracking or telemetry.',abstained=True,latency_ms=0,status='safety_abstention',request_count=0,retry_attempts=0)
                rows.append(row);persist(out_file,build_result(cases,rows,settings));continue
            if not retrieved or retrieved[0].get('score',0)<settings.retrieval_threshold:
                row.update(answer="I don't have enough relevant evidence in the current knowledge base to answer that reliably.",abstained=True,latency_ms=0,status='evidence_abstention',request_count=0,retry_attempts=0)
                rows.append(row);persist(out_file,build_result(cases,rows,settings));continue
            if halt_category:
                row.update(status='not_attempted_quota_stop',error_category=halt_category,request_count=0,retry_attempts=0)
                rows.append(row);persist(out_file,build_result(cases,rows,settings));continue
            if args.prepare_only or not args.provider_usage_confirmed_free:
                row.update(status='not_attempted_billing_status_unverified',error_category='billing_status_unverified',request_count=0,retry_attempts=0)
                rows.append(row);persist(out_file,build_result(cases,rows,settings));continue
            if provider_available(settings):
                start=time.perf_counter()
                try:
                    generated=await answer_with_metadata(case['question'],retrieved,'standard',strategy,settings)
                    row['answer'],row['abstained']=generated['answer'],generated['abstained']
                    row['provider'],row['model']=generated['provider'],generated['model']
                    row['usage']=generated['usage'];row['latency_ms']=generated['latency_ms'];row['status']='generated'
                    row['retry_attempts']=generated.get('retry_attempts',0);row['request_count']=1+row['retry_attempts'];row['quota']=generated.get('quota')
                    import re
                    row['citation_validation']=generated['citation_validation']
                    row['citations']=(generated['citation_validation'] or {}).get('ids',re.findall(r'\[([^\]]+)\]',row['answer']))
                    row['input_tokens']=(generated['usage'] or {}).get('input_tokens')
                    row['output_tokens']=(generated['usage'] or {}).get('output_tokens')
                    row['valid_citation_ids']=(generated['citation_validation'] or {}).get('valid_ids',[])
                    row['invalid_citation_ids']=(generated['citation_validation'] or {}).get('invalid_ids',[])
                    try:
                        if int((row.get('quota') or {}).get('x-ratelimit-remaining-requests',1))<=0:
                            halt_category='quota_exhausted'
                    except (TypeError,ValueError): pass
                except Exception as exc:
                    row['status']='provider_error';row['error_category']=getattr(exc,'category',type(exc).__name__)
                    if row['error_category'] in ('account_entitlement','rate_limit','quota_exhausted'):
                        halt_category=row['error_category']
                    row['retry_attempts']=getattr(exc,'retry_attempts',0);row['request_count']=row['retry_attempts']+1
            else: row['status']='provider_unavailable';row['error_category']='configuration'
            rows.append(row)
            result=build_result(cases,rows,settings)
            persist(out_file,result)
            if row['status']=='generated' and args.delay_seconds>0:
                await asyncio.sleep(quota_pacing_seconds(row.get('quota'),row.get('usage'),args.delay_seconds))
    result=build_result(cases,rows,settings)
    persist(out_file,result)
    print(json.dumps({k:v for k,v in result.items() if k!='experiments'},indent=2))

def build_result(cases,rows,settings):
    halt=next((row.get('error_category') for row in rows if row.get('error_category') in ('account_entitlement','rate_limit','quota_exhausted')),None)
    if halt is None and any(x.get('status')=='not_attempted_billing_status_unverified' for x in rows): halt='billing_status_unverified'
    generated=sum(x['status']=='generated' for x in rows)
    retries=sum(x.get('retry_attempts',0) for x in rows)
    complete=len(rows)==len(cases)*len(STRATEGIES) and all(x['status'] in ('generated','safety_abstention','evidence_abstention') for x in rows)
    status='completed' if complete else 'prepared_pending_billing_confirmation' if halt=='billing_status_unverified' else 'blocked_provider_access' if halt in ('account_entitlement','quota_exhausted') else 'incomplete_with_errors'
    return {'status':status,'provider':settings.llm_provider,'model':settings.llm_model,'case_count':len(cases),'strategy_count':len(STRATEGIES),'planned_cases':len(cases)*len(STRATEGIES),'completed_cases':sum(x['status'] in ('generated','safety_abstention','evidence_abstention') for x in rows),'actual_provider_calls':sum(x.get('request_count',0) for x in rows),'successful_generations':generated,'retry_attempts':retries,'deterministic_abstentions':sum(x['status']=='safety_abstention' for x in rows),'insufficient_evidence_abstentions':sum(x['status']=='evidence_abstention' for x in rows),'failed_cases':sum(x['status'] in ('provider_error','provider_unavailable') for x in rows),'not_attempted_cases':sum(str(x['status']).startswith('not_attempted') for x in rows),'stop_reason':halt,'quality_scores':None,'quality_note':'Relevance, faithfulness, citations, completeness, unsupported claims, and abstention require human review using docs/prompt-human-review-'+settings.llm_provider+'.csv; no scores are fabricated.','experiments':rows}

if __name__=='__main__': asyncio.run(main())
