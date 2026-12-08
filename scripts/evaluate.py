import json,sys,time,statistics,math
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'backend'))
from app.retrieval.engine import RetrievalEngine
from app.services.knowledge import load_chunks
from app.core.config import get_settings

DATA=ROOT/'backend/data'
chunks=load_chunks(DATA)
payload=json.loads((DATA/'evaluation/queries.json').read_text())
for split,queries in payload['splits'].items():
    for q in queries:
        unknown=set(q['relevant_chunk_ids'])-{c['chunk_id'] for c in chunks}
        assert not unknown,(q['query_id'],unknown)

def rank_metrics(ids,relevant,k=3):
    hits=[int(x in relevant) for x in ids]
    p1=float(bool(hits[:1]) and hits[0])
    p3=sum(hits[:k])/k
    recall=sum(hits)/len(relevant) if relevant else 0.0
    mrr=next((1/(i+1) for i,x in enumerate(hits) if x),0.0)
    dcg=sum((2**rel-1)/math.log2(i+2) for i,rel in enumerate(hits[:k]))
    ideal=sum(1/math.log2(i+2) for i in range(min(len(relevant),k)))
    return p1,p3,recall,mrr,dcg/ideal if ideal else 0.0

def evaluate(engine,method,queries):
    if queries and method=='dense': engine.search(queries[0]['query'],3,'dense') # warm up model path
    scores=[]; latencies=[]
    for q in queries:
        if not q['relevant_chunk_ids']: continue
        before=time.perf_counter(); response=engine.search(q['query'],3,method)[method]; elapsed=(time.perf_counter()-before)*1000
        latencies.append(elapsed)
        scores.append(rank_metrics([r['chunk_id'] for r in response['results']],set(q['relevant_chunk_ids'])))
    keys=['precision_at_1','precision_at_3','recall_at_3','mrr','ndcg_at_3']
    out={key:sum(row[i] for row in scores)/len(scores) for i,key in enumerate(keys)}
    out.update(mean_latency_ms=statistics.mean(latencies) if latencies else None,median_latency_ms=statistics.median(latencies) if latencies else None,judged_queries=len(scores),empty_relevance_queries=sum(not q['relevant_chunk_ids'] for q in queries))
    return out

if __name__=='__main__':
    selected=[q for q in payload['splits']['test']]
    engine=RetrievalEngine(chunks,get_settings().embedding_model,DATA/'indexes',model_revision=get_settings().embedding_revision)
    result={'status':'computed','judgment_provenance':payload['judgment_provenance'],'split_counts':{s:len(qs) for s,qs in payload['splits'].items()},'evaluated_split':'test','metrics':{'tfidf':evaluate(engine,'tfidf',selected),'dense_minilm':evaluate(engine,'dense',selected)},'abstention_cases':sum(bool(q.get('expected_abstention')) for q in selected)}
    out=DATA/'evaluation/results.json';out.write_text(json.dumps(result,indent=2));print(json.dumps(result,indent=2))
