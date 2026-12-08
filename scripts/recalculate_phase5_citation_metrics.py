#!/usr/bin/env python3
"""Recalculate historical Phase 4 citation identifier metrics using the production parser."""
import json
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'backend'))
from app.rag.service import extract_citation_ids, normalize_citation_id

eval_dir=ROOT/'backend/data/evaluation'
source=eval_dir/'prompt_experiments-groq.json'
data=json.loads(source.read_text(encoding='utf-8'))
rows=data.get('experiments',[])
counts={'valid':0,'invalid':0,'latex_blocks_removed_from_detection':0,'answer_has_math_delimiters':0}
per_strategy={}
for row in rows:
    if row.get('status')!='generated': continue
    answer=row.get('answer') or ''
    allowed=set(row.get('source_chunk_ids') or [])
    ids=extract_citation_ids(answer,allowed)
    valid=[cid for cid in ids if normalize_citation_id(cid) in allowed]
    invalid=[cid for cid in ids if normalize_citation_id(cid) not in allowed]
    counts['valid']+=len(valid); counts['invalid']+=len(invalid)
    group=per_strategy.setdefault(row.get('strategy','unknown'),{'records':0,'citation_ids':{'valid':0,'invalid':0}})
    group['records']+=1;group['citation_ids']['valid']+=len(valid);group['citation_ids']['invalid']+=len(invalid)
    if any(token in answer for token in (r'\[',r'\(', '$')):
        counts['answer_has_math_delimiters']+=1
result={'source_artifact':source.name,'source_sha256':__import__('hashlib').sha256(source.read_bytes()).hexdigest(),'source_preserved':True,'parser':'app.rag.service.extract_citation_ids','records_total':len(rows),'records_recalculated':sum(r.get('status')=='generated' for r in rows),'provider':data.get('provider'),'model':data.get('model'),'actual_provider_calls':data.get('actual_provider_calls'),'citation_ids':{'valid':counts['valid'],'invalid':counts['invalid'],'total':counts['valid']+counts['invalid'],'valid_rate':round(counts['valid']/(counts['valid']+counts['invalid']),4) if counts['valid']+counts['invalid'] else None,'invalid_rate':round(counts['invalid']/(counts['valid']+counts['invalid']),4) if counts['valid']+counts['invalid'] else None},'records_with_math_delimiters':counts['answer_has_math_delimiters'],'by_strategy':per_strategy,'interpretation':'Identifier validity only; this does not establish factual claim support. Original Phase 4 artifact was not modified.'}
out=eval_dir/'phase5_citation_metrics.json';out.write_text(json.dumps(result,indent=2,ensure_ascii=False)+'\n')
print(json.dumps(result,indent=2))
