# RAG pipeline

The API validates the request, resolves lightweight follow-ups from prior user questions, runs deterministic live-tracking abstention against both original and resolved queries, retrieves with the pinned MiniLM/FAISS index, classifies evidence as strong, partial, or insufficient, constructs a bounded evidence prompt, calls the configured provider when available, and removes citation IDs that do not map to supplied records. Otherwise it explicitly reports retrieval-only output.

Evidence is de-duplicated by the validated knowledge loader and each retrieved record retains its source metadata. Prompt instructions say source text is untrusted evidence. Similarity scores are ranking values, not calibrated probabilities. `ORBITIQ_RETRIEVAL_THRESHOLD` (0.22) and `ORBITIQ_RETRIEVAL_STRONG_THRESHOLD` (0.45) are transparent development thresholds, not learned or calibrated values; they were not tuned on held-out data. A valid citation ID confirms only that the cited chunk was included, not that a claim is supported. Sentence-level citation presence is a coarse automated check; claim-level support and scientific accuracy require human review.

The context budget reserves about 1,000 tokens for instructions and the question, estimates the remaining prompt budget conservatively at three characters per token, and also enforces `ORBITIQ_LLM_CONTEXT_CHAR_BUDGET`. This estimate is not a provider tokenizer guarantee.

The response includes evidence records and actual provider/model identifiers when generation ran. For Groq, it also reports provider usage and safe rate-limit headers; transient errors retry at most twice, while quota exhaustion stops. The configured provider remains server-side, and local result artifacts are provider-specific. Insufficient evidence and live tracking requests abstain. The app has no live ephemeris or telemetry feed.

Conversation history is client-supplied and bounded. Only prior user questions are used for simple pronoun follow-up resolution; previous assistant answers are never retrieval evidence. There is no server-side conversation store, so state does not cross browser requests or users.
