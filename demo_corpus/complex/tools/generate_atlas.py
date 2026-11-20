"""Generate the Calhoun Industrial Group test corpus.

Deterministic synthetic data. Creates:
  atlas.db                 ~200k rows across 30 tables
  atlas_ddl.sql            flattened DDL used for the database
  samples/*.csv            a few exported samples
  emails/*.mbox            correspondence with naming drift
  tickets/*.json           Jira-style exports
  code/*.py,*.java,*.cs    application code with comments
  documents/*.md           policy and glossary pages
  glossaries/*.csv         enterprise glossary

Run from the repository root:
    py -3.12 corpus/atlas/tools/generate_atlas.py
"""
from __future__ import annotations

import csv
import random
import re
import sqlite3
from datetime import date, datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / "atlas.db"
SEED = 42
random.seed(SEED)

FIRST = ["Avery", "Jordan", "Morgan", "Riley", "Casey", "Taylor", "Cameron", "Drew",
         "Reese", "Skyler", "Parker", "Quinn", "Rowan", "Sage", "Emerson", "Hayden"]
LAST = ["Okafor", "Chen", "Patel", "Reyes", "Whitfield", "Alvarez", "Nguyen", "Silva",
        "Kowalski", "Mbeki", "Fischer", "Dubois", "Rossi", "Haddad", "Nakamura", "Olsen"]
COMPANY = ["Northwind", "Cascade", "Northline", "Ironwood", "Blue Harbor", "Summit",
           "Redwood", "Lakeside", "Granite Bay", "Copperfield", "Riverside", "Highland",
           "Beacon", "Crescent", "Pioneer", "Sterling", "Vista", "Harbor", "Keystone",
           "Atlas", "Pinnacle", "Fairview", "Westgate", "Clearpath", "Oakline"]
SUFFIX = ["Industries", "Logistics", "Manufacturing", "Retail Group", "Services",
          "Holdings", "Partners", "Systems", "Works", "Supply"]
CITY = ["Columbus", "Austin", "Denver", "Portland", "Nashville", "Raleigh", "Boise",
        "Tampa", "Kansas City", "Salt Lake City", "Richmond", "Omaha"]
PRODUCT = ["Industrial Pump", "Steel Valve", "Copper Fitting", "Hydraulic Hose",
           "Bearing Assembly", "Conveyor Belt", "Safety Harness", "Control Panel",
           "Pressure Gauge", "Filter Cartridge", "Motor Coupling", "Gear Reducer"]
CATEGORY = ["Pumps", "Valves", "Fittings", "Hose", "Bearings", "Conveyors",
            "Safety", "Controls", "Instrumentation", "Filtration", "Drives", "Power"]
STATUS = ["open", "allocated", "shipped", "invoiced", "cancelled"]


def iso(d: date) -> str:
    return d.isoformat()


def rand_date(start: date = date(2019, 1, 1), days: int = 2400) -> date:
    return start + timedelta(days=random.randrange(days))


def person() -> str:
    return f"{random.choice(FIRST)} {random.choice(LAST)}"


def company() -> str:
    return f"{random.choice(COMPANY)} {random.choice(SUFFIX)}"


def email(name: str, domain: str = "example.com") -> str:
    return name.lower().replace(" ", ".").replace("'", "") + "@" + domain


def ddl_text() -> str:
    chunks = []
    for path in sorted((ROOT / "domains").rglob("schema.sql")):
        text = path.read_text(encoding="utf-8")
        text = re.sub(r"CREATE SCHEMA IF NOT EXISTS \w+;", "", text)
        for schema in ("core", "crm", "marketing", "erp", "product",
                       "warehouse", "hr", "support", "finance"):
            text = re.sub(rf"\b{schema}\.", "", text)
        chunks.append(text)
    return "\n".join(chunks)


def build_schema(conn: sqlite3.Connection) -> None:
    conn.executescript(ddl_text())


def insert(conn, table, cols, rows):
    placeholders = ",".join("?" for _ in cols)
    conn.executemany(f"INSERT INTO {table} ({','.join(cols)}) VALUES ({placeholders})", rows)


