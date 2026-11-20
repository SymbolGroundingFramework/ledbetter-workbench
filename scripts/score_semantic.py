"""Grade the semantic fixture corpus. Exit 1 when an expectation fails.

Usage:
    py -3.12 scripts/score_semantic.py
    py -3.12 scripts/score_semantic.py --json out/semantic.json
"""
from __future__ import annotations

import argparse
import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from ledbetter.benchmark import evaluate  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--corpus", default=str(ROOT / "benchmarks" / "semantic" / "corpus"))
    parser.add_argument("--expected", default=str(ROOT / "benchmarks" / "semantic" / "expected.json"))
    parser.add_argument("--out", default=str(ROOT / "runs" / "semantic"))
    parser.add_argument("--json", default="", help="also write the report here")
    args = parser.parse_args()

    work = Path(tempfile.mkdtemp(prefix="lb-semantic-"))
    report = evaluate(args.corpus, args.expected, work / "studio.db", args.out)
    for case in report["cases"]:
        mark = "PASS" if case["ok"] else "FAIL"
        print(f"{mark}  {case['case']:<22} {case['detail']}")
    print(f"\n{report['counts']['passed']}/{report['counts']['cases']} checks passed")
    if args.json:
        Path(args.json).write_text(json.dumps(report, indent=2), encoding="utf-8")
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
