"""Generate the Vantora multi-unit corpus.

Six sister units, each with an IT department and an operations/maintenance
department. Each department has its own database naming and definitions. The
same real-world concepts deliberately disagree, both between units and inside a
unit.
"""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GROUP = "vantora"
TODAY = "2026-11-10"

UNITS = {
    "boreworks": {
        "name": "Boreworks",
        "domain": "Tunnels",
        "asset_table": "tunnel_project",
        "asset_column": "tunnel_name",
        "ops": "operations",
        "ops_name": "Operations",
        "ops_domain": "Tunnels",
        "buyer": "client_name",
        "customer_def": "A party that commissions a tunnel drive.",
    },
    "railworks": {
        "name": "RailWorks",
        "domain": "Rail",
        "asset_table": "track_segment",
        "asset_column": "segment_name",
        "ops": "maintenance",
        "ops_name": "Maintenance",
        "ops_domain": "Rail",
        "buyer": "client_name",
        "customer_def": "A party that owns or operates track.",
    },
    "highwayworks": {
        "name": "HighwayWorks",
        "domain": "Highways",
        "asset_table": "road_project",
        "asset_column": "road_name",
        "ops": "estimating",
        "ops_name": "Estimating",
        "ops_domain": "Highways",
        "buyer": "account_name",
        "customer_def": "A party that awards a highway contract.",
    },
    "interchange": {
        "name": "InterchangeWorks",
        "domain": "Intersections",
        "asset_table": "intersection_project",
        "asset_column": "intersection_name",
        "ops": "design",
        "ops_name": "Design",
        "ops_domain": "Intersections",
        "buyer": "business_name",
        "customer_def": "A party that sponsors an intersection project.",
    },
    "spanworks": {
        "name": "SpanWorks",
        "domain": "Bridges",
        "asset_table": "bridge_asset",
        "asset_column": "bridge_name",
        "ops": "inspection",
        "ops_name": "Inspection",
        "ops_domain": "Bridges",
        "buyer": "account_name",
        "customer_def": "A party that owns or maintains a bridge.",
    },
    "haulworks": {
        "name": "HaulWorks",
        "domain": "Logistics",
        "asset_table": "load",
        "asset_column": "load_name",
        "ops": "dispatch",
        "ops_name": "Dispatch",
        "ops_domain": "Logistics",
        "buyer": "shipper_name",
        "customer_def": "A party that tenders freight.",
    },
}


def write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def scope(kind: str, name: str, system: str, parent: str,
          department: str = "", domain: str = "") -> str:
    lines = [f"kind: {kind}", f"name: {name}", f"system: {system}",
             f"parent: {parent}"]
    if department:
        lines.append(f"department: {department}")
    if domain:
        lines.append(f"domain: {domain}")
    return "\n".join(lines) + "\n"


def it_schema(unit: str) -> str:
    return f"""-- {UNITS[unit]['name']} IT: integration-owned schema.
CREATE TABLE customer (
    customer_id   INTEGER PRIMARY KEY,
    {UNITS[unit]['buyer']}  VARCHAR(120) NOT NULL,
    status        VARCHAR(20) NOT NULL
);

CREATE TABLE integration_job (
    job_id        INTEGER PRIMARY KEY,
    job_name      VARCHAR(120) NOT NULL,
    customer_id   INTEGER REFERENCES customer(customer_id),
    schedule      VARCHAR(40)
);
"""


def ops_schema(unit: str) -> str:
    u = UNITS[unit]
    return f"""-- {u['name']} {u['ops_name']}: local operational schema.
CREATE TABLE customer (
    customer_id   INTEGER PRIMARY KEY,
    {u['buyer']}  VARCHAR(120) NOT NULL,
    segment       VARCHAR(40)
);

CREATE TABLE {u['asset_table']} (
    {u['asset_table']}_id INTEGER PRIMARY KEY,
    {u['asset_column']}    VARCHAR(120) NOT NULL,
    customer_id            INTEGER REFERENCES customer(customer_id),
    status                 VARCHAR(20)
);
"""


def vocabulary(unit: str, dept: str) -> str:
    u = UNITS[unit]
    if dept == "it":
        customer = "A tenant record in the integration platform."
        holder = f"{u['name']} IT"
    else:
        customer = u["customer_def"]
        holder = f"{u['name']} {u['ops_name']}"
    return f"""# {u['name']} {dept} vocabulary

## Customer

- **Definition:** {customer}
  Holder: {holder} · {TODAY}

## Project

- **Definition:** A body of work with a budget and a delivery date.
  Holder: {holder} · {TODAY}

## Cost code

- **Definition:** The local budget code used to charge work.
  Holder: {holder} · {TODAY}
"""


def email(unit: str) -> str:
    u = UNITS[unit]
    return f"""From: {u['name']} IT <it@example.com>
To: {u['name']} {u['ops_name']} <ops@example.com>
Date: Tue, 10 Nov 2026 09:00:00 -0600
Subject: Customer naming conflict
Message-ID: <{unit}-customer-1@example.com>
Content-Type: text/plain; charset="utf-8"

IT records Customer as a tenant in the integration platform.
{u['ops_name']} records Customer as {u['customer_def'].lower()}
The two definitions are not the same. Do not merge them; decide the scope.
"""


def ticket(unit: str) -> str:
    u = UNITS[unit]
    return f"""{{
  "issues": [
    {{
      "key": "{unit[:3].upper()}-1",
      "summary": "Customer meaning differs between IT and {u['ops_name']}",
      "status": "Open",
      "description": "IT treats Customer as an integration tenant; {u['ops_name']} treats it as {u['customer_def'].lower()} Keep both scoped definitions until reviewed.",
      "labels": ["customer", "conflict", "it"]
    }}
  ]
}}
"""


def main() -> None:
    write(ROOT / "corpus.yaml", scope("group", "Vantora Infrastructure Group",
                                     GROUP, ""))
    unit_rows = []
    for unit, u in UNITS.items():
        write(ROOT / "systems" / unit / "scope.yaml",
              scope("business_unit", u["name"], unit, GROUP, domain=u["domain"]))
        for dept in ("it", u["ops"]):
            dept_dir = ROOT / "systems" / unit / "departments" / dept
            write(dept_dir / "scope.yaml",
                  scope("department", "IT" if dept == "it" else u["ops_name"],
                        unit, unit, dept,
                        "IT" if dept == "it" else u["ops_domain"]))
            write(dept_dir / "schema.sql",
                  it_schema(unit) if dept == "it" else ops_schema(unit))
            write(dept_dir / "documents" / "vocabulary.md", vocabulary(unit, dept))
            write(dept_dir / "email" / "customer_thread.eml", email(unit))
            write(dept_dir / "tickets" / "customer.json", ticket(unit))
        unit_rows.append(f"| {u['name']} | {u['domain']} | it, {u['ops']} |")
    write(ROOT / "README.md", f"""# Vantora Infrastructure Group corpus

Six sister units, each with an IT department and a local operations department.
Every department has its own schema and definitions. Customer, project, and cost
code deliberately conflict across scopes, including inside one unit.

| Unit | Domain | Departments |
|---|---|---|
{chr(10).join(unit_rows)}

Run:

```powershell
lb ingest corpus/vantora
lb discover --out out/vantora
lb systems --out out/vantora
```

Expected: 12 department scopes, 24 tables, and cross-scope Customer links that
remain proposals, not merges.
""")


if __name__ == "__main__":
    main()
