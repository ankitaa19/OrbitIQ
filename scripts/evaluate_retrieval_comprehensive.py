#!/usr/bin/env python3
"""Evaluate sparse, dense, and production RRF retrieval on isolated splits."""
import json,sys,time
from pathlib import Path
from collections import defaultdict
import numpy as np
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'backend'))
from app.retrieval.engine import RetrievalEngine
from app.services.knowledge import load_chunks
from app.retrieval.metrics import metric_values
from app.core.config import get_settings
from collections import defaultdict

def evaluate(engine,queries,split,k_values=(1,3,5,10)):
    output={'split':split,'num_queries':len(queries),'methods':{}}
    for method in ('tfidf','dense','hybrid'):
        aggregate=defaultdict(list); chunk_aggregate=defaultdict(list); per_query=[]; latency=[]
        for q in queries:
            start=time.perf_counter(); results=engine.search(q['question'],max(k_values),method).get(method,{}); latency.append((time.perf_counter()-start)*1000)
            # Source-level judgments: count each document once, retaining its first rank.
            docs=list(dict.fromkeys(row['document_id'] for row in results.get('results',[])))
            expected=set(q.get('expected_document_ids',[])); chunk_rows=results.get('results',[])
            retrieved_chunks=list(dict.fromkeys(item['chunk_id'] for item in chunk_rows))
            relevant_chunks={chunk['chunk_id'] for chunk in engine.chunks if chunk.get('document_id') in expected}
            row={'query_id':q['query_id'],'domain':q.get('domain'),'retrieved_document_ids':docs,'expected_document_ids':sorted(expected),'expected_document_count':len(expected),'retrieved_chunk_ids':retrieved_chunks,'inferred_relevant_chunk_count':len(relevant_chunks),'latency_ms':round(latency[-1],3)}
            for k in k_values:
                values=metric_values(docs,expected,k)
                for metric,value in values.items():
                    key=f'{metric}@{k}' if metric!='mrr' else 'mrr'
                    aggregate[key].append(value)
                    if metric in ('precision','recall','hit','ndcg'): row[f'source_{metric}@{k}']=round(value,6)
                chunk_values=metric_values(retrieved_chunks,relevant_chunks,k)
                for metric,value in chunk_values.items():
                    chunk_key=f'{metric}@{k}' if metric!='mrr' else 'mrr'
                    chunk_aggregate[chunk_key].append(value)
                    if metric in ('precision','recall','hit','ndcg'): row[f'chunk_{metric}@{k}']=round(value,6)
            row['source_mrr']=round(metric_values(docs,expected,max(k_values))['mrr'],6)
            row['chunk_mrr']=round(metric_values(retrieved_chunks,relevant_chunks,max(k_values))['mrr'],6)
            per_query.append(row)
        means={key:round(float(np.mean(values)),6) for key,values in aggregate.items()}
        chunk_means={key:round(float(np.mean(values)),6) for key,values in chunk_aggregate.items()}
        domains={}
        for domain in sorted({row['domain'] for row in per_query if row['domain']}):
            subset=[row for row in per_query if row['domain']==domain]
            metric_fields=[key for key in subset[0] if key.startswith(('source_','chunk_')) or key in ('source_mrr','chunk_mrr')]
            domains[domain]={'num_queries':len(subset),'averages':{key:round(float(np.mean([row[key] for row in subset])),6) for key in metric_fields},'mean_latency_ms':round(float(np.mean([row['latency_ms'] for row in subset])),3),'median_latency_ms':round(float(np.median([row['latency_ms'] for row in subset])),3)}
        output['methods'][method]={'averages':means,'chunk_level_proxy_averages':chunk_means,'chunk_level_label_note':'Chunk relevance is inferred from source-level judgments by marking every indexed chunk from a judged-relevant source as relevant; these are not human chunk judgments.','by_domain':domains,'mean_latency_ms':round(float(np.mean(latency)),3),'median_latency_ms':round(float(np.median(latency)),3),'per_query':per_query}
    return output

def read_split(path): return json.loads(path.read_text(encoding='utf-8'))['queries']
def main():
    settings=get_settings(); chunks=load_chunks(settings.data_dir)
    engine=RetrievalEngine(chunks,settings.embedding_model,settings.data_dir/'indexes',model_revision=settings.embedding_revision)
    e=ROOT/'backend/data/evaluation'
    splits={name:read_split(e/f'phase5_{name}_queries.json') for name in ('development','validation','test')}
    # Held-out test is evaluated once after the methods/configuration are frozen.
    results={'description':'Split-isolated sparse, dense, and production reciprocal-rank fusion evaluation.','k_values':[1,3,5,10],'judgment_unit':'unique source document for source-level scores; inferred chunk relevance proxy also reported','annotation_provenance':'The 50 original expected-source judgments are manually authored project labels; each has exactly one expected source document. The 10 held-out labels were authored for Phase 5 and checked against seed source IDs. None are independent expert annotations.','precision_definition':'hits divided by fixed k; missing results count as nonrelevant','recall_definition':'unique relevant results in top k divided by number of relevant labels','mrr_definition':'reciprocal rank of first relevant result','ndcg_definition':'binary relevance, normalized DCG, bounded [0,1]','method_configuration':'RetrievalEngine.search(method="hybrid") with unweighted chunk-level RRF (k=60), deduplicated at source level for source-level metrics.','split_manifest':json.loads((e/'phase5_evaluation_splits.json').read_text()),'splits':{}}
    for name,queries in splits.items():
        results['splits'][name]=evaluate(engine,queries,name)
        print(name, len(queries), {m:{k:v for k,v in x['averages'].items() if k in ('mrr','hit@5','ndcg@5','precision@5','recall@5')} for m,x in results['splits'][name]['methods'].items()})
    out=e/'retrieval_comprehensive_results.json';out.write_text(json.dumps(results,indent=2,ensure_ascii=False)+'\n')
    print('saved',out)
if __name__=='__main__': main()
