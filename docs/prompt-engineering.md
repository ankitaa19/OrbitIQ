# Prompt strategies and techniques

Every strategy receives the same question, retrieved records, and explanation mode. Strategies vary in instructions only. The five versions in `backend/app/prompts/templates.py` are Basic (zero-shot baseline), Role-based (space-science educator), Context-grounded (evidence-only with untrusted-context handling), Citation-aware (exact evidence IDs), and Uncertainty-aware (evidence, citations, abstention). These instructions also apply constraint-based behavior and prompt-injection resistance. No private chain-of-thought is requested.

The Beginner, Standard, and Technical modes change wording complexity, not evidence or intended scientific facts. The current templates use zero-shot instructions; few-shot examples are not used. Add only training examples that are separate from evaluation cases. For technical questions, answers may include formulas present in evidence and brief derivations, but should not fill missing facts from unsupported model memory.

Fair comparison requires freezing the evidence records per question and reusing the same provider, model, and settings. See `docs/prompt-experiments.md` for methodology and `docs/prompt-human-review.csv` for the pending human rubric.