def main() -> None:
    if DB.exists():
        DB.unlink()
    conn = sqlite3.connect(DB)
    build_schema(conn)

    units = [
        (1, "CAL-IND", "Atlas Industrial", "Manufacturing", "Midwest", True),
        (2, "CAL-RET", "Atlas Retail", "Retail", "National", True),
        (3, "CAL-SVC", "Atlas Services", "Services", "Southeast", True),
        (4, "CAL-LOG", "Atlas Logistics", "Logistics", "Gulf", True),
        (5, "CAL-ENE", "Atlas Energy", "Energy", "West", True),
        (6, "CAL-DIG", "Atlas Digital", "Digital", "Remote", True),
    ]
    insert(conn, "business_unit",
           ["business_unit_id", "unit_code", "unit_name", "segment", "region", "is_active"],
           units)

    customers = []
    for i in range(1, 3001):
        name = company()
        customers.append((i, name, random.choice(["prospect", "active", "active", "churned"]),
                          email(name) if random.random() > 0.08 else None,
                          f"555-{random.randrange(100,999)}-{random.randrange(1000,9999)}"
                          if random.random() > 0.15 else None,
                          random.randrange(1, 7), iso(rand_date()), random.random() < 0.04))
    insert(conn, "customer",
           ["cust_id", "cust_nm", "cust_type", "email", "phone", "business_unit_id",
            "created_dt", "credit_hold"], customers)

    contacts = []
    for i in range(1, 5001):
        cid = random.randrange(1, 3001)
        nm = person()
        contacts.append((i, cid, nm.split()[0], nm.split()[1],
                         email(nm), f"555-{random.randrange(100,999)}-{random.randrange(1000,9999)}",
                         random.choice(["Buyer", "Manager", "Director", "Engineer", "Analyst"])))
    insert(conn, "contact",
           ["contact_id", "cust_id", "first_name", "last_name", "email", "phone", "role_title"],
           contacts)

    leads = []
    for i in range(1, 2501):
        nm = company()
        leads.append((i, nm, person(), email(nm),
                      random.choice(["web", "event", "referral", "cold_call", "partner"]),
                      random.choice(["new", "working", "qualified", "converted", "dead"]),
                      iso(rand_date())))
    insert(conn, "lead",
           ["lead_id", "company_nm", "contact_nm", "email", "source_cd", "status_cd", "created_dt"],
           leads)

    campaigns = []
    for i in range(1, 61):
        campaigns.append((i, f"Campaign {i:02d} - {random.choice(['Spring','Fall','Renewal','Launch'])}",
                          random.choice(["email", "paid_search", "social", "event", "webinar"]),
                          iso(rand_date()), iso(rand_date()), round(random.uniform(5000, 90000), 2)))
    insert(conn, "campaign",
           ["campaign_id", "campaign_nm", "channel_cd", "start_dt", "end_dt", "budget_amt"],
           campaigns)

    segments = []
    for i in range(1, 21):
        segments.append((i, f"Segment {i:02d}",
                         random.choice(["industry", "region", "behavior", "lifecycle"]),
                         "criteria text for the audience"))
    insert(conn, "segment",
           ["segment_id", "segment_nm", "segment_type", "criteria_txt"], segments)

    opps = []
    for i in range(1, 1201):
        opps.append((i, random.randrange(1, 3001), random.randrange(1, 61),
                     f"Opportunity {i:04d}", random.choice(["qualify", "propose", "negotiate", "won", "lost"]),
                     round(random.uniform(1000, 750000), 2), iso(rand_date())))
    insert(conn, "opportunity",
           ["opp_id", "cust_id", "campaign_id", "opp_name", "stage_cd", "amount", "close_dt"],
           opps)

    members = []
    for i in range(1, 20001):
        cid = random.randrange(1, 3001)
        members.append((i, random.randrange(1, 61), f"C-{cid:05d}",
                        customers[cid - 1][1], random.randrange(1, 21), iso(rand_date()),
                        random.choice(["sent", "open", "click", "reply", "unsubscribe"])))
    insert(conn, "campaign_member",
           ["member_id", "campaign_id", "client_key", "client_name", "segment_id", "sent_dt", "response_cd"],
           members)

    events = []
    for i in range(1, 30001):
        events.append((i, random.randrange(1, 61), f"C-{random.randrange(1,3001):05d}",
                       random.choice(["send", "open", "click", "bounce", "unsubscribe"]),
                       f"{iso(rand_date())}T{random.randrange(0,24):02d}:00:00",
                       random.choice(["desktop", "mobile", "tablet"])))
    insert(conn, "email_event",
           ["event_id", "campaign_id", "client_key", "event_type", "event_dt", "device_type"],
           events)

    visits = []
    for i in range(1, 25001):
        visits.append((i, f"C-{random.randrange(1,3001):05d}",
                       f"{iso(rand_date())}T{random.randrange(0,24):02d}:00:00",
                       random.choice(["/", "/products", "/pricing", "/contact", "/resources"]),
                       random.randrange(1, 20), random.choice(["organic", "paid", "email", "direct"]),
                       random.random() < 0.06))
    insert(conn, "web_visit",
           ["visit_id", "client_key", "visit_dt", "landing_page", "page_views", "source_cd", "converted"],
           visits)

    categories = [(i, CATEGORY[i - 1], None, "Industrial") for i in range(1, 13)]
    categories += [(i, f"Subcategory {i}", random.randrange(1, 13), "Industrial") for i in range(13, 41)]
    insert(conn, "product_category",
           ["category_id", "category_nm", "parent_category_id", "segment"], categories)

    products = []
    for i in range(1, 801):
        nm = f"{random.choice(PRODUCT)} {random.choice(['100','200','300','500'])}"
        products.append((i, f"AT-{i:05d}", nm, random.randrange(1, 41),
                         round(random.uniform(5, 2500), 2), random.choice(["EA", "BOX", "FT"]),
                         random.random() > 0.05, iso(rand_date())))
    insert(conn, "product",
           ["product_id", "sku", "prod_nm", "category_id", "unit_price", "uom", "is_active", "launched_dt"],
           products)

    suppliers = []
    for i in range(1, 401):
        nm = company()
        suppliers.append((i, nm, random.choice(["manufacturer", "distributor", "service", "logistics"]),
                          random.choice(["US", "CA", "MX", "DE", "JP"]), random.random() < 0.8))
    insert(conn, "supplier",
           ["supplier_id", "supplier_nm", "supplier_type", "country_cd", "is_approved"],
           suppliers)

    warehouses = [(i, f"WH-{i:03d}", f"Warehouse {i}", random.choice(CITY),
                   random.choice(["Midwest", "South", "West", "East"]), True) for i in range(1, 16)]
    insert(conn, "warehouse",
           ["warehouse_id", "warehouse_cd", "warehouse_nm", "city", "region", "is_active"],
           warehouses)

    inv = []
    seen_inv = set()
    while len(inv) < 4000:
        wh = random.randrange(1, 16)
        prod = random.randrange(1, 801)
        if (wh, prod) in seen_inv:
            continue
        seen_inv.add((wh, prod))
        inv.append((len(inv) + 1, wh, prod,
                    round(random.uniform(0, 5000), 2), round(random.uniform(10, 500), 2),
                    iso(rand_date())))
    insert(conn, "inventory",
           ["inventory_id", "warehouse_id", "product_id", "qty_on_hand", "reorder_point", "last_count_dt"], inv)

    orders = []
    for i in range(1, 8001):
        orders.append((i, random.randrange(1, 3001), iso(rand_date()),
                       random.choice(STATUS), random.randrange(1, 16),
                       round(random.uniform(100, 90000), 2), random.choice(["USD", "USD", "CAD"])))
    insert(conn, "sales_order",
           ["order_id", "customer_id", "order_dt", "status_cd", "warehouse_id", "total_amt", "currency_cd"],
           orders)

    lines = []
    for i in range(1, 25001):
        oid = random.randrange(1, 8001)
        pid = random.randrange(1, 801)
        qty = round(random.uniform(1, 50), 2)
        price = products[pid - 1][4]
        lines.append((i, oid, pid, qty, price, round(qty * price, 2), round(random.uniform(0, 15), 2)))
    insert(conn, "order_line",
           ["line_id", "order_id", "product_id", "qty", "unit_price", "ext_amt", "discount_pct"], lines)

    invoices = []
    for i in range(1, 8001):
        invoices.append((i, random.randrange(1, 3001), random.randrange(1, 8001),
                         iso(rand_date()), iso(rand_date()), round(random.uniform(100, 90000), 2),
                         round(random.uniform(0, 7000), 2),
                         random.choice(["draft", "posted", "paid", "void"])))
    insert(conn, "sales_invoice",
           ["invoice_id", "customer_id", "order_id", "invoice_dt", "due_dt", "invoice_amt", "tax_amt", "status_cd"],
           invoices)

    depts = []
    for i in range(1, 31):
        depts.append((i, f"{random.choice(CATEGORY)} Department", random.randrange(1, 7),
                      random.randrange(1, 61), random.randrange(1, 701)))
    insert(conn, "department",
           ["dept_id", "dept_nm", "business_unit_id", "cost_center_id", "manager_id"], depts)

    positions = []
    for i in range(1, 81):
        positions.append((i, f"{random.choice(['Senior','Lead','Staff','Principal'])} {random.choice(CATEGORY)} Role",
                          random.choice(["engineering", "sales", "operations", "finance", "hr", "it", "marketing"]),
                          random.choice(["G7", "G8", "G9", "G10"])))
    insert(conn, "position",
           ["position_id", "position_nm", "job_family", "grade_cd"], positions)

    employees = []
    for i in range(1, 701):
        employees.append((i, person(), random.randrange(1, 31), random.randrange(1, 81),
                          random.randrange(1, 7), iso(rand_date()),
                          iso(rand_date()) if random.random() < 0.1 else None,
                          round(random.uniform(45000, 185000), 2), random.randrange(1, 701)))
    insert(conn, "employee",
           ["emp_id", "emp_nm", "dept_id", "position_id", "business_unit_id", "hire_dt",
            "termination_dt", "salary_amt", "manager_id"], employees)

    payroll = []
    pid = 1
    for period in range(12):
        end = date(2024, 1, 31) + timedelta(days=30 * period)
        for e in employees:
            gross = e[7] / 12
            tax = gross * 0.24
            payroll.append((pid, e[0], iso(end), round(gross, 2), round(tax, 2), round(gross - tax, 2)))
            pid += 1
    insert(conn, "payroll_run",
           ["payroll_id", "emp_id", "pay_period_end", "gross_amt", "tax_amt", "net_amt"], payroll)

    timeoff = []
    for i in range(1, 3001):
        start = rand_date()
        timeoff.append((i, random.randrange(1, 701),
                        random.choice(["vacation", "sick", "parental", "bereavement"]),
                        iso(start), iso(start + timedelta(days=random.randrange(1, 10))),
                        round(random.uniform(4, 40), 2), random.random() < 0.9))
    insert(conn, "time_off",
           ["time_off_id", "emp_id", "leave_type", "start_dt", "end_dt", "hours", "approved"], timeoff)

    slas = [(i, f"SLA {p}", p, 4 if p == "P1" else 8 if p == "P2" else 24,
             24 if p == "P1" else 48 if p == "P2" else 72)
            for i, p in enumerate(["P1", "P2", "P3", "P4"] * 3, 1)]
    insert(conn, "sla_policy",
           ["sla_id", "policy_nm", "priority_cd", "response_hours", "resolution_hours"], slas)

    tickets = []
    for i in range(1, 6001):
        cid = random.randrange(1, 3001)
        opened = f"{iso(rand_date())}T{random.randrange(0,24):02d}:00:00"
        tickets.append((i, cid, customers[cid - 1][1], f"Issue with {random.choice(PRODUCT)}",
                        random.choice(["P1", "P2", "P3", "P4"]),
                        random.choice(["new", "open", "pending", "resolved", "closed"]),
                        opened, None, random.randrange(1, 13)))
    insert(conn, "ticket",
           ["ticket_id", "acct_id", "account_name", "subject", "priority_cd", "status_cd",
            "opened_at", "closed_at", "sla_id"], tickets)

    interactions = []
    for i in range(1, 12001):
        interactions.append((i, random.randrange(1, 6001),
                             random.choice(["email", "phone", "chat", "portal"]),
                             f"{iso(rand_date())}T{random.randrange(0,24):02d}:00:00",
                             random.randrange(1, 701), "customer contacted support"))
    insert(conn, "interaction",
           ["interaction_id", "ticket_id", "channel_cd", "interaction_at", "agent_id", "notes"], interactions)

    ccs = [(i, f"CC-{i:03d}", f"Cost Center {i}", random.randrange(1, 7), random.randrange(1, 701))
           for i in range(1, 61)]
    insert(conn, "cost_center",
           ["cost_center_id", "cost_center_cd", "cost_center_nm", "business_unit_id", "manager_id"], ccs)

    gl = []
    for i in range(1, 20001):
        gl.append((i, random.randrange(1, 61), random.choice(["4000", "5000", "6100", "6200", "7000"]),
                   iso(rand_date()), round(random.uniform(10, 50000), 2),
                   random.choice(["debit", "credit"]), f"DOC-{random.randrange(1,99999):05d}"))
    insert(conn, "gl_entry",
           ["gl_id", "cost_center_id", "account_cd", "posting_dt", "amount", "debit_credit", "source_doc"], gl)

    ap = []
    for i in range(1, 4001):
        ap.append((i, random.randrange(1, 401), f"AP-{i:06d}", iso(rand_date()),
                   iso(rand_date()), round(random.uniform(100, 80000), 2),
                   random.choice(["received", "approved", "paid", "disputed"])))
    insert(conn, "ap_invoice",
           ["ap_invoice_id", "supplier_id", "invoice_no", "invoicedt", "due_dt", "amount", "status_cd"], ap)

    ar = []
    for i in range(1, 4001):
        ar.append((i, random.randrange(1, 3001), f"AR-{i:06d}", iso(rand_date()),
                   iso(rand_date()), round(random.uniform(100, 90000), 2), random.random() < 0.7))
    insert(conn, "ar_invoice",
           ["ar_invoice_id", "customer_id", "invoice_no", "inv_dt", "due_dt", "amount", "paid"], ar)

    conn.commit()
    counts = {}
    for (name,) in conn.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"):
        counts[name] = conn.execute(f"SELECT COUNT(*) FROM {name}").fetchone()[0]
    conn.close()

    (ROOT / "atlas_ddl.sql").write_text(ddl_text(), encoding="utf-8")
    print("wrote", DB)
    for name, n in counts.items():
        print(f"  {name:22s} {n:>7,d}")
    print("total rows", f"{sum(counts.values()):,}")


if __name__ == "__main__":
    main()
