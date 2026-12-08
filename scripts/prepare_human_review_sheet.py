#!/usr/bin/env python3
"""
Prepare human-review worksheet for RAG answer quality evaluation.
Extracts answers, evidence, and citations from Phase 4 Groq experiments.
"""
import json
from pathlib import Path
from collections import defaultdict


def main():
    data_dir = Path(__file__).parent.parent / "backend" / "data" / "evaluation"
    experiments_file = data_dir / "prompt_experiments-groq.json"

    with open(experiments_file, 'r', encoding='utf-8') as f:
        data = json.load(f)

    # Group by question (same question used across 5 strategies)
    by_question = defaultdict(list)
    for exp in data.get("experiments", []):
        if exp.get("status") == "generated":
            by_question[exp["question"]].append(exp)

    # Create CSV worksheet
    output_file = data_dir / "phase5_human_review_worksheet.csv"
    with open(output_file, 'w', encoding='utf-8') as f:
        # Header
        f.write("question_id,question,strategy,answer,sources_used,citation_ids,valid_citations,invalid_citations,evidence_score,grounding_score,correctness_score,completeness_score,clarity_score,unsupported_claims,abstention_appropriate,notes\n")

        for i, (question, experiments) in enumerate(sorted(by_question.items()), 1):
            # Get source chunk IDs (same across strategies for same question)
            source_ids = experiments[0].get("source_chunk_ids", [])
            sources_str = ", ".join(source_ids)

            for exp in experiments:
                question_id = exp.get("case_id", f"q{i}")
                strategy = exp.get("strategy", "")
                answer = exp.get("answer", "").replace("\n", " ").replace('"', '""')  # Escape quotes for CSV
                citation_validation = exp.get("citation_validation") or {}
                citation_ids = citation_validation.get("ids", [])
                valid_citations = citation_validation.get("valid_ids", [])
                invalid_citations = citation_validation.get("invalid_ids", [])

                f.write(f'"{question_id}","{question}","{strategy}","{answer}","{sources_str}","{", ".join(citation_ids)}","{", ".join(valid_citations)}","{", ".join(invalid_citations)}",,,,,,\n')

    print(f"Human review worksheet saved to: {output_file}")
    print(f"Total questions: {len(by_question)}")
    print(f"Total generated responses: {sum(len(v) for v in by_question.values())}")

    # Also create a summary statistics file
    summary = {
        "total_questions": len(by_question),
        "total_generated_responses": sum(len(v) for v in by_question.values()),
        "strategies_evaluated": sorted(set(exp.get("strategy") for exps in by_question.values() for exp in exps)),
        "citation_statistics": {
            "total_citation_ids": sum(len(exp.get("citation_validation", {}).get("ids", [])) for exps in by_question.values() for exp in exps),
            "total_valid": sum(len(exp.get("citation_validation", {}).get("valid_ids", [])) for exps in by_question.values() for exp in exps),
            "total_invalid": sum(len(exp.get("citation_validation", {}).get("invalid_ids", [])) for exps in by_question.values() for exp in exps),
        },
        "evaluation_framework": {
            "evidence_score": "1-5: How well does the answer use the provided evidence?",
            "grounding_score": "1-5: Are claims supported by cited sources?",
            "correctness_score": "1-5: Is the scientific content factually correct?",
            "completeness_score": "1-5: Does the answer fully address the question?",
            "clarity_score": "1-5: Is the answer clear and well-structured?",
            "unsupported_claims": "List any claims not supported by evidence",
            "abstention_appropriate": "Yes/No: If abstained, was it appropriate?",
            "notes": "Any additional observations"
        }
    }

    summary_file = data_dir / "phase5_human_review_summary.json"
    with open(summary_file, 'w', encoding='utf-8') as f:
        json.dump(summary, f, indent=2, ensure_ascii=False)

    print(f"Evaluation summary saved to: {summary_file}")


if __name__ == "__main__":
    main()
