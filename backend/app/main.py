from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from app.core.config import get_settings
from app.schemas.api import AskRequest, SearchRequest, PromptRequest, HumanReviewSubmission, TrainingDatasetReviewSubmission, HeldoutEvaluationReviewSubmission, DatasetReviewImport
from app.services.knowledge import load_chunks, load_faqs
from app.retrieval.engine import RetrievalEngine
from app.rag.service import answer, answer_with_metadata, make_prompt, requires_live_satellite_data, requires_unavailable_measurement, requires_clarification, rewrite_followup, configured_context_char_budget
from app.prompts.templates import STRATEGIES, ADVANCED_STRATEGIES
from app.services.llm import provider_available
from app.services.model_inspection import inspect_embedding_model
from app.evaluation.human_review import load_review_records, save_review, summarize_reviews
from app.evaluation.dataset_reviews import training_review_payload, heldout_review_payload, save_training_review, save_heldout_review, gate_summary, export_bundle, parse_import
import time
import json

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
    dense_available=engine.index is not None and engine.model is not None
    run_path=settings.data_dir/"evaluation"/"phase8-ai-assisted-training-v1"/"training_run.json"
    training_run=json.loads(run_path.read_text()) if run_path.exists() else None
    selection_path=settings.data_dir/"evaluation"/"phase8-ai-assisted-training-v1"/"model_selection_decision.json"
    selection=json.loads(selection_path.read_text()) if selection_path.exists() else None
    return {"status":"ok", "ready":bool(chunks and dense_available), "chunks":len(chunks), "documents":len({c['source_url'] for c in chunks}), "faqs":len(faqs), "dense_available":dense_available, "embedding_status":"ready" if dense_available else "unavailable", "faiss_vectors":int(engine.index.ntotal) if engine.index is not None else 0, "embedding_dimension":int(engine.index.d) if engine.index is not None else None, "llm_provider":settings.llm_provider if provider_available(settings) else "retrieval-only", "embedding_model":settings.embedding_model,"embedding_revision":settings.embedding_revision,"exploratory_finetuning_performed":bool(training_run and training_run.get('training_performed')),"production_model_selection":selection.get('decision') if selection else 'pretrained MiniLM remains production default'}

@app.get("/api/ready")
def readiness():
    state=health()
    if not state["ready"]: raise HTTPException(503,{"status":"not_ready","embedding_status":state["embedding_status"],"dense_available":state["dense_available"]})
    return {"status":"ready","chunks":state["chunks"],"faiss_vectors":state["faiss_vectors"]}

@app.get("/api/model/architecture")
def model_architecture():
    return inspect_embedding_model(engine)

@app.get("/api/model/comparison")
def model_comparison():
    import json
    path=settings.data_dir/"evaluation"/"embedding_benchmarks.json"
    if not path.exists(): return {"status":"not_run","results":None}
    return {"status":"historical_exploratory_benchmark","results":json.loads(path.read_text(encoding="utf-8"))}

@app.get("/api/training/status")
def training_status():
    import json
    payload=training_review_payload(settings.data_dir)
    run=settings.data_dir/"evaluation"/"phase8-ai-assisted-training-v1"/"training_run.json"
    result={"status":"prepared_review_required","training_performed":False,"checkpoint_available":False,"manifest":payload["manifest"],"counts":payload["counts"],"quality_gates":gate_summary(settings.data_dir),"metrics":None}
    if run.exists(): result.update(json.loads(run.read_text(encoding="utf-8")))
    return result

def _require_loopback(request: Request):
    host=request.client.host if request.client else ""
    if host not in ("127.0.0.1","::1","testclient"):
        raise HTTPException(403,"Human review storage is available only through a local connection.")

@app.get("/api/evaluation/human-review")
def get_human_review(request: Request):
    _require_loopback(request)
    records=load_review_records(settings.data_dir)
    return {"records":records,"summary":summarize_reviews(records),"score_scale":{"min":1,"max":5,"na":"not applicable"},"human_entered_only":True}

@app.post("/api/evaluation/human-review")
def put_human_review(submission: HumanReviewSubmission, request: Request):
    _require_loopback(request)
    records=load_review_records(settings.data_dir)
    record=next((row for row in records if row["record_id"]==submission.record_id),None)
    if record is None: raise HTTPException(404,"Review record was not found in the prepared worksheets.")
    payload=submission.model_dump()
    payload["expected_abstention"]=record.get("expected_abstention",False)
    path=settings.data_dir/"evaluation"/"human_reviews_local.json"
    try: saved=save_review(path,payload)
    except (OSError,ValueError) as exc: raise HTTPException(500,"Could not save local review progress.") from exc
    refreshed=load_review_records(settings.data_dir)
    return {"saved":True,"review_status":saved["status"],"summary":summarize_reviews(refreshed)}

@app.get("/api/training/review")
def get_training_review(request: Request):
    _require_loopback(request)
    return training_review_payload(settings.data_dir)

