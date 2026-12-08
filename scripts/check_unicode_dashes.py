#!/usr/bin/env python3
"""Check actual Unicode code points in invalid citations."""
import json
from pathlib import Path

def main():
    data_dir = Path(__file__).parent.parent / "backend" / "data" / "evaluation"
    experiments_file = data_dir / "prompt_experiments-groq.json"

    with open(experiments_file, 'r', encoding='utf-8') as f:
        data = json.load(f)

    print("=== Unicode Dash Analysis ===\n")

    for exp in data.get("experiments", []):
        citation_validation = exp.get("citation_validation") or {}
        invalid_ids = citation_validation.get("invalid_ids", [])

        for invalid_id in invalid_ids:
            if '‑' in invalid_id or '–' in invalid_id or '—' in invalid_id:
                print(f"Invalid ID: {repr(invalid_id)}")
                for char in invalid_id:
                    if ord(char) > 127:
                        print(f"  {repr(char)} = U+{ord(char):04X} ({char})")
                print()

if __name__ == "__main__":
    main()
