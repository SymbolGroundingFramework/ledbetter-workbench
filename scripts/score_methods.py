"""Score the ANALYZE-at-scale design space. Deterministic, no network.

Run: py -3.12 scripts/score_methods.py
Writes: docs/analyze-methods.csv and prints a ranked markdown table.
"""
from __future__ import annotations

import csv
from pathlib import Path

WEIGHTS = {  # sum 1.00
    "recall": 0.25,      # finds synonyms and conflicts that matter
    "ground": 0.20,      # every claim traceable to a verbatim quote
    "cost": 0.15,        # calls and tokens per 1,000 files (5 = cheap)
    "latency": 0.10,     # wall clock at 1,000 files
    "scale": 0.15,       # stays bounded as files and terms grow
    "det": 0.05,         # same corpus -> same result
    "incr": 0.05,        # re-run after a small change is cheap
    "risk": 0.05,        # inverse of implementation risk
}

# name, group, recall, ground, cost, latency, scale, det, incr, risk
METHODS = [
    ("Single mega-prompt", "prompt", 4, 3, 4, 5, 1, 3, 1, 4),
    ("One call per file", "prompt", 3, 4, 2, 2, 1, 4, 2, 4),
    ("Fixed chunks, no overlap", "prompt", 2, 4, 3, 3, 4, 4, 3, 5),
    ("Fixed chunks with overlap", "prompt", 3, 4, 3, 3, 4, 4, 3, 5),
    ("Structure-aware units (DDL/email/ticket/code)", "prompt", 4, 5, 3, 3, 5, 5, 4, 4),
    ("Multi-file shard packing", "prompt", 3, 4, 4, 4, 5, 5, 4, 4),
    ("Constrained JSON output", "prompt", 3, 5, 5, 5, 5, 5, 4, 4),
    ("Per-file summary then global synthesis", "reduce", 3, 2, 2, 2, 2, 3, 2, 3),
    ("Hierarchical tree reduce", "reduce", 3, 2, 1, 1, 4, 3, 2, 2),
    ("Register-mediated reduction", "reduce", 4, 5, 4, 4, 5, 5, 4, 4),
    ("Graph community detection then per-cluster LLM", "reduce", 4, 3, 3, 4, 4, 3, 3, 2),
    ("Lexical blocking + LLM adjudication", "candidates", 3, 5, 5, 5, 5, 5, 5, 4),
    ("Definition-text blocking", "candidates", 4, 4, 5, 5, 5, 5, 5, 4),
    ("BM25 top-k retrieval per term", "candidates", 3, 4, 5, 5, 5, 5, 5, 3),
    ("Embedding blocking + ANN", "candidates", 5, 4, 4, 4, 5, 4, 4, 2),
    ("Structural DDL signatures (FK/table shape)", "candidates", 2, 5, 5, 5, 5, 5, 5, 3),
    ("Schema-shape cross-system matching", "candidates", 2, 5, 5, 5, 5, 5, 4, 3),
    ("LLM synonym expansion per cluster", "recall", 4, 3, 3, 3, 4, 4, 3, 3),
    ("Department/system sweep", "recall", 5, 4, 3, 3, 4, 4, 2, 4),
    ("Abbreviation and lexicon expansion", "recall", 4, 5, 5, 5, 5, 5, 5, 5),
    ("Code identifier usage mining (AST/regex)", "recall", 3, 5, 5, 5, 4, 5, 4, 3),
    ("Email thread and header aware extraction", "recall", 4, 4, 4, 4, 5, 4, 3, 3),
    ("Ticket field and label aware extraction", "recall", 4, 4, 4, 4, 5, 4, 3, 3),
    ("Same-name different-definition conflict detector", "conflict", 4, 5, 5, 5, 5, 5, 5, 5),
    ("Confidence cascade: rules then LLM for gray zone", "cost", 3, 5, 5, 5, 5, 4, 5, 4),
    ("Active learning on uncertain pairs", "cost", 4, 4, 4, 4, 4, 4, 3, 2),
    ("Multi-model voting on gray zone", "cost", 4, 4, 2, 2, 4, 4, 3, 3),
    ("Ruling cache keyed by normalized pair", "cost", 3, 5, 5, 5, 5, 5, 5, 5),
    ("Incremental analysis by file hash", "cost", 3, 5, 5, 5, 5, 5, 5, 4),
    ("MinHash near-duplicate collapse", "cost", 3, 4, 5, 5, 5, 5, 4, 4),
    ("Priority sampling of prose files by yield", "cost", 3, 4, 5, 5, 5, 4, 4, 4),
    ("Coverage accounting (analyzed vs total)", "cost", 3, 5, 5, 5, 5, 5, 4, 5),
    ("Token-budget governor with hard ceiling", "cost", 3, 5, 5, 5, 5, 5, 5, 5),
    ("Streaming partial results", "ops", 3, 4, 5, 5, 5, 5, 4, 3),
    ("Parallel workers with adaptive backoff", "ops", 3, 4, 5, 3, 5, 5, 5, 4),
    ("Human queue with LLM pre-ranking", "ops", 3, 5, 2, 2, 5, 4, 4, 4),
]


def score(row) -> float:
    values = dict(zip(("recall", "ground", "cost", "latency", "scale", "det",
                       "incr", "risk"), row[2:]))
    return round(sum(values[k] * w for k, w in WEIGHTS.items()), 2)


def main() -> None:
    ranked = sorted(((score(r), r) for r in METHODS), key=lambda p: -p[0])
    out = Path("docs")
    out.mkdir(exist_ok=True)
    with (out / "analyze-methods.csv").open("w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(["rank", "method", "group", "recall", "ground", "cost",
                         "latency", "scale", "determinism", "incremental", "risk",
                         "weighted"])
        for index, (value, row) in enumerate(ranked, start=1):
            writer.writerow([index, *row, value])
    lines = ["| # | Method | Group | Score |", "|---|---|---|---|"]
    for index, (value, row) in enumerate(ranked, start=1):
        lines.append(f"| {index} | {row[0]} | {row[1]} | {value:.2f} |")
    print("\n".join(lines))
    print(f"\n{len(METHODS)} methods scored; weights sum {sum(WEIGHTS.values()):.2f}")


if __name__ == "__main__":
    main()
