"""Trace where a belief came from: claim -> span -> source -> activity -> agent.

Usage:
    py -3.12 scripts/prov_audit.py --db demo/studio.db --term customer
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from ledbetter.prov import forward, trace  # noqa: E402
from ledbetter.store import Store  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", default="studio.db")
    parser.add_argument("--term", required=True)
    args = parser.parse_args()
    store = Store(args.db)
    try:
        rows = trace(store, args.term)
    finally:
        store.close()
    if not rows:
        print(f"no claims match {args.term!r}")
        return 1
    for row in rows:
        print(f"{row['term']}\n"
              f"  claim    {row['claim']}\n"
              f"  span     {row['span']}\n"
              f"  source   {row['source']}\n"
              f"  activity {row['activity']}\n"
              f"  agent    {row['agent']}\n"
              f"  at       {row['at'] or 'unknown'}")
    restart = Store(args.db)
    try:
        derived = forward(restart, args.term)
    finally:
        restart.close()
    if derived:
        print("\nderived proposals:")
        for row in derived:
            print(f"  {row['a']} <-> {row['b']} [{row['relation']}, "
                  f"{row['status']}] {row['proposal']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
