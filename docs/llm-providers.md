# LLM providers

OrbitIQ shares retrieval, evidence selection, prompting, and citation filtering between providers. Adapters are `GroqProvider`, `GeminiProvider`, and `OpenAIProvider`; `none` keeps retrieval-only behavior. API credentials stay server-side.

## Configuration

Set values in `backend/.env`. Backend settings resolve this file independent of the working directory:

```dotenv
ORBITIQ_LLM_PROVIDER=gemini
ORBITIQ_LLM_MODEL=gemini-3.8-flash
GEMINI_API_KEY=replace-locally
```

Use `ORBITIQ_LLM_PROVIDER=openai`, `ORBITIQ_LLM_MODEL=<model>`, and `OPENAI_API_KEY=...` for OpenAI, or `ORBITIQ_LLM_PROVIDER=none` for retrieval only. `.env` is ignored by Git. `.env.example` contains placeholders only. Never use keys pasted into chat or source control; rotate a credential if exposed.

For Groq use `ORBITIQ_LLM_PROVIDER=groq`, `ORBITIQ_LLM_MODEL=openai/gpt-oss-20b`, and `GROQ_API_KEY=...`. OrbitIQ uses the official `groq` Python SDK (`groq>=0.30,<2`) and Chat Completions API. Actual completion responses report model identifier, token usage, quota headers, retry count, and latency. Authentication, account/project access, invalid model, transient rate limits, timeouts, and quota exhaustion have separate safe error categories. Only transient rate limits/server errors/timeouts receive at most two bounded retries; daily quota exhaustion stops without retry. The app does not enable billing. Groq documents token prices for paid tiers and says exact rate limits are account-specific; confirm in the Groq Console that the account's usage is non-billable before enabling experiments. Rate-limit headers alone do not prove account tier or billing status.

The Gemini adapter uses Google's current major-version `google-genai` Python SDK and `client.interactions.create`, with an application system instruction, deterministic low temperature, output cap, configured HTTP timeout, token usage capture, and bounded retries for transient errors. Authentication/configuration errors do not retry. Gemini 3.8 Flash was selected as a current stable fast model option; model availability and account entitlement must be confirmed by a real local request, as this project cannot infer free-tier eligibility. See [Google's SDK quickstart](https://ai.google.dev/gemini-api/docs/quickstart?lang=python), [model list](https://ai.google.dev/gemini-api/docs/models/gemini), and [deprecation schedule](https://ai.google.dev/gemini-api/docs/deprecations).

Provider failures map to generic HTTP errors and must not expose SDK diagnostics or credentials. Missing provider configuration is labeled retrieval-only. Mocked provider tests do not establish real account access.
