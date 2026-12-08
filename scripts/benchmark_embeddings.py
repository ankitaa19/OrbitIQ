"""Run each embedding candidate in a fresh process for resource comparisons."""
import argparse,json,sys,time,statistics,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'backend'))
from app.services.knowledge import load_chunks
from app.retrieval.engine import RetrievalEngine
DATA=ROOT/'backend/data'
payload=json.loads((DATA/'evaluation/queries.json').read_text());chunks=load_chunks(DATA);test=payload['splits']['test']
CANDIDATES={'minilm':'sentence-transformers/all-MiniLM-L6-v2','bge_small':'BAAI/bge-small-en-v1.5','mpnet':'sentence-transformers/all-mpnet-base-v2'}

def metric_rows(engine):
    import math
    rows=[];lat=[]
    if test: engine.search(test[0]['query'],3,'dense')
    for q in test:
        relevant=set(q['relevant_chunk_ids'])
        if not relevant: continue
        start=time.perf_counter();found=engine.search(q['query'],3,'dense')['dense'];lat.append((time.perf_counter()-start)*1000)
        ids=[r['chunk_id'] for r in found['results']];hits=[int(x in relevant) for x in ids]
        dcg=sum(h/math.log2(i+2) for i,h in enumerate(hits));ideal=sum(1/math.log2(i+2) for i in range(min(len(relevant),3)))
        rows.append({'p1':hits[0] if hits else 0,'p3':sum(hits)/3,'r3':sum(hits)/len(relevant),'mrr':next((1/(i+1) for i,h in enumerate(hits) if h),0),'ndcg3':dcg/ideal if ideal else 0})
    return {key:sum(row[key] for row in rows)/len(rows) for key in rows[0]}|{'mean_latency_ms':statistics.mean(lat),'median_latency_ms':statistics.median(lat),'judged_queries':len(rows)}

def worker(name):
    import psutil
    from sentence_transformers import SentenceTransformer
    model_name=CANDIDATES[name];process=psutil.Process()
    t0=time.perf_counter();model=SentenceTransformer(model_name);load_seconds=time.perf_counter()-t0
    durations=[];original=model.encode
    def timed_encode(*args,**kwargs):
        start=time.perf_counter();value=original(*args,**kwargs);durations.append(time.perf_counter()-start);return value
    model.encode=timed_encode
    start=time.perf_counter();engine=RetrievalEngine(chunks,model_name,model=model);build_seconds=time.perf_counter()-start
    rss_after=process.memory_info().rss
    snapshot=''
    try:
        from huggingface_hub import snapshot_download
        snapshot=snapshot_download(model_name,local_files_only=True)
    except Exception: pass
    size=sum(p.stat().st_size for p in Path(snapshot).rglob('*') if p.is_file()) if snapshot else None
    return {'model':model_name,'model_load_seconds':round(load_seconds,3),'corpus_embedding_seconds':round(durations[0],3) if durations else None,'faiss_build_seconds':round(max(0,build_seconds-(durations[0] if durations else 0)),3),'model_cache_size_bytes':size,'process_resident_memory_bytes':rss_after,'test_metrics':metric_rows(engine)}

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--include-mpnet',action='store_true');parser.add_argument('--worker',choices=CANDIDATES);args=parser.parse_args()
    if args.worker:
        print('BENCHMARK_RESULT '+json.dumps(worker(args.worker)));raise SystemExit
    names=['minilm','bge_small']+(['mpnet'] if args.include_mpnet else []);result_rows={}
    for name in names:
        proc=subprocess.run([sys.executable,str(Path(__file__).resolve()),'--worker',name],capture_output=True,text=True)
        line=next((x for x in proc.stdout.splitlines() if x.startswith('BENCHMARK_RESULT ')),None)
        if proc.returncode or not line: raise RuntimeError(f'{name} benchmark failed: {proc.stderr[-1500:]}')
        result_rows[name]=json.loads(line.removeprefix('BENCHMARK_RESULT '));print(name,json.dumps(result_rows[name]))
    result={'dataset_chunks':len(chunks),'test_queries':len(test),'judgment_provenance':payload['judgment_provenance'],'results':result_rows}
    (DATA/'evaluation/embedding_benchmarks.json').write_text(json.dumps(result,indent=2))
