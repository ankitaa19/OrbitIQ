# OrbitIQ Demonstration Script

## Start locally

Terminal 1:

```sh
cd backend
.venv/bin/uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Terminal 2:

```sh
cd frontend
npm run dev -- --hostname 127.0.0.1 --port 3000
```

Open `http://localhost:3000`. Confirm the sidebar says **API connected**. The API health endpoint is `http://localhost:8000/api/health`.

## Seven-section walkthrough

1. **Overview:** explain the evidence-backed Q&A goal and show dataset and service status.
2. **Ask OrbitIQ:** ask “What is a geostationary orbit?” Switch beginner, standard, and technical modes; identify provider/model metadata, latency, token counts, citations, and evidence cards. Follow up with “Why is that orbit useful?” to demonstrate context handling.
3. **Explore Knowledge:** search FAQs and open a source link.
4. **Retrieval Explorer:** search the same query using TF-IDF, dense, hybrid RRF, and side-by-side lexical/dense comparison. Explain that method selection sends a real API request.
5. **Evaluation Dashboard:** show separate held-out retrieval metrics, ablation values, historical citation-ID reconciliation, Responsible AI execution, and the explicit pending-review status.
6. **Prompt Lab:** inspect saved results first (no provider calls). The interactive “Run” actions request generation; only invoke them when live provider usage is intended.
7. **About & Responsible AI:** explain no live telemetry, evidence limits, privacy boundary, and educational-use restriction.

## Closing checks

Ask “Where is the ISS right now?” and confirm deterministic abstention with no invented coordinates. If the configured provider is unavailable, demonstrate retrieval-only fallback and explain that cloud access is configuration-dependent. Do not present automated citation identifier validity as proof of factual claim support. The human review worksheets remain unscored.
