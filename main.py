"""Command-line interface for GroundCheck."""

import argparse
import json
from pathlib import Path

from checker import evaluate


ROOT = Path(__file__).resolve().parent


def main() -> None:
    parser = argparse.ArgumentParser(description="Check answer claims against a reference.")
    parser.add_argument("--reference", type=Path, help="UTF-8 reference file")
    parser.add_argument("--answer", type=Path, help="UTF-8 answer file")
    parser.add_argument("--demo", action="store_true", help="Run all fictional examples")
    parser.add_argument("--json", action="store_true", help="Print JSON reports")
    args = parser.parse_args()
    if args.demo and (args.reference or args.answer):
        parser.error("--demo cannot be combined with file inputs")
    if not args.demo and not (args.reference and args.answer):
        parser.error("provide both --reference and --answer, or use --demo")
    pairs = [(ROOT / "examples/policy.txt", ROOT / f"examples/{name}.txt")
             for name in ("supported", "unsupported", "answer")] if args.demo else [(args.reference, args.answer)]
    try:
        reports = [evaluate(reference.read_text(encoding="utf-8"), answer.read_text(encoding="utf-8"))
                   for reference, answer in pairs]
    except (OSError, UnicodeError, ValueError) as error:
        parser.error(str(error))
    if args.json:
        print(json.dumps(reports if args.demo else reports[0], indent=2, ensure_ascii=False))
        return
    for report in reports:
        print(f"\n{report['overall_verdict']} | Support ratio: {report['groundedness_score']}")
        for claim in report["claims"]:
            print(f"{claim['claim_id']}. [{claim['verdict']}] {claim['claim']}")
            print(f"   Evidence: {claim['evidence'] or 'None'}")
            print(f"   {claim['reason']}")


if __name__ == "__main__":
    main()
