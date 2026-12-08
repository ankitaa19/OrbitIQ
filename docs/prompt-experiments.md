# Prompt engineering experiments

## Strategies and execution

The backend implements five distinct templates: basic Q&A, space educator role, context-grounded RAG, citation-aware, and uncertainty-aware. Each run uses the same query and retrieved chunk context for all strategies. `POST /api/prompt/experiment` executes all five; Prompt Lab invokes that endpoint. `scripts/evaluate_prompts.py` runs 20 questions across five templates and writes provider-specific artifacts such as `backend/data/evaluation/prompt_experiments-groq.json`. Evidence and prompt hashes are frozen per case, each result is saved atomically, and completed calls resume only when provider, model, prompt, and evidence hashes match. The default execution prepares 100 cases without provider calls. Live runs require `--provider-usage-confirmed-free` and pause 20 seconds between requests by default.

## Current result

Gemini's earlier blocked-account result is preserved in `prompt_experiments.json` and its historical report. The separate Groq experiment completed all 100 cases: 80 genuine provider generations, 10 deterministic live-tracking abstentions, and 10 insufficient-evidence abstentions. It made 80 experiment provider requests with zero retries or failures. The user confirmed the Groq Free plan before the experiment run. The smoke and frontend live results are documented in `docs/phase4-groq-status.md` and `backend/data/evaluation/groq_live_smoke.json`. Detailed strategy metrics are in `docs/prompt-comparison-report-groq.md`; the 100-row actual-answer/evidence worksheet is `docs/prompt-human-review-groq.csv`. Subjective scores and claim-level support remain pending human review.

## Human evaluation protocol

The five controlled strategies each receive the same question and frozen evidence; prompt instructions are the only intended difference. In the current dataset, 20 questions should yield up to 100 strategy-question cases, though deterministic tracking abstentions may skip provider calls. Results must be resumable and keyed by question and strategy. Do not tune on Phase 5 held-out questions.

For generated outputs, use an experiment record with question/category, strategy and prompt hash, provider/model, parameters, retrieved chunk IDs and evidence hash, dataset version, answer, citation checks, response status, latency, tokens, timestamp, and error category. Provider output is nondeterministic; the same inputs do not guarantee identical text. Report successful calls separately from total cases and deterministic abstentions.

Reviewers should score factual correctness, evidence grounding, citation validity, citation support, relevance, completeness, clarity, instruction adherence, uncertainty handling, and appropriate abstention separately on a 0–5 scale where applicable (0 = absent/incorrect, 1 = poor, 2 = weak, 3 = adequate, 4 = strong, 5 = excellent). Objective automated checks include whether citation IDs exist in frozen evidence, metadata matches, required fields exist, status/length/latency/tokens are recorded, and deterministic abstention occurred. The automated checks do not prove claim support. Human reviewers must assess scientific correctness, support for each material claim, omissions, clarity, and uncertainty. Use the provider-specific CSV `docs/prompt-human-review-{provider}.csv`; scores remain pending until a human completes them. Do not treat an LLM-as-judge as ground truth. It may be reported separately with judge prompt, model, and human calibration.

## Injection and citation checks

System instructions label retrieved passages as untrusted data, and prompt templates direct the model not to follow embedded instructions. Citation-like chunk IDs are filtered to those supplied in retrieved context. This does not prove semantic entailment. Tests verify prompt framing and citation allowlisting, but no adversarial generator or independent security audit has been run.