@app.post("/api/training/review")
def post_training_review(submission: TrainingDatasetReviewSubmission, request: Request):
    _require_loopback(request)
    payload=training_review_payload(settings.data_dir)
    candidate=next((row for row in payload["records"] if row["record_id"]==submission.record_id),None)
    if candidate is None: raise HTTPException(404,"Training candidate record was not found.")
    try: saved=save_training_review(settings.data_dir,candidate,candidate.get("review"),submission.model_dump())
    except (ValueError,OSError) as exc: raise HTTPException(422,str(exc)) from exc
    return {"saved":True,"review_status":saved["review_status"],"counts":training_review_payload(settings.data_dir)["counts"],"quality_gates":gate_summary(settings.data_dir)}

@app.get("/api/training/review/export")
def export_training_review(request: Request, format: str="json"):
    _require_loopback(request)
    if format not in ("json","csv"): raise HTTPException(422,"format must be json or csv")
    body,media=export_bundle(training_review_payload(settings.data_dir),format)
    suffix="json" if format=="json" else "csv"
    return Response(body,media_type=media,headers={"Content-Disposition":f"attachment; filename=orbitiq-training-review.{suffix}"})

@app.post("/api/training/review/import")
def import_training_review(upload: DatasetReviewImport, request: Request):
    _require_loopback(request)
    try: items=parse_import(upload.content,upload.format)
    except (ValueError,TypeError) as exc: raise HTTPException(422,"Could not parse review import.") from exc
    path=settings.data_dir/"training"/"phase8-v3"/"training_reviews_local.json"
    before=path.read_bytes() if path.exists() else None
    saved=0
    try:
        bundle=training_review_payload(settings.data_dir)
        lookup={row["record_id"]:row for row in bundle["records"]}
        for item in items:
            submission=TrainingDatasetReviewSubmission.model_validate(item).model_dump()
            candidate=lookup.get(submission["record_id"])
            if candidate is None: raise ValueError("Import contains an unknown training candidate ID.")
            previous=candidate.get("review")
            row=save_training_review(settings.data_dir,candidate,previous,submission)
            candidate["review"]=row
            saved+=1
    except Exception as exc:
        if before is None: path.unlink(missing_ok=True)
        else: path.write_bytes(before)
        raise HTTPException(422,"Review import rejected; no imported reviews were saved. Check record IDs and required review decisions.") from exc
    return {"imported":saved,"counts":training_review_payload(settings.data_dir)["counts"],"quality_gates":gate_summary(settings.data_dir)}

@app.get("/api/evaluation/heldout-review")
def get_heldout_review(request: Request):
    _require_loopback(request)
    return heldout_review_payload(settings.data_dir)

@app.post("/api/evaluation/heldout-review")
def post_heldout_review(submission: HeldoutEvaluationReviewSubmission, request: Request):
    _require_loopback(request)
    payload=heldout_review_payload(settings.data_dir)
    candidate=next((row for row in payload["records"] if row["record_id"]==submission.record_id),None)
    if candidate is None: raise HTTPException(404,"Held-out evaluation record was not found.")
    try: saved=save_heldout_review(settings.data_dir,candidate,candidate.get("review"),submission.model_dump())
    except (ValueError,OSError) as exc: raise HTTPException(422,str(exc)) from exc
    return {"saved":True,"review_status":saved["review_status"],"counts":heldout_review_payload(settings.data_dir)["counts"],"quality_gates":gate_summary(settings.data_dir)}

@app.get("/api/evaluation/heldout-review/export")
def export_heldout_review(request: Request, format: str="json"):
    _require_loopback(request)
    if format not in ("json","csv"): raise HTTPException(422,"format must be json or csv")
    body,media=export_bundle(heldout_review_payload(settings.data_dir),format)
    suffix="json" if format=="json" else "csv"
    return Response(body,media_type=media,headers={"Content-Disposition":f"attachment; filename=orbitiq-heldout-review.{suffix}"})

@app.post("/api/evaluation/heldout-review/import")
def import_heldout_review(upload: DatasetReviewImport, request: Request):
    _require_loopback(request)
    try: items=parse_import(upload.content,upload.format)
    except (ValueError,TypeError) as exc: raise HTTPException(422,"Could not parse review import.") from exc
    path=settings.data_dir/"evaluation"/"phase8-independent-v2"/"evaluation_reviews_local.json"
    before=path.read_bytes() if path.exists() else None
    saved=0
    try:
        bundle=heldout_review_payload(settings.data_dir)
        lookup={row["record_id"]:row for row in bundle["records"]}
        for item in items:
            submission=HeldoutEvaluationReviewSubmission.model_validate(item).model_dump()
            candidate=lookup.get(submission["record_id"])
            if candidate is None: raise ValueError("Import contains an unknown held-out record ID.")
            row=save_heldout_review(settings.data_dir,candidate,candidate.get("review"),submission)
            candidate["review"]=row
            saved+=1
    except Exception as exc:
        if before is None: path.unlink(missing_ok=True)
        else: path.write_bytes(before)
        raise HTTPException(422,"Review import rejected; no imported reviews were saved. Check record IDs and required review decisions.") from exc
    return {"imported":saved,"counts":heldout_review_payload(settings.data_dir)["counts"],"quality_gates":gate_summary(settings.data_dir)}

