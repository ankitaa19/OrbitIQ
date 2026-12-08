# OrbitIQ — presentation summary

**Problem:** Space-science information is spread across varied sources, and keyword search can fail on paraphrased questions.

**Approach:** A modular FastAPI backend compares TF-IDF retrieval with normalized sentence-transformer embeddings, returns source-attributed passages, and optionally generates answers from retrieved evidence through a configurable hosted LLM.

**Demonstrated capabilities:** Seven responsive pages, FAQ search, retrieval comparison, prompt strategy selection, evidence display, abstention, and retrieval-only operation.

**Dataset:** 194 searchable chunks (23 reviewed seed + 171 generated) across 42 distinct source documents and URLs; 130 FAQs (20 seed + 110 AI-assisted, source-grounded additions with human review pending). FAQ `faq-005` received a targeted internal-reference correction. Fifty author-judged retrieval checks cover five domains; expected source hit rate was 47/50 at top 5 and 50/50 at top 10. Judgments are not independently or panel verified.

**Measured retrieval:** TF-IDF and MiniLM compared on three judged test queries; three dense embedding models tied on ranking metrics. MiniLM selected for smaller cache footprint and faster build, not accuracy.

**Phase 4 status:** Gemini API was reached using `google-genai` and the configured model, but Google returned HTTP 403 because this project has no Gemini free-tier access; enabling billing would be required. No billing was enabled, no model answer was generated, and prompt outputs remain incomplete. See `docs/phase4-live-status.md`.

**Limitations:** Prompt output quality lacks human review, reuse review excluded some sources, source-level retrieval labels are not independent, and no live tracking exists. Intended for education, not spacecraft operations.
