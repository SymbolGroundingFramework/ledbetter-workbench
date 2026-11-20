"""Generate deterministic, referentially-integral OLTP fixtures at scale.

Three systems — ordering, inventory, cost-estimation — with real FK integrity so
every reference resolves. Deterministic by rule (column + row index), so re-runs
are byte-identical and idempotent. Some rows deliberately violate business rules
("shipped requires settled invoice") so guardrails have something to catch.

Usage: py -3.12 scripts/gen_oltp_fixtures.py --out demo_corpus/oltp --scale 1.0
"""
from __future__ import annotations

import argparse
import csv
import random
from pathlib import Path

FIRST = ["Pinnacle", "Crescent", "Westgate", "Northgate", "Atlas", "Summit",
         "Harbor", "Beacon", "Meridian", "Vantage", "Frontier", "Cascade"]
SECOND = ["Logistics", "Industries", "Works", "Supply", "Manufacturing",
          "Distribution", "Fabrication", "Materials", "Systems", "Group"]
PARTS = ["girder", "bolt", "panel", "valve", "pump", "cable", "sensor", "frame",
         "housing", "bearing", "seal", "actuator"]
WAREHOUSES = ["North", "South", "Central", "Port"]


def company(i: int) -> str:
    return f"{FIRST[i % len(FIRST)]} {SECOND[(i // len(FIRST)) % len(SECOND)]}"


def write(path: Path, header: list[str], rows: list[list]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(header)
        w.writerows(rows)


def gen_ordering(out: Path, rng: random.Random, n_customers: int,
                 n_products: int, n_orders: int, lines_per: int) -> None:
    customers = [[i, company(i), f"contact{i}@example.com",
                  ["prospect", "active", "churned"][i % 3],
                  f"2023-{(i % 12) + 1:02d}-{(i % 28) + 1:02d}"]
                 for i in range(1, n_customers + 1)]
    products = [[i, f"{PARTS[i % len(PARTS)]}-{i:03d}",
                 round(rng.uniform(5, 900), 2)] for i in range(1, n_products + 1)]
    orders, lines, oid = [], [], 0
    for o in range(1, n_orders + 1):
        oid += 1
        cid = rng.randint(1, n_customers)
        status = ["new", "confirmed", "invoiced", "shipped", "cancelled"][o % 5]
        settled = status in ("invoiced", "shipped")
        # ~8% violate the rule: shipped without a settled invoice.
        if status == "shipped" and o % 12 == 0:
            settled = False
        orders.append([oid, cid, f"2024-{(o % 12) + 1:02d}-{(o % 28) + 1:02d}",
                       status, 1 if settled else 0])
        for ln in range(1, rng.randint(1, lines_per) + 1):
            lines.append([oid, ln, rng.randint(1, n_products),
                          rng.randint(1, 40)])
    write(out / "ordering" / "customers.csv",
          ["customer_id", "customer_name", "email", "segment", "created_dt"],
          customers)
    write(out / "ordering" / "products.csv",
          ["product_id", "product_name", "unit_price"], products)
    write(out / "ordering" / "orders.csv",
          ["order_id", "customer_id", "order_dt", "status_cd", "invoice_settled"],
          orders)
    write(out / "ordering" / "order_lines.csv",
          ["order_id", "line_number", "product_id", "quantity"], lines)


def gen_inventory(out: Path, rng: random.Random, n_parts: int,
                  n_suppliers: int) -> None:
    suppliers = [[i, company(i) + " Supply", f"sales{i}@example.com"]
                 for i in range(1, n_suppliers + 1)]
    parts = [[i, f"{PARTS[i % len(PARTS)]}-{i:03d}",
              rng.randint(1, n_suppliers)] for i in range(1, n_parts + 1)]
    stock = []
    for p in range(1, n_parts + 1):
        for w in WAREHOUSES:
            if (p + len(w)) % 3:  # most parts in most warehouses
                stock.append([p, w, rng.randint(0, 500)])
    write(out / "inventory" / "suppliers.csv",
          ["supplier_id", "supplier_name", "email"], suppliers)
    write(out / "inventory" / "parts.csv",
          ["part_id", "part_name", "supplier_id"], parts)
    write(out / "inventory" / "stock_levels.csv",
          ["part_id", "warehouse", "quantity"], stock)


def gen_estimating(out: Path, rng: random.Random, n_projects: int,
                   n_estimates: int) -> None:
    projects = [[i, f"Project {company(i)}", f"2024-{(i % 12) + 1:02d}-01"]
                for i in range(1, n_projects + 1)]
    rates = [[r, PARTS[r % len(PARTS)], round(rng.uniform(40, 180), 2)]
             for r in range(1, len(PARTS) + 1)]
    estimates, lines = [], []
    for e in range(1, n_estimates + 1):
        pid = rng.randint(1, n_projects)
        status = ["draft", "submitted", "approved", "rejected"][e % 4]
        estimates.append([e, pid, f"2024-{(e % 12) + 1:02d}-{(e % 28) + 1:02d}",
                          status])
        for ln in range(1, rng.randint(1, 6) + 1):
            lines.append([e, ln, rng.randint(1, len(PARTS)),
                          rng.randint(1, 200)])
    write(out / "estimating" / "projects.csv",
          ["project_id", "project_name", "start_dt"], projects)
    write(out / "estimating" / "rate_cards.csv",
          ["rate_id", "part_name", "hourly_rate"], rates)
    write(out / "estimating" / "estimates.csv",
          ["estimate_id", "project_id", "estimate_dt", "status_cd"], estimates)
    write(out / "estimating" / "estimate_lines.csv",
          ["estimate_id", "line_number", "part_id", "hours"], lines)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="demo_corpus/oltp")
    ap.add_argument("--scale", type=float, default=1.0)
    ap.add_argument("--seed", type=int, default=42)
    args = ap.parse_args()
    out = Path(args.out)
    rng = random.Random(args.seed)
    s = args.scale
    gen_ordering(out, rng, int(400 * s), int(120 * s), int(4000 * s), 4)
    gen_inventory(out, rng, int(300 * s), int(40 * s))
    gen_estimating(out, rng, int(150 * s), int(2000 * s))
    counts = {p.name: sum(1 for _ in p.open(encoding="utf-8")) - 1
              for p in out.rglob("*.csv")}
    for name, n in sorted(counts.items()):
        print(f"  {name:22} {n:>7,} rows")
    print(f"total: {sum(counts.values()):,} rows across {len(counts)} files")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
