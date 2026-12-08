from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from app.core.config import get_settings
from app.schemas.api import AskRequest, SearchRequest, PromptRequest
from app.services.knowledge import load_chunks, load_faqs
from app.retrieval.engine import RetrievalEngine
from app.rag.service import answer, answer_with_metadata, make_prompt, requires_live_satellite_data, rewrite_followup, configured_context_char_budget
from app.prompts.templates import STRATEGIES
from app.services.llm import provider_available
import time

settings = get_settings()
chunks = load_chunks(settings.data_dir)
faqs = load_faqs(settings.data_dir)
engine = RetrievalEngine(chunks, settings.embedding_model, settings.data_dir / "indexes", model_revision=settings.embedding_revision)
app = FastAPI(title="OrbitIQ API", version="1.0.0", description="Space science knowledge assistant with grounded retrieval")
app.add_middleware(CORSMiddleware, allow_origins=settings.origins, allow_credentials=False, allow_methods=["*"], allow_headers=["*"])

def provider_failure_detail(error: Exception) -> str:
    category=getattr(error,"category",None)
    if category=="account_entitlement": return "The configured answer provider rejected this account or project. Check account eligibility, provider access, and billing settings. OrbitIQ did not change billing."
    if category=="authentication": return "The configured LLM credential was rejected. Verify the backend environment configuration."
    if category=="rate_limit": return "The LLM provider rate limit was reached. Wait before retrying."
    if category=="quota_exhausted": return "The LLM provider quota was exhausted. Further generation was stopped."
    if category=="timeout": return "The LLM provider request timed out. Retrieval remains available."
    return "Answer provider failed. Retrieval remains available; check server configuration."

