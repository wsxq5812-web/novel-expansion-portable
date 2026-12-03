"""Validate supplied record links and explicit protection; do not judge prose quality.

Adapted from the Drive NE-1.6.10 check_candidate CLI for the plugin's unchanged
NE-1.0 record format. This command reads files and writes no manuscript or record.
"""
from pathlib import Path
import argparse
import json
import sys

from contract import (
    VERSION, check_candidate, check_receipt, check_review, load_json, plugin_version,
)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("canonical", type=Path)
    parser.add_argument("candidate", type=Path)
    parser.add_argument("--review", type=Path)
    parser.add_argument("--receipt", type=Path)
    args = parser.parse_args(argv)

    canonical = load_json(args.canonical)
    candidate = load_json(args.candidate)
    check_candidate(canonical, candidate)
    validated = ["canonical", "candidate"]

    review = load_json(args.review) if args.review is not None else None
    if args.review is not None:
        check_review(canonical, candidate, review)
        validated.append("review")
    if args.receipt is not None:
        receipt = load_json(args.receipt)
        check_receipt(canonical, receipt, candidate, review)
        validated.append("receipt")

    print(json.dumps({
        "contract": "PASS",
        "validated_records": validated,
        "record_format": VERSION,
        "plugin_version": plugin_version(),
        "automated_literary_review": False,
    }, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (ValueError, OSError) as exc:
        print(f"RECORD CONTRACT FAIL: {exc}", file=sys.stderr)
        raise SystemExit(1)
