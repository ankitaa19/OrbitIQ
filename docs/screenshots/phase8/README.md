# Phase 8 application screenshots

Desktop captures of all seven existing sections were taken from the running local app after the Phase 8 implementation. The capture used retrieval-only backend configuration and made no LLM calls.

- overview.png
- ask-orbitiq.png
- explore-knowledge.png
- retrieval-explorer.png
- evaluation-dashboard.png
- prompt-lab.png
- about-responsible-ai.png

The same browser pass checked all sections at a 390 px viewport: no horizontal overflow, no console errors, and no page errors. One Evaluation API request was cancelled when navigation moved to another section; this is the dashboard's abort-controller cleanup.

Rerun from `frontend/` with the services active using `node capture-phase8-screenshots.mjs`.
