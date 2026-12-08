#!/usr/bin/env python3
"""
Analyze citation errors from Phase 4 Groq experiments.
Classify invalid citations by error type.
"""
import json
import re
from pathlib import Path
from collections import defaultdict

def classify_citation_error(citation_id: str, valid_ids: set) -> dict:
    """Classify a citation error by type."""
    errors = []

    # Check if it's a mathematical formula or LaTeX
    if re.search(r'\\[a-zA-Z]', citation_id) or re.search(r'\{.*\}', citation_id):
        errors.append("mathematical_formula")

    # Check for various Unicode dash characters (including U+2011 non-breaking hyphen)
    unicode_dashes = ['\u2011', '\u2013', '\u2014', '\u2212', '\u2010', '\u2012', '\u2015']
    has_unicode_dash = any(dash in citation_id for dash in unicode_dashes)
    if has_unicode_dash:
        errors.append("unicode_dash")

    # Check for whitespace issues
    if citation_id != citation_id.strip():
        errors.append("leading_trailing_whitespace")

    # Normalize all Unicode dashes to hyphen
    normalized = citation_id
    for dash in unicode_dashes:
        normalized = normalized.replace(dash, '-')
    normalized = normalized.strip()

    # Check if normalized version would match
    if normalized in valid_ids:
        errors.append("fixable_by_normalization")

    # Check if it looks like a chunk ID format but doesn't exist
    if re.match(r'^[a-z]+-\d{3}$', normalized):
        errors.append("nonexistent_chunk_id")

    # Check for repeated IDs
    if len(citation_id.split()) > 1:
        errors.append("multiple_ids")

    return errors if errors else ["unknown"]

def main():
    data_dir = Path(__file__).parent.parent / "backend" / "data" / "evaluation"
    experiments_file = data_dir / "prompt_experiments-groq.json"

    with open(experiments_file, 'r', encoding='utf-8') as f:
        data = json.load(f)

    error_categories = defaultdict(list)
    all_invalid_citations = []
    fixable_count = 0
    unfixable_count = 0

    for exp in data.get("experiments", []):
        citation_validation = exp.get("citation_validation") or {}
        invalid_ids = citation_validation.get("invalid_ids", [])
        source_chunk_ids = set(exp.get("source_chunk_ids", []))

        for invalid_id in invalid_ids:
            errors = classify_citation_error(invalid_id, source_chunk_ids)
            all_invalid_citations.append({
                "experiment_id": exp.get("experiment_id"),
                "question": exp.get("question"),
                "strategy": exp.get("strategy"),
                "invalid_id": invalid_id,
                "errors": errors,
                "fixable": "fixable_by_normalization" in errors
            })

            for error in errors:
                error_categories[error].append(invalid_id)

            if "fixable_by_normalization" in errors:
                fixable_count += 1
            else:
                unfixable_count += 1

    # Print summary
    print("=== Citation Error Analysis ===")
    print(f"\nTotal invalid citations: {len(all_invalid_citations)}")
    print(f"Fixable by normalization: {fixable_count}")
    print(f"Unfixable: {unfixable_count}")

    print("\n=== Error Categories ===")
    for category, citations in sorted(error_categories.items()):
        print(f"\n{category}: {len(citations)}")
        for cit in citations[:5]:  # Show first 5 examples
            print(f"  - {cit}")
        if len(citations) > 5:
            print(f"  ... and {len(citations) - 5} more")

    # Save detailed report
    output_file = data_dir / "citation_error_analysis.json"
    with open(output_file, 'w', encoding='utf-8') as f:
        json.dump({
            "summary": {
                "total_invalid": len(all_invalid_citations),
                "fixable": fixable_count,
                "unfixable": unfixable_count
            },
            "error_categories": {k: len(v) for k, v in error_categories.items()},
            "detailed_errors": all_invalid_citations
        }, f, indent=2, ensure_ascii=False)

    print(f"\nDetailed report saved to: {output_file}")

if __name__ == "__main__":
    main()
