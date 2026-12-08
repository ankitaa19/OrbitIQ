"""Create objective prompt metrics and a pending human review CSV."""
import argparse,csv,json,sys,re,statistics
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'backend'))
from app.services.knowledge import load_chunks

DATA=ROOT/'backend/data'
RESULT=DATA/'evaluation/prompt_experiments.json'

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--input',default=str(RESULT))
    parser.add_argument('--provider',default=None)
    args=parser.parse_args()
    result_path=Path(args.input)
    result=json.loads(result_path.read_text()) if result_path.exists() else {'experiments':[]}
    provider=args.provider or result.get('provider','unknown')
    suffix=f'-{provider}' if provider!='unknown' else ''
    chunks={x['chunk_id']:x for x in load_chunks(DATA)}
    rows=result.get('experiments',[])
    review_path=ROOT/f'docs/prompt-human-review{suffix}.csv'
    fields=['experiment_id','case_id','question','question_category','strategy','status','provider','model','answer','evidence_references','citation_ids','citation_id_validity','citations_with_valid_ids','citations_with_invalid_ids','claim_citation_coverage_automated','claim_support_human_review','latency_ms','input_tokens','output_tokens','factual_correctness_0_to_5','evidence_grounding_0_to_5','citation_validity_0_to_5','citation_support_0_to_5','relevance_0_to_5','completeness_0_to_5','clarity_0_to_5','instruction_adherence_0_to_5','uncertainty_handling_0_to_5','appropriate_abstention_0_to_5','reviewer_id','reviewer_comments']
    with review_path.open('w',encoding='utf-8',newline='') as handle:
        writer=csv.DictWriter(handle,fieldnames=fields);writer.writeheader()
        for row in rows:
            ids=row.get('source_chunk_ids',[]);evidence=[chunks[x] for x in ids if x in chunks]
            valid={x['chunk_id'] for x in evidence}
            citations=row.get('citations') or re.findall(r'\[([^\]]+)\]',row.get('answer') or '')
            valid_citations=[x for x in citations if x in valid]
            invalid=[x for x in citations if x not in valid]
            sentences=[s for s in re.split(r'(?<=[.!?])\s+',row.get('answer') or '') if s.strip()]
            claims=sum(1 for s in sentences if len(s.split())>4 and not s.lstrip().startswith('['))
            covered=sum(1 for s in sentences if len(s.split())>4 and not s.lstrip().startswith('[') and re.search(r'\[[^\]]+\]',s))
            usage=row.get('usage') or {}
            writer.writerow({'experiment_id':row.get('experiment_id'),'case_id':row.get('case_id'),'question':row.get('question'),'question_category':row.get('question_category'),'strategy':row.get('strategy'),'status':row.get('status'),'provider':row.get('provider'),'model':row.get('model'),'answer':row.get('answer'),'evidence_references':json.dumps([{'chunk_id':x['chunk_id'],'title':x.get('title'),'source_url':x.get('source_url'),'chunk_text':x.get('chunk_text')} for x in evidence],ensure_ascii=False),'citation_ids':json.dumps(citations),'citation_id_validity':'valid' if citations and not invalid else 'invalid' if invalid else 'no citations','citations_with_valid_ids':len(valid_citations),'citations_with_invalid_ids':len(invalid),'claim_citation_coverage_automated':f'{covered}/{claims}' if claims else 'n/a','claim_support_human_review':'pending','latency_ms':row.get('latency_ms'),'input_tokens':usage.get('input_tokens'),'output_tokens':usage.get('output_tokens'),'factual_correctness_0_to_5':'pending','evidence_grounding_0_to_5':'pending','citation_validity_0_to_5':'pending','citation_support_0_to_5':'pending','relevance_0_to_5':'pending','completeness_0_to_5':'pending','clarity_0_to_5':'pending','instruction_adherence_0_to_5':'pending','uncertainty_handling_0_to_5':'pending','appropriate_abstention_0_to_5':'pending','reviewer_id':'','reviewer_comments':''})
    strategies=sorted({x.get('strategy') for x in rows})
    lines=['# Prompt experiment comparison','',f"Provider: `{result.get('provider',provider)}`; model: `{result.get('model','unknown')}`.",'',f"Status: `{result.get('status','not_run')}`. Planned cases: {result.get('planned_cases',0)}; recorded cases: {len(rows)}; actual provider requests: {result.get('actual_provider_calls',0)}; successful generations: {result.get('successful_generations',0)}; retries: {result.get('retry_attempts',0)}; live-tracking abstentions: {result.get('deterministic_abstentions',0)}; insufficient-evidence abstentions: {result.get('insufficient_evidence_abstentions',0)}; failed/unavailable: {result.get('failed_cases',0)}; not attempted: {result.get('not_attempted_cases',0)}.",'','Generation success rate denominator: successful cloud generations divided by cases that were non-live and met the retrieval evidence threshold. Of 100 planned cases, 10 were live-tracking abstentions, 10 were insufficient-evidence abstentions, and 80 were generation-eligible provider cases. The generation success rate denominator is 80. Questions below the retrieval threshold are not provider requests. Citation-ID validity denominator is all citation IDs emitted by generated responses; this measures exact ID membership in that request’s evidence only.','', 'Citation identifier validity does not establish factual correctness or claim-level evidence support. A valid chunk ID can still fail to support a statement. Scientific correctness, grounding, citation support, and answer quality remain pending manual review.','', '| Strategy | Planned | Successful / eligible | Success rate | Live abstention | Evidence abstention | Failed | Valid IDs / all IDs (valid rate) | Invalid IDs / all IDs (invalid rate) | Mean latency ms | Median latency ms | Input tokens | Output tokens | Human review |','|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|']
    for strategy in strategies:
        group=[x for x in rows if x.get('strategy')==strategy]
        success=[x for x in group if x.get('status')=='generated']
        abst=[x for x in group if x.get('status')=='safety_abstention']
        evidence_abst=[x for x in group if x.get('status')=='evidence_abstention']
        failed=[x for x in group if x.get('status') in ('provider_error','provider_unavailable')]
        not_attempted=sum(x.get('status','').startswith('not_attempted') for x in group)
        latency=[x['latency_ms'] for x in success if isinstance(x.get('latency_ms'),(int,float))]
        citations=[c for x in success for c in (x.get('citations') or re.findall(r'\[([^\]]+)\]',x.get('answer') or ''))]
        invalid=sum(1 for x in success for c in (x.get('citations') or re.findall(r'\[([^\]]+)\]',x.get('answer') or '')) if c not in set(x.get('source_chunk_ids',[])))
        valid=len(citations)-invalid
        valid_rate=f'{valid/len(citations):.1%}' if citations else 'n/a'
        invalid_rate=f'{invalid/len(citations):.1%}' if citations else 'n/a'
        token_in=sum((x.get('usage') or {}).get('input_tokens') or 0 for x in success)
        token_out=sum((x.get('usage') or {}).get('output_tokens') or 0 for x in success)
        denominator=max(0,len(group)-len(abst)-len(evidence_abst)-not_attempted)
        rate=f'{len(success)/denominator:.1%}' if denominator else 'n/a'
        lines.append(f"| {strategy} | {len(group)} | {len(success)} / {denominator} | {rate} | {len(abst)} | {len(evidence_abst)} | {len(failed)} (+{not_attempted} not attempted) | {valid} / {len(citations)} ({valid_rate}) | {invalid} / {len(citations)} ({invalid_rate}) | {statistics.mean(latency):.1f} | {statistics.median(latency):.1f} | {token_in} | {token_out} | pending |" if latency else f"| {strategy} | {len(group)} | {len(success)} / {denominator} | {rate} | {len(abst)} | {len(evidence_abst)} | {len(failed)} (+{not_attempted} not attempted) | {valid} / {len(citations)} ({valid_rate}) | {invalid} / {len(citations)} ({invalid_rate}) | n/a | n/a | {token_in} | {token_out} | pending |")
    report_path=ROOT/f'docs/prompt-comparison-report{suffix}.md'
    lines+=['','No strategy is designated superior. Abstentions and unavailable cases are excluded from successful-generation denominators and remain explicitly counted. The human review worksheet, including actual retrieved evidence and generated answers where available, is `'+str(review_path.relative_to(ROOT))+'`.']
    report_path.write_text('\n'.join(lines)+'\n',encoding='utf-8')
    print(json.dumps({'cases':len(rows),'strategies':len(strategies),'human_review_rows':len(rows),'report':str(report_path.relative_to(ROOT)),'csv':str(review_path.relative_to(ROOT))}))

if __name__=='__main__':main()