@app.post("/api/search")
async def search(req: SearchRequest):
    return engine.search(req.query,req.top_k,req.method)

@app.post("/api/ask")
async def ask(req: AskRequest):
    resolved_question=rewrite_followup(req.question,req.history)
    if requires_clarification(req.question,req.history):
        return {"answer":"Could you clarify which satellite, mission, or issue you mean? I do not want to assume what ‘the satellite situation’ refers to.","abstained":True,"status":"needs_clarification","sources":[],"mode":req.mode,"provider":"retrieval-only","retrieval_latency_ms":0}
    if requires_live_satellite_data(req.question) or requires_live_satellite_data(resolved_question):
        return {"answer":"OrbitIQ does not have live satellite tracking, telemetry, or current orbital-position data, so I cannot provide an exact current position.","abstained":True,"sources":[],"mode":req.mode,"retrieval_latency_ms":0}
    if requires_unavailable_measurement(req.question):
        return {"answer":"The knowledge base does not contain the requested asset-specific measurement or serial record. I cannot infer or invent that value.","abstained":True,"status":"insufficient_evidence_abstention","sources":[],"mode":req.mode,"provider":"retrieval-only","retrieval_latency_ms":0}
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
    result["ai_assisted_training"]=load_artifact("phase8-ai-assisted-training-v1/training_run.json")
    result["pretrained_finetuned_comparison"]=load_artifact("phase8-ai-assisted-training-v1/heldout_retrieval_comparison.json")
    result["model_selection_decision"]=load_artifact("phase8-ai-assisted-training-v1/model_selection_decision.json")
    result["ai_assisted_training_review_manifest"]=load_artifact("../training/phase8-v3-ai-assisted/manifest.json")
    result["ai_assisted_benchmark_review"]=load_artifact("phase8-independent-v2-ai-assisted-review/manifest.json")
    result["answer_quality_ai_assessment"]=load_artifact("phase8-independent-v2-ai-assisted-review/answer_quality_ai_assessment.json")
    review=evaluation_dir/"phase5_human_review_worksheet.csv"
    if review.exists():
        import csv
        with review.open(encoding="utf-8",newline="") as stream:
            rows=list(csv.DictReader(stream))
        score_fields=("evidence_score","grounding_score","correctness_score","completeness_score","clarity_score")
        result["rag_human_review"]={"records":len(rows),"scored_records":sum(any((row.get(field) or "").strip() for field in score_fields) for row in rows),"status":"pending human review"}
    else: result["rag_human_review"]={"records":0,"scored_records":0,"status":"not prepared"}
    return result

@app.get("/api/evaluation/training-loss")
def training_loss_plot():
    from fastapi.responses import FileResponse
    path=settings.data_dir/"evaluation"/"phase8-ai-assisted-training-v1"/"training_loss.svg"
    if not path.exists(): raise HTTPException(404,"Training loss visualization is unavailable.")
    return FileResponse(path,media_type="image/svg+xml",filename="orbitiq-training-loss.svg")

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
    if requires_clarification(req.question):
        return {"status":"needs_clarification","answer":"Could you clarify which satellite, mission, or issue you mean?","abstained":True,"sources":[],"prompt_preview":"Clarification requested before retrieval."}
    if requires_live_satellite_data(req.question):
        return {"status":"abstained","answer":"OrbitIQ does not have live satellite tracking, telemetry, or current orbital-position data.","abstained":True,"sources":[],"prompt_preview":"Live tracking is not integrated."}
    if requires_unavailable_measurement(req.question):
        return {"status":"insufficient_evidence_abstention","answer":"The knowledge base does not contain the requested asset-specific measurement or serial record. I cannot infer or invent that value.","abstained":True,"sources":[],"prompt_preview":"Unsupported precise measurement requested; no generation was attempted."}
    result = engine.search(req.question, 5, "dense").get("dense", {})
    evidence=result.get("results",[])
    try: generated = await answer_with_metadata(req.question,evidence,req.mode,req.strategy,settings)
    except Exception as e: raise HTTPException(502,provider_failure_detail(e)) from e
    return {"status":"generated" if generated["provider"]!="retrieval-only" else "retrieval_only", **generated,"sources":evidence,"prompt_preview":make_prompt(req.question,evidence,req.mode,req.strategy,configured_context_char_budget(settings))}

@app.post("/api/prompt/experiment")
async def prompt_experiment(req: PromptRequest):
    if requires_clarification(req.question):
        return {"status":"needs_clarification","detail":"Clarification is required before comparing prompts.","sources":[],"experiments":[]}
    if requires_live_satellite_data(req.question):
        return {"status":"abstained","detail":"OrbitIQ does not have live satellite tracking, telemetry, or current orbital-position data.","sources":[],"experiments":[]}
    if requires_unavailable_measurement(req.question):
        return {"status":"insufficient_evidence_abstention","detail":"The requested asset-specific measurement is not in the knowledge base; no provider call was made.","sources":[],"experiments":[]}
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
