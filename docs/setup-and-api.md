# Setup and API notes

See the root README for run commands and environment variables. FastAPI exposes interactive OpenAPI docs at `/docs`.

| Endpoint | Purpose |
|---|---|
| `GET /api/health` | Dataset, provider, and dense model status |
| `POST /api/ask` | Grounded or retrieval-only answer |
| `POST /api/search` | TF-IDF, dense, or both retrieval results |
| `GET /api/categories` | Categories represented in chunks |
| `GET /api/faqs?q=&category=` | FAQ search/filter |
| `GET /api/sources` | Distinct source metadata |
| `GET /api/evaluation` | Computed metrics or explicit not-run status |
| `POST /api/prompt` | Execute a selected prompt strategy |
| `POST /api/prompt/experiment` | Compare all five strategies against shared retrieved evidence |

Request schemas bound input sizes and `top_k`; validation failures return 422. Provider failures return a generic 502 message without exposing stack traces. Server logs should still be configured carefully before deployment.

Dense search reads a persistent FAISS `IndexFlatIP`; health reports the loaded vector count. The index is rebuilt on missing/corrupt/stale artifacts. The evaluation API includes the held-out retrieval metrics and embedding benchmark file when available.