def prompt_experiment_summary() -> dict:
    import json
    provider=settings.llm_provider if settings.llm_provider in ("groq","gemini","openai") else "gemini"
    path=settings.data_dir/"evaluation"/f"prompt_experiments-{provider}.json"
    if not path.exists() and provider=="gemini": path=settings.data_dir/"evaluation"/"prompt_experiments.json"
    if not path.exists(): return {"status":"not_run","planned_cases":0,"recorded_cases":0,"actual_provider_calls":0,"deterministic_abstentions":0,"strategies":[]}
    result=json.loads(path.read_text(encoding="utf-8")); rows=result.get("experiments",[])
    citation_metrics={}
    metrics_path=settings.data_dir/"evaluation"/"phase5_citation_metrics.json"
    if metrics_path.exists(): citation_metrics=json.loads(metrics_path.read_text(encoding="utf-8")).get("per_strategy",{})
    strategies=[]
    for name in STRATEGIES:
        group=[row for row in rows if row.get("strategy")==name]
        success=[row for row in group if row.get("status")=="generated"]
        generated_latencies=[row["latency_ms"] for row in success if isinstance(row.get("latency_ms"),(int,float))]
        audited=citation_metrics.get(name,{})
        strategies.append({"strategy":name,"recorded_cases":len(group),"successful_generations":len(success),"deterministic_abstentions":sum(row.get("status")=="safety_abstention" for row in group),"insufficient_evidence_abstentions":sum(row.get("status")=="evidence_abstention" for row in group),"failed_cases":sum(row.get("status") in ("provider_error","provider_unavailable") for row in group),"not_attempted":sum(str(row.get("status","" )).startswith("not_attempted") for row in group),"valid_citations":audited.get("corrected_valid_identifiers",0),"invalid_citations":audited.get("corrected_genuine_invalid_identifiers",0),"citation_count":audited.get("corrected_candidate_denominator",0),"historical_exact_valid":audited.get("historical_exact_valid",0),"historical_exact_invalid":audited.get("stored_candidate_count",0)-audited.get("historical_exact_valid",0),"mean_latency_ms":round(sum(generated_latencies)/len(generated_latencies),2) if generated_latencies else None,"median_latency_ms":sorted(generated_latencies)[len(generated_latencies)//2] if generated_latencies else None,"input_tokens":sum((row.get("usage") or {}).get("input_tokens") or 0 for row in success),"output_tokens":sum((row.get("usage") or {}).get("output_tokens") or 0 for row in success),"human_review":"pending"})
    return {"provider":result.get("provider"),"status":result.get("status"),"planned_cases":result.get("planned_cases",0),"recorded_cases":len(rows),"actual_provider_calls":result.get("actual_provider_calls",0),"retry_attempts":result.get("retry_attempts",0),"successful_generations":result.get("successful_generations",result.get("actual_provider_calls",0)),"deterministic_abstentions":result.get("deterministic_abstentions",0),"insufficient_evidence_abstentions":result.get("insufficient_evidence_abstentions",0),"failed_cases":result.get("failed_cases",0),"not_attempted_cases":result.get("not_attempted_cases",0),"stop_reason":result.get("stop_reason"),"strategies":strategies}

@app.get("/api/health")
def health():
    return {"status":"ok", "chunks":len(chunks), "documents":len({c['source_url'] for c in chunks}), "faqs":len(faqs), "dense_available":engine.index is not None, "faiss_vectors":int(engine.index.ntotal) if engine.index is not None else 0, "llm_provider":settings.llm_provider if provider_available(settings) else "retrieval-only", "embedding_model":settings.embedding_model,"embedding_revision":settings.embedding_revision}

@app.post("/api/search")
def search(req: SearchRequest): return engine.search(req.query, req.top_k, req.method)

@app.post("/api/ask")
async def ask(req: AskRequest):
    resolved_question=rewrite_followup(req.question,req.history)
    if requires_live_satellite_data(req.question) or requires_live_satellite_data(resolved_question):
        return {"answer":"OrbitIQ does not have live satellite tracking, telemetry, or current orbital-position data, so I cannot provide an exact current position.","abstained":True,"sources":[],"mode":req.mode,"retrieval_latency_ms":0}
    result = engine.search(resolved_question, req.top_k, "dense").get("dense", {})
    evidence = result.get("results", [])
    try: generated = await answer_with_metadata(resolved_question, evidence, req.mode, "uncertainty", settings)
    except Exception as e: raise HTTPException(502, provider_failure_detail(e)) from e
    return {**generated, "sources":evidence, "mode":req.mode, "retrieval_latency_ms":result.get("latency_ms",0), "resolved_question":resolved_question}

@app.get("/api/categories")
def categories(): return sorted({c.get("category","Uncategorized") for c in chunks})

@app.get("/api/faqs")
def get_faqs(category: str | None = None, q: str | None = None):
    result = faqs
    if category: result = [f for f in result if f.get("category")==category]
    if q: result = [f for f in result if q.lower() in (f["question"]+" "+f["answer"]).lower()]
    return result

@app.get("/api/sources")
def sources():
    seen = {}
    for c in chunks: seen[c["document_id"]] = {k:c.get(k) for k in ("document_id","title","category","publisher","source_url","license")}
    return list(seen.values())

@app.get("/api/evaluation")
def evaluation():
    import json
    evaluation_dir = settings.data_dir / "evaluation"
    def load_artifact(name):
        path=evaluation_dir/name
        return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None
    file = settings.data_dir / "evaluation" / "results.json"
    result=json.loads(file.read_text()) if file.exists() else {"status":"not_run", "message":"Run scripts/evaluate.py to compute metrics from the bundled judgments."}
    candidates=settings.data_dir / "evaluation" / "embedding_benchmarks.json"
    result["embedding_benchmarks"]=json.loads(candidates.read_text()) if candidates.exists() else None
    result["prompt_comparison"]=prompt_experiment_summary()
    result["retrieval_comparison"]=load_artifact("retrieval_comprehensive_results.json")
    result["retrieval_ablations"]=load_artifact("retrieval_ablation_results.json")
    result["citation_metrics"]=load_artifact("phase5_citation_metrics.json")
    result["responsible_ai"]=load_artifact("responsible_ai_test_results.json")
    result["live_safety_checks"]=load_artifact("phase5_live_checks.json")
    result["evaluation_splits"]=load_artifact("phase5_evaluation_splits.json")
    review=evaluation_dir/"phase5_human_review_worksheet.csv"
    if review.exists():
        import csv
        with review.open(encoding="utf-8",newline="") as stream:
            rows=list(csv.DictReader(stream))
        score_fields=("evidence_score","grounding_score","correctness_score","completeness_score","clarity_score")
        result["rag_human_review"]={"records":len(rows),"scored_records":sum(any((row.get(field) or "").strip() for field in score_fields) for row in rows),"status":"pending human review"}
    else: result["rag_human_review"]={"records":0,"scored_records":0,"status":"not prepared"}
    return result

@app.get("/api/prompt/experiments")
def saved_prompt_experiments():
    import json
    provider=settings.llm_provider if settings.llm_provider in ("groq","gemini","openai") else "gemini"
    path=settings.data_dir/"evaluation"/f"prompt_experiments-{provider}.json"
    if not path.exists() and provider=="gemini": path=settings.data_dir/"evaluation"/"prompt_experiments.json"
    payload=json.loads(path.read_text(encoding="utf-8")) if path.exists() else {"status":"not_run","experiments":[]}
    chunk_by_id={chunk.get("chunk_id"):chunk for chunk in chunks}
    experiments=[]
    for row in payload.get("experiments",[]):
        item={k:row.get(k) for k in ("experiment_id","case_id","question","question_category","strategy","status","answer","source_chunk_ids","provider","model","latency_ms","usage","quota","retry_attempts","citation_validation","error_category")}
        item["sources"]=[{k:chunk_by_id[cid].get(k) for k in ("chunk_id","document_id","title","publisher","source_url","page_number","category","chunk_text")} for cid in row.get("source_chunk_ids",[]) if cid in chunk_by_id]
        experiments.append(item)
    return {"summary":prompt_experiment_summary(),"experiments":experiments}

@app.post("/api/prompt")
async def prompt_lab(req: PromptRequest):
    if requires_live_satellite_data(req.question):
        return {"status":"abstained","answer":"OrbitIQ does not have live satellite tracking, telemetry, or current orbital-position data.","abstained":True,"sources":[],"prompt_preview":"Live tracking is not integrated."}
    result = engine.search(req.question, 5, "dense").get("dense", {})
    evidence=result.get("results",[])
    try: generated = await answer_with_metadata(req.question,evidence,req.mode,req.strategy,settings)
    except Exception as e: raise HTTPException(502,provider_failure_detail(e)) from e
    return {"status":"generated" if generated["provider"]!="retrieval-only" else "retrieval_only", **generated,"sources":evidence,"prompt_preview":make_prompt(req.question,evidence,req.mode,req.strategy,configured_context_char_budget(settings))}

@app.post("/api/prompt/experiment")
async def prompt_experiment(req: PromptRequest):
    if requires_live_satellite_data(req.question):
        return {"status":"abstained","detail":"OrbitIQ does not have live satellite tracking, telemetry, or current orbital-position data.","sources":[],"experiments":[]}
    found=engine.search(req.question,5,"dense").get("dense",{}).get("results",[])
    previews={name:make_prompt(req.question,found,req.mode,name,configured_context_char_budget(settings)) for name in STRATEGIES}
    if not provider_available(settings):
        return {"status":"provider_unavailable","detail":"Configure the selected provider's API key in the backend environment to generate prompt outputs. No model results or quality scores were fabricated.","sources":found,"experiments":[{"strategy":name,"prompt":prompt,"answer":None,"latency_ms":None} for name,prompt in previews.items()]}
    rows=[]
    for name,prompt in previews.items():
        start=time.perf_counter()
        try:
            generated=await answer_with_metadata(req.question,found,req.mode,name,settings)
            rows.append({"strategy":name,"prompt":prompt,"answer":generated["answer"],"abstained":generated["abstained"],"provider":generated["provider"],"model":generated["model"],"usage":generated["usage"],"citation_validation":generated["citation_validation"],"latency_ms":generated["latency_ms"] or round((time.perf_counter()-start)*1000,2),"status":"generated"})
        except Exception:
            rows.append({"strategy":name,"prompt":prompt,"answer":None,"abstained":None,"latency_ms":round((time.perf_counter()-start)*1000,2),"status":"provider_error"})
    return {"status":"completed" if all(x["status"]=="generated" for x in rows) else "partial_failure","sources":found,"experiments":rows,"quality_evaluation":"human_review_required"}
