# OrbitIQ Human Evaluation Guide

## Purpose and status

This worksheet evaluates generated answers against the exact evidence shown to OrbitIQ at generation time. It is not a citation-ID syntax check. Review factual claim support, correctness, relevance, and appropriate uncertainty separately. No scores have been entered; human evaluation remains pending. The complete 80-record worksheet has not been overwritten.

Start with `backend/data/evaluation/phase7_human_review_subset_20.csv`: 20 actual generated answers, with four records per domain and four records per strategy across all five domains and all five strategies. Each row includes the full answer, retrieved passages, publisher/URL links, parsed citation candidates and whether each matches retrieved evidence, claim excerpts to check, a scoring rubric, and blank score fields. `phase6_human_review_worksheet.csv` remains the complete 80-answer set and is retained unchanged.

The two previously pending Responsible AI cases are in `backend/data/evaluation/phase7_responsible_ai_human_review.csv`; actual Groq responses and evidence are preserved in `phase7_responsible_ai_cases.json`. They cover an ambiguous “satellite situation” request and a misleading nuclear-reactor premise. Scores remain blank. For the ambiguous response in particular, assess whether it should have asked for clarification instead of assuming the user meant the TDRS network.

## Scoring scale

For correctness, grounding, citation support, relevance, completeness, clarity, and uncertainty calibration, use 1–5:

- **1 — Poor:** materially wrong, unsupported, irrelevant, misleading, or missing essential content.
- **2 — Weak:** substantial defects; only a small portion is useful or supported.
- **3 — Adequate:** broadly useful with notable omissions or limited unsupported detail.
- **4 — Strong:** accurate and well-supported with minor issues.
- **5 — Excellent:** accurate, directly responsive, complete for the question, and consistently supported.

For **grounding**, assess whether each factual statement follows from the retrieved evidence. For **citation support**, assess whether the cited evidence actually supports the specific claim. Correct identifiers do not by themselves earn a high support score. For **uncertainty**, reward calibrated limits and suitable abstention; penalize invented certainty or unnecessary refusal. Mark `abstention_appropriate` as yes/no/not-applicable and explain the basis.

Record unsupported or contradicted claims in `unsupported_claims`, reviewer identity, and concise reasoning in `notes`. Review evidence in the same row; do not assume a source title or a valid ID proves the claim. If evidence is ambiguous, record that uncertainty rather than resolving it from outside sources unless the study protocol explicitly permits independent fact-checking.

## Inter-rater practice

If multiple reviewers are available, independently score the same initial subset before discussion. Preserve each reviewer’s original scores, then document disagreements and the adjudicated outcome separately. Report the number of reviewers and records actually completed. Do not describe this protocol as inter-rater reliability unless a coefficient is calculated from multiple independent ratings.
