#!/usr/bin/env python3
"""Ablations against the production RetrievalEngine; test split is read once and never tuned."""
import json,sys,time
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'backend'))
from app.retrieval.engine import RetrievalEngine
from app.services.knowledge import load_chunks
from app.core.config import get_settings

def hit(rows,relevant,k): return float(any(r in relevant for r in rows[:k]))
def eval_method(engine,queries,method,candidate_pool,metric_k=None):
    metric_k=metric_k or candidate_pool; values=[];lat=[]
    for q in queries:
        start=time.perf_counter(); rows=engine.search(q['question'],candidate_pool,method).get(method,{}).get('results',[]);lat.append((time.perf_counter()-start)*1000)
        ids=list(dict.fromkeys(r['document_id'] for r in rows)); values.append(hit(ids,set(q.get('expected_document_ids',[])),metric_k))
    return {'hit_at_k':round(float(np.mean(values)),4),'candidate_pool':candidate_pool,'metric_k':metric_k,'latency_mean_ms':round(float(np.mean(lat)),3),'latency_median_ms':round(float(np.median(lat)),3),'queries':len(queries)}
def main():
    settings=get_settings();engine=RetrievalEngine(load_chunks(settings.data_dir),settings.embedding_model,settings.data_dir/'indexes',model_revision=settings.embedding_revision)
    e=ROOT/'backend/data/evaluation';load=lambda n:json.loads((e/f'phase5_{n}_queries.json').read_text())['queries']
    dev,val,test=load('development'),load('validation'),load('test')
    ab={'method_comparison':{'development':{},'validation':{},'test':{}},'top_k_dense':{'development':{},'validation':{},'test':{}},'deduplication_dense':{'development':{},'validation':{},'test':{}},'hybrid_candidate_pool':{'development':{},'validation':{},'test':{}},'test_policy':'Test was evaluated after method selection, not used to tune RRF or top-k.'}
    for split,queries in [('development',dev),('validation',val),('test',test)]:
        for method in ('tfidf','dense','hybrid'): ab['method_comparison'][split][method]=eval_method(engine,queries,method,10,5)
        for pool in (5,10,20,50): ab['hybrid_candidate_pool'][split][str(pool)]=eval_method(engine,queries,'hybrid',pool,5)

        for k in (1,3,5,10,20): ab['top_k_dense'][split][str(k)]=eval_method(engine,queries,'dense',k)
        with_dedup=[];without=[]
        for q in queries:
            rows=engine.search(q['question'],10,'dense')['dense']['results'];ids=[r['document_id'] for r in rows];dedup=list(dict.fromkeys(ids));expected=set(q.get('expected_document_ids',[]))
            with_dedup.append(hit(dedup,expected,10));without.append(hit(ids,expected,10))
        ab['deduplication_dense'][split]={'with_document_dedup_hit_at_10':round(float(np.mean(with_dedup)),4),'without_document_dedup_hit_at_10':round(float(np.mean(without)),4)}
    payload={'description':'Production-engine retrieval ablations evaluated on isolated dev, validation, and held-out test splits.','method_comparison_candidate_pool':10,'hybrid_candidate_pool_definition':'Top-k candidate chunks from each ranker are fused; Hit@5 is evaluated on the first five fused source documents. The method comparison uses pool 10 to match comprehensive evaluation.','ablations':ab}
    (e/'retrieval_ablation_results.json').write_text(json.dumps(payload,indent=2,ensure_ascii=False)+'\n')
    print(json.dumps({k:v.get('test') for k,v in ab.items() if isinstance(v,dict)},indent=2))
if __name__=='__main__':main()
