"""Ledbetter Studio (the Studio half of Ledbetter Workbench) screen renderer — deterministic PIL, real system TTFs.

The browser font stack on this machine substitutes a serif fallback for
every family, so HTML->PNG is not usable for mockups. PIL loads the TTF
directly and renders the design faithfully.

Run: py -3.12 render_pil.py
"""
from PIL import Image, ImageDraw, ImageFont

S = 2
W, H = 1440, 900

BG = (11, 15, 20)
PANEL = (17, 24, 35)
PANEL2 = (13, 20, 30)
BORDER = (30, 42, 58)
BORDER2 = (22, 32, 45)
TEXT = (220, 230, 242)
MUTED = (139, 160, 184)
DIM = (95, 115, 136)
ACCENT = (77, 163, 255)
ACCENT2 = (31, 111, 235)
GREEN = (63, 185, 80)
GREEN_BG = (18, 50, 29)
AMBER = (210, 153, 34)
AMBER_BG = (58, 45, 18)
RED = (248, 81, 73)
RED_BG = (61, 29, 29)
PURPLE = (163, 113, 247)

REG = r"C:\Windows\Fonts\calibri.ttf"
BOLD = r"C:\Windows\Fonts\calibrib.ttf"
MONO = r"C:\Windows\Fonts\consola.ttf"
_cache = {}


def F(size, bold=False, mono=False):
    key = (round(size, 1), bold, mono)
    if key not in _cache:
        path = MONO if mono else (BOLD if bold else REG)
        _cache[key] = ImageFont.truetype(path, int(size * S))
    return _cache[key]


def tw(d, s, size, bold=False, mono=False):
    return d.textlength(s, font=F(size, bold, mono)) / S


def tx(d, x, y, s, size=13, color=TEXT, bold=False, mono=False, anchor="la"):
    d.text((x * S, y * S), s, font=F(size, bold, mono), fill=color, anchor=anchor)


def rr(d, x, y, w, h, r=8, fill=None, outline=None, width=1):
    d.rounded_rectangle(
        [x * S, y * S, (x + w) * S, (y + h) * S],
        radius=r * S, fill=fill, outline=outline, width=int(width * S),
    )


def ln(d, x1, y1, x2, y2, color=BORDER, width=1):
    d.line([x1 * S, y1 * S, x2 * S, y2 * S], fill=color, width=int(width * S))


def fit(d, s, size, maxw, bold=False, mono=False):
    if tw(d, s, size, bold, mono) <= maxw:
        return s
    while s and tw(d, s + "…", size, bold, mono) > maxw:
        s = s[:-1]
    return s + "…"


def wrap(d, s, size, maxw, bold=False):
    words = s.split()
    lines, cur = [], ""
    for w in words:
        t = (cur + " " + w).strip()
        if d.textlength(t, font=F(size, bold)) <= maxw * S:
            cur = t
        else:
            if cur:
                lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def para(d, x, y, s, size=12.5, color=TEXT, maxw=800, lh=1.55, bold=False):
    for i, l in enumerate(wrap(d, s, size, maxw, bold)):
        tx(d, x, y + i * size * lh, l, size, color, bold)
    return y + len(wrap(d, s, size, maxw, bold)) * size * lh


BADGE = {
    "candidate": (AMBER_BG, (227, 179, 65)),
    "corroborated": ((18, 48, 74), (108, 182, 255)),
    "accepted": (GREEN_BG, (86, 211, 100)),
    "disputed": (RED_BG, (255, 123, 114)),
    "gap": ((34, 44, 56), (157, 177, 199)),
    "ok": (GREEN_BG, (86, 211, 100)),
    "warn": (AMBER_BG, (227, 179, 65)),
    "bad": (RED_BG, (255, 123, 114)),
}


def badge(d, x, y, label, style="candidate", size=9):
    bg, fg = BADGE.get(style, BADGE["gap"])
    w = tw(d, label.upper(), size, True) + 12
    h = 15
    rr(d, x, y, w, h, 4, bg)
    tx(d, x + w / 2, y + h / 2 + 0.5, label.upper(), size, fg, True, anchor="mm")
    return w


def chip(d, x, y, label, style="gap", size=10):
    bg, fg = BADGE.get(style, BADGE["gap"])
    w = tw(d, label, size) + 14
    h = 18
    rr(d, x, y, w, h, 4, bg, BORDER)
    tx(d, x + w / 2, y + h / 2 + 0.5, label, size, fg, anchor="mm")
    return w


def logo(d, x, y, s=22):
    rr(d, x, y, s, s, 6, ACCENT)
    pts = [(x + s / 2, y + 4), (x + s - 4, y + s / 2), (x + s / 2, y + s - 4), (x + 4, y + s / 2)]
    d.polygon([(p[0] * S, p[1] * S) for p in pts], fill=(6, 16, 29))


NAV = [
    ("Sources", "6", True),
    ("Candidates", "214", False),
    ("Conflicts", "31", False),
    ("Review queue", "57", False),
    ("Alignment", "", False),
    ("Export", "", False),
    ("Reports", "", False),
]


def shell(active, crumb, title_hint=""):
    img = Image.new("RGB", (W * S, H * S), BG)
    d = ImageDraw.Draw(img)

    # sidebar
    d.rectangle([0, 0, 232 * S, H * S], fill=PANEL2)
    ln(d, 232, 0, 232, H, BORDER)
    logo(d, 16, 16)
    tx(d, 46, 19, "Ledbetter Studio", 15.5, TEXT, True)
    rr(d, 12, 50, 208, 40, 7, (10, 17, 25), BORDER)
    tx(d, 20, 57, "Acme Retail · workspace", 10.5, MUTED)
    tx(d, 20, 71, "local · no telemetry", 9.5, DIM)

    y = 106
    for name, count, _ in NAV:
        is_active = name == active
        if is_active:
            rr(d, 8, y - 4, 216, 25, 6, (22, 33, 49))
        tx(d, 18, y, name, 12.5, TEXT if is_active else MUTED)
        if count:
            cw = tw(d, count, 9.5, True) + 12
            cx = 224 - cw
            bg = RED_BG if name == "Conflicts" else (27, 40, 56)
            fg = (255, 154, 154) if name == "Conflicts" else MUTED
            rr(d, cx, y - 1, cw, 15, 7, bg)
            tx(d, cx + cw / 2, y + 6.5, count, 9.5, fg, True, anchor="mm")
        y += 29

    # side foot
    ph = 70
    rr(d, 12, H - 155, 208, ph, 7, (10, 17, 25), BORDER)
    tx(d, 20, H - 147, "PROFILE", 8.5, DIM, True)
    tx(d, 20, H - 135, "BFO/CCO subset", 11, TEXT, True)
    tx(d, 20, H - 120, "v2.0 · 2026-10-14", 9.5, MUTED)
    tx(d, 20, H - 106, "OWL-RL · CCO 2.1", 9.5, MUTED)
    tx(d, 12, H - 72, "● local-only · no telemetry", 9.5, GREEN)

    # topbar
    d.rectangle([232 * S, 0, W * S, 56 * S], fill=PANEL)
    ln(d, 232, 56, W, 56, BORDER)
    tx(d, 252, 20, crumb, 12, MUTED)
    # search
    rr(d, W - 570, 14, 300, 28, 7, (10, 17, 25), BORDER)
    tx(d, W - 558, 21, "Search sources, candidates, terms…", 10.5, DIM)
    # run button
    rr(d, W - 258, 13, 120, 30, 7, ACCENT2, (47, 129, 247))
    tx(d, W - 198, 28, "Run pipeline", 11.5, TEXT, anchor="mm")
    # avatar
    d.ellipse([(W - 56) * S, 13 * S, (W - 26) * S, 43 * S], fill=(35, 50, 71))
    tx(d, W - 41, 28, "DO", 10, (207, 224, 245), anchor="mm")

    # statusbar
    d.rectangle([232 * S, (H - 29) * S, W * S, H * S], fill=PANEL)
    ln(d, 232, H - 29, W, H - 29, BORDER)
    return img, d


def status(d, parts):
    x = 252
    for i, (s, col) in enumerate(parts):
        tx(d, x, H - 19, s, 9.5, col)
        x += tw(d, s, 9.5) + 14
        if i < len(parts) - 1:
            tx(d, x - 10, H - 19, "·", 9.5, (42, 58, 77))
            x += 6


def panel(d, x, y, w, h, head=None):
    rr(d, x, y, w, h, 9, PANEL, BORDER)
    if head:
        ln(d, x, y + 33, x + w, y + 33, BORDER)
        tx(d, x + 13, y + 10, head, 11.5, TEXT, True)


# ---------------------------------------------------------------------
# 1. Sources
# ---------------------------------------------------------------------
def screen_sources(path):
    img, d = shell("Sources", "Sources  /  Acme Retail")
    tx(d, 252, 76, "Sources", 21, TEXT, True)
    tx(d, 252, 105, "6 artifacts registered · 2,918 spans · last run 12s ago · every artifact hashed at ingest", 11.5, MUTED)

    # stats
    labels = [("ARTIFACTS", "6", "3 source classes · 1 failed read"),
              ("SPANS", "2,918", "all addressable · 100% quoted"),
              ("CANDIDATES", "214", "57 awaiting review"),
              ("CONFLICTS", "31", "4 blocking · none merged")]
    cw = (1168 - 30) / 4
    for i, (k, v, s) in enumerate(labels):
        x = 252 + i * (cw + 10)
        rr(d, x, 128, cw, 74, 9, PANEL, BORDER)
        tx(d, x + 13, 138, k, 9, DIM, True)
        tx(d, x + 13, 152, v, 20, TEXT, True)
        tx(d, x + 13, 180, s, 9.5, MUTED)

    # dropzone
    rr(d, 252, 216, 856, 48, 9, (10, 17, 25), (42, 58, 77))
    tx(d, 268, 232, "Drop DDL, dbt YAML, .docx, .mbox, .vtt …", 11, TEXT)
    rr(d, 610, 224, 100, 28, 6, (22, 33, 49), BORDER)
    tx(d, 660, 238, "Browse files", 10, TEXT, anchor="mm")
    rr(d, 718, 224, 160, 28, 6, (22, 33, 49), BORDER)
    tx(d, 798, 238, "Paste connection string", 10, TEXT, anchor="mm")
    tx(d, 1055, 232, "air-gap friendly", 9.5, DIM, anchor="ra")

    # table panel
    panel(d, 252, 276, 856, 372)
    tx(d, 265, 286, "Registered artifacts", 11.5, TEXT, True)
    tx(d, 410, 287, "hashed at ingest · sha256 prefix", 10, DIM)

    cols = [("NAME", 252 + 13, 320), ("KIND", 252 + 335, 85),
            ("HASH", 252 + 420, 80), ("SPANS", 252 + 500, 60),
            ("CAND.", 252 + 560, 55), ("STATUS", 252 + 625, 100)]
    for h, x, _ in cols:
        tx(d, x, 320, h, 9, DIM, True)
    ln(d, 252, 336, 1108, 336, BORDER)

    rows = [
        ("crm_schema.sql", "DDL", "8f3a2c1d", "1,204", "38", "parsed", "ok"),
        ("warehouse_information_schema.json", "Catalog", "2b91e0aa", "612", "27", "parsed", "ok"),
        ("dbt_project.yml", "dbt", "77c4d1e9", "188", "19", "parsed", "ok"),
        ("data_platform_strategy.docx", "Document", "9a02f6b3", "431", "22", "parsed", "ok"),
        ("emails_2021_2025.mbox", "Email", "c1d8e4f2", "402", "61", "1 failed read", "warn"),
        ("legacy_etl.sql", "ETL", "5e7b9a10", "81", "47", "parsed", "ok"),
    ]
    y = 345
    for name, kind, h, spans, cand, st, sty in rows:
        tx(d, 265, y + 8, fit(d, name, 11.5, 310), 11.5, TEXT)
        tx(d, 587, y + 8, kind, 11, MUTED)
        tx(d, 672, y + 8, h, 10, (169, 193, 218), mono=True)
        tx(d, 752, y + 8, spans, 11, MUTED)
        tx(d, 812, y + 8, cand, 11, MUTED)
        badge(d, 877, y + 5, st, sty, 8.5)
        ln(d, 252, y + 33, 1108, y + 33, BORDER2)
        y += 34

    # rail
    rx, rw = 1120, 300
    rr(d, rx, 276, rw, 152, 9, PANEL, BORDER)
    tx(d, rx + 13, 286, "COVERAGE", 9, DIM, True)
    cov = [("Classes", 0.75, "42/56"), ("Properties", 0.84, "117/140"),
           ("Relations", 0.79, "63/80"), ("Constraints", 0.73, "29/40")]
    cy = 308
    for name, pct, val in cov:
        tx(d, rx + 13, cy, name, 10, MUTED)
        rr(d, rx + 96, cy + 4, 120, 5, 3, (27, 40, 56))
        rr(d, rx + 96, cy + 4, 120 * pct, 5, 3, ACCENT)
        tx(d, rx + 228, cy, val, 10, TEXT, True)
        cy += 26

    rr(d, rx, 440, rw, 128, 9, PANEL, BORDER)
    tx(d, rx + 13, 450, "UNRESOLVED · 14", 9, DIM, True)
    for i, (k, v) in enumerate([("no canonical sense", "6"), ("no parent candidate", "5"), ("invalid role", "3")]):
        tx(d, rx + 13, 468 + i * 22, k, 10, MUTED)
        tx(d, rx + rw - 23, 468 + i * 22, v, 10, TEXT, True, anchor="ra")
    tx(d, rx + 13, 538, "listed in GapReport · never guessed", 9, DIM)

    rr(d, rx, 580, rw, 118, 9, PANEL, BORDER)
    tx(d, rx + 13, 590, "LAST PROJECTION", 9, DIM, True)
    for i, (k, v, c) in enumerate([("run", "#38", TEXT), ("formats", "6", TEXT),
                                   ("SHACL", "2 violations", AMBER), ("loss report", "non-empty", GREEN)]):
        tx(d, rx + 13, 608 + i * 20, k, 10, MUTED)
        tx(d, rx + rw - 23, 608 + i * 20, v, 10, c, True, anchor="ra")

    status(d, [("6 artifacts", DIM), ("2,918 spans", DIM), ("214 candidates", DIM),
               ("31 conflicts", DIM), ("run #38 · 12s", DIM), ("local-only", GREEN)])
    img.crop((0, 0, W * S, H * S)).save(path)


# ---------------------------------------------------------------------
# 2. Conflict Explorer
# ---------------------------------------------------------------------
def screen_conflicts(path):
    img, d = shell("Conflicts", "Conflicts  /  active customer")
    tx(d, 252, 76, "Conflict Explorer", 21, TEXT, True)
    tx(d, 252, 106, "active customer", 25, TEXT, True)
    badge(d, 452, 108, "disputed", "disputed", 9)
    tx(d, 252, 142, "3 definitions · 4 source classes · 2 dashboards and 1 contract affected.", 11.5, MUTED)
    tx(d, 252, 158, "Ledbetter Studio will not merge them. A chosen definition becomes a claim with a holder and a date.", 11.5, TEXT)
    tx(d, 252, 174, "diagnosis: same concept, three scopes - not three domains · scope-partition is available", 10, AMBER)

    cards = [
        ("DDL COMMENT", "crm_schema.sql:212", "D. Okafor", "Finance Data Steward", "2023-04-18",
         '"A customer with at least one order in the trailing 12 months."', "scope: billing"),
        ("WHITE PAPER", "data_platform_strategy.docx:88", "Platform Architecture", "", "2024-11-02",
         '"Any account with a signed contract, regardless of order activity."', "scope: global (claimed)"),
        ("EMAIL", "thread 4471", "M. Chen", "RevOps", "2025-06-11",
         '"Anyone who has logged in within 90 days; finance uses a different rule."', "scope: marketing"),
    ]
    y = 188
    for src, path_, who, role, date, quote, scope in cards:
        rr(d, 252, y, 840, 94, 9, PANEL, BORDER)
        tx(d, 265, y + 10, src, 8.5, ACCENT, True)
        tx(d, 265 + tw(d, src, 8.5, True) + 10, y + 10, "·", 8.5, DIM)
        tx(d, 265 + tw(d, src, 8.5, True) + 22, y + 10, path_, 9.5, (169, 193, 218), mono=True)
        tx(d, 610, y + 10, who, 10, TEXT, True)
        if role:
            tx(d, 610 + tw(d, who, 10, True) + 6, y + 10, "· " + role, 9.5, MUTED)
        tx(d, 1080, y + 10, date, 9.5, DIM, anchor="ra")
        tx(d, 1080, y + 34, scope, 9.5, AMBER, anchor="ra")
        tx(d, 265, y + 34, quote, 12.5, (207, 220, 235))
        y += 103

    # timeline
    ty = 512
    ln(d, 265, ty, 1070, ty, (36, 52, 71))
    for x, lab in [(320, "2023 · DDL"), (640, "2024 · white paper"), (850, "2025 · email")]:
        d.ellipse([(x - 5) * S, (ty - 5) * S, (x + 5) * S, (ty + 5) * S], fill=ACCENT, outline=BG, width=2 * S)
        tx(d, x, ty + 12, lab, 9, DIM, anchor="ma")

    # action bar
    ay = 552
    for i, (label, w) in enumerate([("Keep both (record disagreement)", 240), ("Adjudicate…", 120), ("Defer", 70)]):
        x = 252 + [0, 248, 376][i]
        fill = (22, 33, 49) if i else (22, 33, 49)
        rr(d, x, ay, w, 30, 7, fill, BORDER)
        tx(d, x + w / 2, ay + 15, label, 10.5, TEXT, anchor="mm")
    tx(d, 252, ay + 42, "No silent merge. Both claims stay; the chosen one gets a holder and a date.", 9.5, DIM)

    # adjudicate menu - the six rulings
    my, mh = 614, 196
    rr(d, 252, my, 840, mh, 9, PANEL, BORDER)
    tx(d, 265, my + 12, "ADJUDICATE - SIX RULINGS, NEVER A MERGE", 9, DIM, True)
    rules = [
        ("1  A governs", "the chosen claim becomes the ruling - actor, date, scope recorded"),
        ("2  B governs", "same record, other side"),
        ("3  Split", "different senses -> separate types, related to a core"),
        ("4  Supersede", "later ruling wins; the loser keeps valid-until"),
        ("5  Scope-partition", "both valid - each definition gets its domains (D11)"),
        ("6  Defer / escalate", "dossier to the decider of record"),
    ]
    for i, (k, v) in enumerate(rules):
        yy = my + 34 + i * 26
        tx(d, 265, yy, k, 10.5, TEXT, True)
        tx(d, 430, yy, v, 9.5, MUTED)

    # rail
    rx, rw = 1104, 316
    rr(d, rx, 188, rw, 168, 9, PANEL, BORDER)
    tx(d, rx + 13, 198, "SENSE MATCH · SYNAPEDIA", 9, DIM, True)
    tx(d, rx + 13, 218, "term", 10, MUTED)
    tx(d, rx + rw - 23, 218, '"active customer"', 10, TEXT, True, anchor="ra")
    tx(d, rx + 13, 240, "canonical sense", 10, MUTED)
    tx(d, rx + rw - 23, 240, "none found", 10, AMBER, True, anchor="ra")
    tx(d, rx + 13, 262, "status", 10, MUTED)
    tx(d, rx + rw - 23, 262, "unresolved", 10, AMBER, True, anchor="ra")
    rr(d, rx + 13, 286, rw - 26, 28, 6, (22, 33, 49), BORDER)
    tx(d, rx + rw / 2, 300, "Tether to Synapedia…", 10, TEXT, anchor="mm")
    tx(d, rx + 13, 324, "An unresolved sense is a legal gap.", 9, DIM)
    tx(d, rx + 13, 338, "Ledbetter Studio will not mint a public ID.", 9, DIM)

    rr(d, rx, 368, rw, 148, 9, PANEL, BORDER)
    tx(d, rx + 13, 378, "CANDIDATES IN THIS CONFLICT", 9, DIM, True)
    cands = [("Customer", "corroborated", "corroborated"), ("Account", "accepted", "accepted"),
             ("Prospect", "candidate", "candidate"), ("active_customer", "disputed", "disputed")]
    for i, (name, _, sty) in enumerate(cands):
        yy = 398 + i * 27
        tx(d, rx + 13, yy, name, 10.5, TEXT, True)
        bstyle = sty
        bw = tw(d, sty.upper(), 8.5, True) + 12
        badge(d, rx + rw - 23 - bw, yy - 2, sty, bstyle, 8.5)
        ln(d, rx + 13, yy + 18, rx + rw - 13, yy + 18, BORDER2)

    rr(d, rx, 528, rw, 116, 9, PANEL, BORDER)
    tx(d, rx + 13, 538, "IMPACT", 9, DIM, True)
    for i, s in enumerate(["2 dashboards", "1 metric definition", "1 contract clause"]):
        tx(d, rx + 13, 558 + i * 19, s, 10, MUTED)
    tx(d, rx + 13, 616, "3 downstream mappings blocked", 9, DIM)

    status(d, [("term active customer", DIM), ("3 definitions", DIM), ("0 merged", DIM),
               ("conflict id c_0041", DIM), ("local-only", GREEN)])
    img.save(path)


# ---------------------------------------------------------------------
# 3. Review Queue
# ---------------------------------------------------------------------
def screen_review(path):
    img, d = shell("Review queue", "Review queue  /  Customer")
    tx(d, 252, 76, "Review queue", 21, TEXT, True)
    tx(d, 252, 105, "57 open · filter: kind = class · sort: standing · reviewer D. Okafor", 11.5, MUTED)

    # list
    lx, ly, lw, lh = 252, 128, 255, 708
    rr(d, lx, ly, lw, lh, 9, PANEL, BORDER)
    items = [("Customer", "corroborated"), ("Prospect", "candidate"), ("Account", "accepted"),
             ("active_customer", "disputed"), ("WorkOrder", "candidate"), ("customer_tier", "corroborated")]
    y = ly
    for name, sty in items:
        if name == "Customer":
            rr(d, lx, y + 1, lw, 36, 0, (22, 33, 49))
            d.rectangle([lx * S, (y + 1) * S, (lx + 2) * S, (y + 37) * S], fill=ACCENT)
        tx(d, lx + 14, y + 11, name, 11.5, TEXT, name == "Customer")
        bw = tw(d, sty.upper(), 8, True) + 12
        badge(d, lx + lw - 14 - bw, y + 9, sty, sty, 8)
        ln(d, lx, y + 37, lx + lw, y + 37, BORDER2)
        y += 37
    # filters
    y += 8
    tx(d, lx + 14, y, "FILTERS", 8.5, DIM, True)
    y += 18
    for lab, on in [("candidate", False), ("corroborated", True), ("accepted", False), ("disputed", False)]:
        tx(d, lx + 14, y, ("☑ " if on else "☐ ") + lab, 10, TEXT if on else MUTED)
        y += 20

    # detail
    dx, dy, dw, dh = 519, 128, 901, 708
    rr(d, dx, dy, dw, dh, 9, PANEL, BORDER)
    tx(d, dx + 16, dy + 14, "Customer", 20, TEXT, True)
    tx(d, dx + 16 + tw(d, "Customer", 20, True) + 10, dy + 20, "class", 10.5, DIM)
    bw = tw(d, "CORROBORATED", 8.5, True) + 12
    badge(d, dx + dw - 16 - bw, dy + 14, "corroborated", "corroborated", 8.5)
    para(d, dx + 16, dy + 46,
         "A party that has entered into at least one order or contract. Corroborated by schema, document, email, and ETL evidence; not yet accepted by a named ratifier.",
         12, (207, 220, 235), 600, 1.5)

    # evidence
    tx(d, dx + 16, dy + 100, "EVIDENCE · 12 SPANS · 4 SOURCE CLASSES", 8.5, DIM, True)
    ev = [("crm_schema.sql:212", "DDL comment"), ("strategy.docx:88", "white paper"),
          ("email:thread-4471", "decision"), ("dbt:customers.yml", "model description")]
    ew = (600 - 21) / 4
    for i, (p, k) in enumerate(ev):
        ex = dx + 16 + i * (ew + 7)
        rr(d, ex, dy + 116, ew, 42, 6, (11, 18, 27), BORDER)
        tx(d, ex + 7, dy + 123, fit(d, p, 9, ew - 14), 9, (108, 182, 255), mono=True)
        tx(d, ex + 7, dy + 138, k, 8.5, DIM)

    # standing
    tx(d, dx + 16, dy + 176, "STANDING", 8.5, DIM, True)
    sx = dx + 16
    for i, (lab, sty) in enumerate([("candidate", "done"), ("corroborated", "current"), ("accepted", "todo")]):
        c = GREEN if sty == "done" else (ACCENT if sty == "current" else DIM)
        d.ellipse([(sx) * S, (dy + 196) * S, (sx + 8) * S, (dy + 204) * S], fill=c if sty != "todo" else PANEL, outline=(51, 71, 93), width=1 * S)
        tx(d, sx + 13, dy + 193, lab, 10, c if sty != "todo" else DIM)
        sx += tw(d, lab, 10) + 40
        if i < 2:
            ln(d, sx - 30, dy + 200, sx - 8, dy + 200, (36, 52, 71))
    tx(d, dx + 16, dy + 214, "schema + document + email + ETL agree · acceptance needs a named ratifier", 8.5, DIM)

    # relations
    tx(d, dx + 16, dy + 242, "RELATIONS · VALIDATED AGAINST THE CLOSED FIFTEEN ROLES", 8.5, DIM, True)
    rels = [("Customer", "AGENT", "Order", "✓ legal", GREEN),
            ("Customer", "PATIENT", "Campaign", "✓ legal", GREEN),
            ("Customer", "BENEFICIARY", "Discount", "✓ legal", GREEN),
            ("Customer", "related_to", "Order", "✗ invalid role → gap item", RED)]
    ry = dy + 260
    for a, role, b, verdict, col in rels:
        tx(d, dx + 16, ry, a, 10.5, TEXT, True)
        tx(d, dx + 110, ry, role, 10, (169, 193, 218), mono=True)
        tx(d, dx + 230, ry, b, 10.5, TEXT)
        tx(d, dx + 380, ry, verdict, 9.5, col)
        ln(d, dx + 16, ry + 18, dx + 616, ry + 18, BORDER2)
        ry += 26

    # side notes
    nx, nw = dx + 648, 237
    notes = [
        ("Why corroborated?", "4 independent source classes: schema, document, email, ETL. Frequency alone would not corroborate."),
        ("Steward candidate", "D. Okafor · answered 7 definition questions across 3 threads."),
        ("Synapedia", "en.customer.noun.client.v1.public · tethered · private sense absent."),
    ]
    ny = dy + 100
    for title_, body_ in notes:
        rr(d, nx, ny, nw, 92, 7, (11, 18, 27), BORDER)
        tx(d, nx + 10, ny + 9, title_, 9.5, TEXT, True)
        para(d, nx + 10, ny + 26, body_, 9, MUTED, nw - 20, 1.45)
        ny += 100

    # bulk review - gap register item 1
    rr(d, dx + 16, dy + 420, 600, 74, 7, (11, 18, 27), BORDER)
    tx(d, dx + 28, dy + 430, "BULK REVIEW", 8.5, DIM, True)
    tx(d, dx + 28, dy + 450, "filter -> accept-by-rule: 57 open -> 12 in one action", 10.5, TEXT)
    tx(d, dx + 28, dy + 470, "each accept writes actor + rationale - undo is a compensating event", 9.5, MUTED)

    # actions
    ay = dy + dh - 46
    for i, (lab, w, primary) in enumerate([("Accept", 86, True), ("Reject", 78, False), ("Edit", 64, False), ("Defer", 64, False)]):
        x = dx + 16 + [0, 94, 180, 252][i]
        rr(d, x, ay, w, 30, 7, ACCENT2 if primary else (22, 33, 49), (47, 129, 247) if primary else BORDER)
        tx(d, x + w / 2, ay + 15, lab, 10.5, TEXT, anchor="mm")
    tx(d, dx + dw - 16, ay + 15, "accept writes a review_event and a BE predication", 8.5, DIM, anchor="ra")

    status(d, [("57 open", DIM), ("candidate Customer", DIM), ("12 evidence spans", DIM),
               ("1 invalid role", DIM), ("local-only", GREEN)])
    img.save(path)


# ---------------------------------------------------------------------
# 4. Export & Conformance
# ---------------------------------------------------------------------
def screen_export(path):
    img, d = shell("Export", "Export  /  projection run #38")
    tx(d, 252, 76, "Export & Conformance", 21, TEXT, True)
    tx(d, 252, 105, "Projection run #38 · 2026-11-05 18:42 · local · seven formats selected · loss report required", 11.5, MUTED)

    # formats
    fx, fy, fw, fh = 252, 126, 330, 500
    rr(d, fx, fy, fw, fh, 9, PANEL, BORDER)
    tx(d, fx + 13, fy + 10, "FORMATS", 9, DIM, True)
    ln(d, fx, fy + 32, fx + fw, fy + 32, BORDER)
    formats = [
        ("SKOS Turtle", "concept scheme · vocabulary half", True),
        ("OWL Turtle — accepted", "module · candidate and accepted split", True),
        ("SHACL shapes", "validation without inference", True),
        ("JSON-LD", "web interchange", True),
        ("Cypher DDL + seed", "Neo4j / property graph", True),
        ("SQLite ontology.db", "typed store · queryable with plain SQL", True),
        ("JSON Schema", "API contracts", False),
        ("Mermaid ER", "human-readable data shape", False),
        ("Alignment Pack YAML", "versioned mapping contract", True),
        ("Query pack", "SPARQL + Cypher · from mined CQs", True),
        ("XLSX review pack", "business review · CSV twin", True),
    ]
    yy = fy + 42
    for name, desc, on in formats:
        box = (fx + 13, yy + 2, 12, 12)
        rr(d, box[0], box[1], 12, 12, 3, ACCENT2 if on else (11, 18, 27), (47, 129, 247) if on else (51, 71, 93))
        tx(d, fx + 33, yy, name, 10.5, TEXT)
        tx(d, fx + 33, yy + 13, desc, 8.5, DIM)
        yy += 37
    tx(d, fx + 13, fy + fh - 34, "Profile  BFO/CCO subset v2.0", 9.5, MUTED)
    tx(d, fx + fw - 13, fy + fh - 34, "OWL-RL", 9.5, DIM, anchor="ra")

    # conformance
    cx, cy, cw, ch = 594, 126, 826, 500
    rr(d, cx, cy, cw, ch, 9, PANEL, BORDER)
    tx(d, cx + 13, cy + 10, "COVERAGE", 9, DIM, True)
    cov = [("Classes", 0.75, "42/56 · 75%"), ("Properties", 0.84, "117/140 · 84%"),
           ("Relations", 0.79, "63/80 · 79%"), ("Constraints", 0.73, "29/40 · 73%")]
    yy = cy + 32
    for name, pct, val in cov:
        tx(d, cx + 13, yy, name, 10, TEXT, True)
        rr(d, cx + 100, yy + 4, 300, 5, 3, (27, 40, 56))
        rr(d, cx + 100, yy + 4, 300 * pct, 5, 3, ACCENT)
        tx(d, cx + cw - 13, yy, val, 9.5, DIM, anchor="ra")
        yy += 24

    tx(d, cx + 13, yy + 10, "SHACL · 2 VIOLATIONS", 9, DIM, True)
    tx(d, cx + 13, yy + 28, "Customer — missing identifier", 10, TEXT)
    tx(d, cx + 13, yy + 44, "Order.currency — not in ISO-4217 list", 10, TEXT)

    tx(d, cx + 13, yy + 72, "GAP REPORT · 14 UNRESOLVED", 9, DIM, True)
    for i, (term, reason, col) in enumerate([
            ("prospect", "no canonical sense", AMBER),
            ("active_customer", "blocking conflict", RED),
            ("customer_tier", "enum values undocumented", AMBER)]):
        tx(d, cx + 13, yy + 90 + i * 18, term, 9.5, col, mono=True)
        tx(d, cx + 130, yy + 90 + i * 18, "— " + reason, 9.5, MUTED)

    tx(d, cx + 13, yy + 156, "DECLARED LOSS", 9, DIM, True)
    for i, s in enumerate([
            "SKOS drops standing, time, provenance (214 claims).",
            "OWL drops instance standing.",
            "Cypher drops role grammar unless reified."]):
        tx(d, cx + 13, yy + 174 + i * 17, s, 9.5, MUTED)

    # dual query
    qy = 646
    tx(d, 252, qy, "DUAL QUERY", 9, DIM, True)
    qw = (1168 - 10) / 2
    for i, (head, code) in enumerate([
        ("SQL over the UMS ledger — answers standing",
         "-- two definitions in force, one superseded\nSELECT term, definition, holder, standing\nFROM definition_claim\nWHERE term = 'active customer'\n  AND standing IN ('asserted','decided');"),
        ("SPARQL over the aligned graph — answers interoperability",
         "# three classes, one unresolved\nSELECT ?class ?parent WHERE {\n  ?class rdfs:subClassOf ?parent .\n  FILTER (?parent = cco:Customer)\n}")]):
        x = 252 + i * (qw + 10)
        tx(d, x, qy + 16, head, 8.5, DIM)
        rr(d, x, qy + 30, qw, 128, 7, (8, 13, 19), BORDER)
        yy = qy + 40
        for line in code.split("\n"):
            col = DIM if line.strip().startswith(("--", "#")) else (169, 193, 218)
            tx(d, x + 11, yy, line, 9, col, mono=True)
            yy += 15

    # actions
    ay = 806
    for i, (lab, w, primary) in enumerate([("Export", 78, True), ("Validate", 86, False), ("Write GapReport", 124, False)]):
        x = 252 + [0, 86, 180][i]
        rr(d, x, ay, w, 28, 6, ACCENT2 if primary else (22, 33, 49), (47, 129, 247) if primary else BORDER)
        tx(d, x + w / 2, ay + 14, lab, 10.5, TEXT, anchor="mm")
    tx(d, 1420, ay + 14, "an export with an empty loss report fails the build", 9, DIM, anchor="ra")

    status(d, [("run #38", DIM), ("6 formats", DIM), ("2 SHACL violations", DIM),
               ("14 unresolved", DIM), ("local-only", GREEN)])
    img.save(path)


# ---------------------------------------------------------------------
# 5. Executive Brief
# ---------------------------------------------------------------------
def screen_brief(path):
    w, h = 1440, 1100
    img = Image.new("RGB", (w * S, h * S), BG)
    d = ImageDraw.Draw(img)
    px, py, pw = 250, 40, 940
    rr(d, px, py, pw, 1020, 10, (15, 22, 32), BORDER)
    tx(d, px + 42, py + 34, "LEDBETTER STUDIO · EXECUTIVE BRIEF · ACME RETAIL", 9, ACCENT, True)
    tx(d, px + 42, py + 56, "The State of Your Ontology", 27, TEXT, True)
    tx(d, px + 42, py + 96, "Generated from 6 artifacts · 2,918 spans · 214 candidates · every sentence cited.", 10.5, MUTED)
    tx(d, px + 42, py + 112, "Standing: specified. No number in this brief is measured until the export is run.", 10.5, MUTED)

    y = py + 150
    tx(d, px + 42, y, "WHAT WE FOUND", 11, (159, 180, 203), True)
    y += 24
    y = para(d, px + 42, y,
             "Acme Retail's systems encode three different customers. The CRM schema defines an active customer by order recency [crm_schema.sql:212]. The platform strategy defines it by contract [data_platform_strategy.docx:88]. RevOps defines it by login [email:thread-4471]. All three are in force; none was withdrawn.",
             12.5, (207, 220, 235), pw - 84, 1.65) + 16

    tx(d, px + 42, y, 'THREE DEFINITIONS OF "ACTIVE CUSTOMER"', 11, (159, 180, 203), True)
    y += 24
    cols = [px + 42, px + 330, px + 610, px + 760]
    for h_, x_ in zip(["DEFINITION", "HOLDER", "DATE", "STATUS"], cols):
        tx(d, x_, y, h_, 8.5, DIM, True)
    ln(d, px + 42, y + 16, px + pw - 42, y + 16, BORDER)
    rows = [("at least one order in the trailing 12 months", "D. Okafor · Finance Data Steward", "2023-04-18", "disputed"),
            ("any account with a signed contract", "Platform Architecture", "2024-11-02", "disputed"),
            ("logged in within 90 days", "M. Chen · RevOps", "2025-06-11", "reported")]
    yy = y + 26
    for a, b, c, s in rows:
        tx(d, cols[0], yy, fit(d, a, 10, 280), 10, TEXT)
        tx(d, cols[1], yy, fit(d, b, 10, 270), 10, MUTED)
        tx(d, cols[2], yy, c, 9.5, MUTED)
        tx(d, cols[3], yy, s, 9.5, AMBER)
        ln(d, px + 42, yy + 18, px + pw - 42, yy + 18, BORDER2)
        yy += 24
    y = yy + 14

    tx(d, px + 42, y, "WHAT WE COULD NOT DETERMINE", 11, (159, 180, 203), True)
    y += 22
    y = para(d, px + 42, y,
             "14 candidates have no canonical sense, no parent, or no evidence. They are listed in the GapReport. They are not guessed. The largest is prospect, which blocks three downstream mappings.",
             12, (207, 220, 235), pw - 84, 1.6) + 16

    tx(d, px + 42, y, "WHAT THIS COSTS YOU", 11, (159, 180, 203), True)
    y += 22
    y = para(d, px + 42, y,
             "Two dashboards and one contract clause depend on a definition that has no single owner. A customer can be active in one system and inactive in another on the same day, and both systems can be correct.",
             12, (207, 220, 235), pw - 84, 1.6) + 16

    tx(d, px + 42, y, "RECOMMENDED DECISIONS", 11, (159, 180, 203), True)
    y += 24
    for i, s in enumerate([
        "Adjudicate active customer; record the decision as a claim with a holder and a date.",
        "Assign a steward for Customer; the evidence suggests D. Okafor.",
        "Resolve or explicitly accept the prospect gap; it blocks three mappings."]):
        tx(d, px + 48, y + i * 24, f"{i+1}.", 10.5, ACCENT, True)
        tx(d, px + 66, y + i * 24, s, 11, (207, 220, 235))
    y += 92

    for i, (lab, w_, primary) in enumerate([("Open GapReport", 120, True), ("Open Alignment Pack", 150, False), ("Export PDF", 100, False)]):
        x = px + 42 + [0, 128, 286][i]
        rr(d, x, y, w_, 30, 7, ACCENT2 if primary else (22, 33, 49), (47, 129, 247) if primary else BORDER)
        tx(d, x + w_ / 2, y + 15, lab, 10, TEXT, anchor="mm")

    tx(d, px + 42, py + 950, "This brief is generated from the same ledger as the exports. Every citation resolves to a stored span;", 9, DIM)
    tx(d, px + 42, py + 964, "every count carries a standing label. If a sentence here cannot be traced, the brief is wrong and the export should fail.", 9, DIM)

    img.save(path)


def checkbox(d, x, y, on=True):
    rr(d, x, y, 13, 13, 3, ACCENT2 if on else (11, 18, 27), (47, 129, 247) if on else (51, 71, 93))
    if on:
        tx(d, x + 6.5, y + 6.5, "✓", 10.5, TEXT, True, anchor="mm")


# ---------------------------------------------------------------------
# 6. Candidate Explorer
# ---------------------------------------------------------------------
def screen_candidates(path):
    img, d = shell("Candidates", "Candidates  /  Acme Retail")
    tx(d, 252, 76, "Candidate Explorer", 21, TEXT, True)
    tx(d, 252, 105, "214 candidates · 57 awaiting review · 31 conflicts · 4 filters active", 11.5, MUTED)

    # filter bar
    rr(d, 252, 124, 1168, 52, 9, PANEL, BORDER)
    tx(d, 266, 138, "FILTER", 8.5, DIM, True)
    x = 320
    for label, style in [("kind: class", "accepted"), ("standing: all", "gap"),
                         ("domain: finance", "corroborated"), ("source: all", "gap")]:
        x += chip(d, x, 136, label, style, 9.5) + 8
    tx(d, 1406, 138, "Saved view: Finance review", 9.5, DIM, anchor="ra")

    # table
    panel(d, 252, 190, 880, 632)
    tx(d, 266, 202, "CANDIDATES", 9, DIM, True)
    tx(d, 380, 202, "sorted by standing · evidence count", 9, DIM)
    cols = [("NAME", 266), ("KIND", 456), ("STANDING", 546), ("EVIDENCE", 656),
            ("SOURCE CLASSES", 726), ("DOMAIN", 886), ("CONFLICTS", 986)]
    for h, cx in cols:
        tx(d, cx, 222, h, 8.5, DIM, True)
    ln(d, 252, 238, 1132, 238, BORDER)

    rows = [
        ("Customer", "class", "corroborated", "12", "schema · doc · email · ETL", "Finance", "0"),
        ("Account", "class", "accepted", "9", "schema · doc · email", "Finance", "0"),
        ("Prospect", "class", "candidate", "3", "email · dashboard", "Marketing", "1"),
        ("active_customer", "class", "disputed", "14", "schema · email · dashboard", "Finance", "2"),
        ("WorkOrder", "class", "candidate", "4", "schema · ETL", "Operations", "0"),
        ("customer_tier", "property", "corroborated", "6", "schema · dashboard", "Marketing", "1"),
        ("order_total", "property", "candidate", "2", "schema", "Finance", "0"),
        ("payment_terms", "property", "accepted", "5", "schema · doc", "Finance", "0"),
        ("related_to", "relation", "candidate", "2", "email", "—", "1"),
        ("Customer to Order", "relation", "corroborated", "7", "schema · ETL", "Finance", "0"),
    ]
    y = 248
    for i, (name, kind, standing, ev, srcs, dom, confl) in enumerate(rows):
        if name == "Customer":
            rr(d, 252, y - 1, 880, 36, 0, (22, 33, 49))
            d.rectangle([252 * S, (y - 1) * S, 254 * S, (y + 35) * S], fill=ACCENT)
        tx(d, 266, y + 10, name, 11, TEXT, name == "Customer")
        tx(d, 456, y + 10, kind, 10, MUTED)
        badge(d, 546, y + 7, standing, standing, 8)
        tx(d, 656, y + 10, ev, 10, MUTED)
        tx(d, 726, y + 10, fit(d, srcs, 9, 148), 9, MUTED)
        tx(d, 886, y + 10, dom, 10, MUTED)
        tx(d, 986, y + 10, confl, 10, RED if confl != "0" else DIM, True)
        ln(d, 252, y + 35, 1132, y + 35, BORDER2)
        y += 37

    # right rail
    rx, rw = 1144, 276
    rr(d, rx, 190, rw, 632, 9, PANEL, BORDER)
    tx(d, rx + 13, 202, "SELECTED", 9, DIM, True)
    tx(d, rx + 13, 222, "Customer", 18, TEXT, True)
    badge(d, rx + 13, 248, "corroborated", "corroborated", 8.5)
    tx(d, rx + 13, 274, "class · Finance", 10, MUTED)
    for i, (k, v) in enumerate([("Evidence spans", "12"), ("Source classes", "4"),
                                ("Open conflicts", "0"), ("Domain scope", "finance")]):
        tx(d, rx + 13, 300 + i * 20, k, 9.5, MUTED)
        tx(d, rx + rw - 13, 300 + i * 20, v, 9.5, TEXT, True, anchor="ra")
    ln(d, rx + 13, 388, rx + rw - 13, 388, BORDER2)
    tx(d, rx + 13, 402, "COVERAGE", 9, DIM, True)
    cov = [("Classes", 0.75, "42/56"), ("Properties", 0.84, "117/140"),
           ("Relations", 0.79, "63/80"), ("Constraints", 0.73, "29/40")]
    cy = 422
    for name, pct, val in cov:
        tx(d, rx + 13, cy, name, 9.5, MUTED)
        rr(d, rx + 82, cy + 4, 110, 5, 3, (27, 40, 56))
        rr(d, rx + 82, cy + 4, 110 * pct, 5, 3, ACCENT)
        tx(d, rx + rw - 13, cy, val, 9.5, TEXT, True, anchor="ra")
        cy += 22
    ln(d, rx + 13, 520, rx + rw - 13, 520, BORDER2)
    tx(d, rx + 13, 534, "ACTIONS", 9, DIM, True)
    for i, lab in enumerate(["Open review", "Show evidence", "Filter by domain"]):
        rr(d, rx + 13, 554 + i * 34, rw - 26, 28, 6, (22, 33, 49), BORDER)
        tx(d, rx + rw / 2, 568 + i * 34, lab, 9.5, TEXT, anchor="mm")
    tx(d, rx + 13, 690, "Nothing here is a merge.", 8.5, DIM)
    tx(d, rx + 13, 704, "Every row is a claim.", 8.5, DIM)
    tx(d, rx + 13, 718, "Accept opens the review queue.", 8.5, DIM)

    status(d, [("214 candidates", DIM), ("57 review", DIM), ("31 conflicts", DIM),
               ("4 filters", DIM), ("run #38", DIM), ("local-only", GREEN)])
    img.save(path)


# ---------------------------------------------------------------------
# 7. Bulk Review
# ---------------------------------------------------------------------
def screen_bulk(path):
    img, d = shell("Review queue", "Review queue  /  Bulk")
    tx(d, 252, 76, "Bulk review", 21, TEXT, True)
    tx(d, 252, 105, "57 open · rule preview 38 accepts · 12 blocked by conflict · 7 single-source", 11.5, MUTED)

    # rule panel
    rx, ry, rw, rh = 252, 124, 348, 660
    rr(d, rx, ry, rw, rh, 9, PANEL, BORDER)
    tx(d, rx + 13, ry + 12, "RULE", 9, DIM, True)
    tx(d, rx + 13, ry + 34, "High-confidence structural", 12, TEXT, True)
    tx(d, rx + 13, ry + 52, "Accept what the evidence already settles.", 9.5, MUTED)
    ln(d, rx + 13, ry + 72, rx + rw - 13, ry + 72, BORDER2)
    rules = [("standing = corroborated", True), ("source classes ≥ 2", True),
             ("no open conflict", True), ("kind = class or property", True),
             ("domain = any", False), ("evidence span present", True)]
    yy = ry + 88
    for lab, on in rules:
        checkbox(d, rx + 15, yy, on)
        tx(d, rx + 38, yy - 1, lab, 10, TEXT if on else MUTED)
        yy += 30
    ln(d, rx + 13, yy + 4, rx + rw - 13, yy + 4, BORDER2)
    tx(d, rx + 13, yy + 18, "PREVIEW", 9, DIM, True)
    for i, (k, v, c) in enumerate([("matches", "38", GREEN), ("blocked · conflict", "12", RED),
                                    ("blocked · single source", "7", AMBER)]):
        tx(d, rx + 13, yy + 38 + i * 20, k, 9.5, MUTED)
        tx(d, rx + rw - 13, yy + 38 + i * 20, v, 10, c, True, anchor="ra")
    rr(d, rx + 13, ry + rh - 54, rw - 26, 30, 7, (22, 33, 49), BORDER)
    tx(d, rx + rw / 2, ry + rh - 39, "Save rule as view", 9.5, TEXT, anchor="mm")
    tx(d, rx + 13, ry + rh - 16, "A rule is a claim, not a policy.", 8.5, DIM)

    # table
    tx0, ty0, tw0, th0 = 612, 124, 468, 660
    rr(d, tx0, ty0, tw0, th0, 9, PANEL, BORDER)
    tx(d, tx0 + 13, ty0 + 12, "MATCHING CANDIDATES · 38", 9, DIM, True)
    tx(d, tx0 + 13, ty0 + 30, "sorted by evidence count", 9, DIM)
    cols = [("", tx0 + 16), ("NAME", tx0 + 38), ("KIND", tx0 + 236), ("EVID.", tx0 + 320), ("FLAG", tx0 + 390)]
    for h, cx in cols:
        tx(d, cx, ty0 + 54, h, 8.5, DIM, True)
    ln(d, tx0, ty0 + 70, tx0 + tw0, ty0 + 70, BORDER)
    rows = [
        ("Customer", "class", "12", "ok"), ("Account", "class", "9", "ok"),
        ("WorkOrder", "class", "4", "ok"), ("payment_terms", "property", "5", "ok"),
        ("customer_tier", "property", "6", "conflict"), ("order_total", "property", "2", "single"),
        ("Customer to Order", "relation", "7", "ok"), ("Account to Contract", "relation", "5", "ok"),
        ("billing_account", "class", "8", "ok"), ("service_contract", "class", "6", "ok"),
        ("churn_reason", "property", "3", "single"), ("segment", "property", "4", "ok"),
    ]
    yy = ty0 + 78
    for i, (name, kind, ev, flag) in enumerate(rows):
        on = flag == "ok"
        if on:
            rr(d, tx0 + 4, yy - 2, tw0 - 8, 34, 0, (22, 33, 49))
        checkbox(d, tx0 + 16, yy + 6, on)
        tx(d, tx0 + 38, yy + 8, fit(d, name, 10.5, 180), 10.5, TEXT if on else MUTED, on)
        tx(d, tx0 + 236, yy + 8, kind, 9.5, MUTED)
        tx(d, tx0 + 320, yy + 8, ev, 9.5, MUTED)
        if flag == "conflict":
            tx(d, tx0 + 390, yy + 8, "conflict", 9, RED)
        elif flag == "single":
            tx(d, tx0 + 390, yy + 8, "1 source", 9, AMBER)
        else:
            tx(d, tx0 + 390, yy + 8, "clear", 9, GREEN)
        ln(d, tx0, yy + 32, tx0 + tw0, yy + 32, BORDER2)
        yy += 35
    tx(d, tx0 + 13, ty0 + th0 - 22, "A = accept · R = reject · D = defer · U = undo", 8.5, DIM)

    # impact rail
    ix, iy, iw, ih = 1092, 124, 328, 660
    rr(d, ix, iy, iw, ih, 9, PANEL, BORDER)
    tx(d, ix + 13, iy + 12, "IMPACT", 9, DIM, True)
    tx(d, ix + 13, iy + 34, "38", 30, TEXT, True)
    tx(d, ix + 52, iy + 44, "accepts", 10, MUTED)
    tx(d, ix + 13, iy + 72, "Writes 38 review_events and 38 BE predications.", 9.5, MUTED)
    tx(d, ix + 13, iy + 88, "Each carries the rule id and the actor.", 9.5, MUTED)
    ln(d, ix + 13, iy + 110, ix + iw - 13, iy + 110, BORDER2)
    tx(d, ix + 13, iy + 124, "WHAT IS BLOCKED", 9, DIM, True)
    for i, (k, v, c) in enumerate([("open conflicts", "12", RED), ("single-source", "7", AMBER),
                                    ("invalid role", "5", RED), ("no span", "3", AMBER)]):
        tx(d, ix + 13, iy + 146 + i * 20, k, 9.5, MUTED)
        tx(d, ix + iw - 13, iy + 146 + i * 20, v, 9.5, c, True, anchor="ra")
    ln(d, ix + 13, iy + 236, ix + iw - 13, iy + 236, BORDER2)
    tx(d, ix + 13, iy + 250, "UNDO", 9, DIM, True)
    tx(d, ix + 13, iy + 270, "Undo writes compensating events.", 9.5, MUTED)
    tx(d, ix + 13, iy + 286, "The audit trail stays append-only.", 9.5, MUTED)
    rr(d, ix + 13, iy + 318, iw - 26, 32, 7, ACCENT2, (47, 129, 247))
    tx(d, ix + iw / 2, iy + 334, "Accept 38 selected", 10, TEXT, anchor="mm")
    rr(d, ix + 13, iy + 360, iw - 26, 30, 7, (22, 33, 49), BORDER)
    tx(d, ix + iw / 2, iy + 375, "Export selection", 9.5, TEXT, anchor="mm")
    tx(d, ix + 13, iy + 410, "No bulk operation can accept a", 8.5, DIM)
    tx(d, ix + 13, iy + 424, "candidate that is in conflict.", 8.5, DIM)
    tx(d, ix + 13, iy + 438, "That is the guardrail.", 8.5, DIM)

    status(d, [("57 open", DIM), ("rule preview 38", DIM), ("12 blocked", DIM),
               ("undo available", DIM), ("run #38", DIM), ("local-only", GREEN)])
    img.save(path)


# ---------------------------------------------------------------------
# 8. Alignment
# ---------------------------------------------------------------------
def screen_alignment(path):
    img, d = shell("Alignment", "Alignment  /  BFO/CCO subset v2.0")
    tx(d, 252, 76, "Alignment", 21, TEXT, True)
    tx(d, 252, 105, "Profile BFO/CCO subset v2.0 · OWL-RL · 42 mapped · 14 unresolved", 11.5, MUTED)

    # profile panel
    px, py, pw, ph = 252, 124, 300, 660
    rr(d, px, py, pw, ph, 9, PANEL, BORDER)
    tx(d, px + 13, py + 12, "PROFILE", 9, DIM, True)
    tx(d, px + 13, py + 34, "BFO/CCO subset", 13, TEXT, True)
    tx(d, px + 13, py + 52, "v2.0 · 2026-10-14", 9.5, MUTED)
    for i, (k, v) in enumerate([("IRI", "bfo-cco.example/subset/2.0"),
                                 ("License", "CC BY 4.0"),
                                 ("Reasoning", "OWL-RL"),
                                 ("Authority", "declared, not certified")]):
        tx(d, px + 13, py + 74 + i * 27, k, 8.5, DIM)
        tx(d, px + 13, py + 86 + i * 27, fit(d, v, 9, pw - 26), 9, TEXT)
    ln(d, px + 13, py + 190, px + pw - 13, py + 190, BORDER2)
    tx(d, px + 13, py + 204, "COVERAGE", 9, DIM, True)
    cov = [("Classes", 0.75, "42/56"), ("Properties", 0.84, "117/140"),
           ("Relations", 0.79, "63/80"), ("Constraints", 0.73, "29/40")]
    cy = py + 226
    for name, pct, val in cov:
        tx(d, px + 13, cy, name, 9.5, MUTED)
        rr(d, px + 92, cy + 4, 120, 5, 3, (27, 40, 56))
        rr(d, px + 92, cy + 4, 120 * pct, 5, 3, ACCENT)
        tx(d, px + pw - 13, cy, val, 9.5, TEXT, True, anchor="ra")
        cy += 24
    ln(d, px + 13, py + 338, px + pw - 13, py + 338, BORDER2)
    tx(d, px + 13, py + 352, "UNRESOLVED · 14", 9, DIM, True)
    for i, s in enumerate(["6 no profile match", "4 broader/narrower", "2 conflict-blocked", "2 no evidence"]):
        tx(d, px + 13, py + 372 + i * 19, s, 9.5, MUTED)
    tx(d, px + 13, py + 466, "An unresolved map is a legal gap.", 9, DIM)
    tx(d, px + 13, py + 480, "It is never a guessed equivalence.", 9, DIM)
    rr(d, px + 13, py + 516, pw - 26, 30, 7, (22, 33, 49), BORDER)
    tx(d, px + pw / 2, py + 531, "Change profile…", 9.5, TEXT, anchor="mm")
    tx(d, px + 13, py + 566, "Declared alignment, never compliance.", 8.5, AMBER)

    # mapping table
    tx0, ty0, tw0, th0 = 564, 124, 600, 660
    rr(d, tx0, ty0, tw0, th0, 9, PANEL, BORDER)
    tx(d, tx0 + 13, ty0 + 12, "CORRESPONDENCES", 9, DIM, True)
    tx(d, tx0 + 13, ty0 + 30, "42 mapped · 14 unresolved · 8 candidates", 9, DIM)
    cols = [("CANDIDATE", tx0 + 14), ("PROFILE TYPE", tx0 + 170),
            ("MATCH", tx0 + 320), ("EVIDENCE", tx0 + 410), ("STATUS", tx0 + 525)]
    for h, cx in cols:
        tx(d, cx, ty0 + 54, h, 8.5, DIM, True)
    ln(d, tx0, ty0 + 70, tx0 + tw0, ty0 + 70, BORDER)
    rows = [
        ("Customer", "cco:Customer", "close", "schema/doc/email", "accepted"),
        ("Account", "cco:Account", "close", "schema/ETL", "accepted"),
        ("Prospect", "—", "unresolved", "email", "gap"),
        ("active_customer", "cco:Customer", "narrower", "schema/email", "candidate"),
        ("WorkOrder", "cco:WorkOrder", "close", "schema", "corroborated"),
        ("customer_tier", "cco:CustomerTier", "broader", "dashboard", "candidate"),
        ("related_to", "—", "unresolved", "email", "gap"),
        ("Customer to Order", "cco:hasOrder", "close", "schema/ETL", "accepted"),
        ("payment_terms", "cco:PaymentTerms", "close", "schema/doc", "corroborated"),
        ("service_contract", "cco:ServiceContract", "close", "schema", "corroborated"),
    ]
    yy = ty0 + 78
    for i, (cand, prof, match, ev, stat) in enumerate(rows):
        tx(d, tx0 + 14, yy + 8, fit(d, cand, 10.5, 150), 10.5, TEXT, True)
        tx(d, tx0 + 170, yy + 8, fit(d, prof, 9.5, 145), 9.5, (169, 193, 218), mono=True)
        bstyle = {"close": "corroborated", "narrower": "candidate", "broader": "candidate",
                  "unresolved": "gap", "exact": "accepted"}.get(match, "gap")
        badge(d, tx0 + 320, yy + 5, match, bstyle, 8)
        tx(d, tx0 + 410, yy + 8, fit(d, ev, 9, 108), 9, MUTED)
        tx(d, tx0 + 525, yy + 8, stat, 9, DIM)
        ln(d, tx0, yy + 32, tx0 + tw0, yy + 32, BORDER2)
        yy += 35

    # right rail
    ix, iy, iw, ih = 1176, 124, 244, 660
    rr(d, ix, iy, iw, ih, 9, PANEL, BORDER)
    tx(d, ix + 13, iy + 12, "LOSS PREVIEW", 9, DIM, True)
    for i, (k, v, c) in enumerate([("no profile match", "6", AMBER), ("broader/narrower", "4", AMBER),
                                    ("conflict-blocked", "2", RED), ("no evidence", "2", RED)]):
        tx(d, ix + 13, iy + 36 + i * 20, k, 9.5, MUTED)
        tx(d, ix + iw - 13, iy + 36 + i * 20, v, 9.5, c, True, anchor="ra")
    ln(d, ix + 13, iy + 126, ix + iw - 13, iy + 126, BORDER2)
    tx(d, ix + 13, iy + 140, "DECLARED LOSS", 9, DIM, True)
    for i, s in enumerate(["standing", "bitemporal time", "holder identity", "source span"]):
        tx(d, ix + 13, iy + 160 + i * 18, "— " + s, 9.5, MUTED)
    tx(d, ix + 13, iy + 238, "The Alignment Pack carries the", 9, DIM)
    tx(d, ix + 13, iy + 252, "loss, not just the mappings.", 9, DIM)
    rr(d, ix + 13, iy + 286, iw - 26, 32, 7, ACCENT2, (47, 129, 247))
    tx(d, ix + iw / 2, iy + 302, "Export Alignment Pack", 9.5, TEXT, anchor="mm")
    rr(d, ix + 13, iy + 328, iw - 26, 30, 7, (22, 33, 49), BORDER)
    tx(d, ix + iw / 2, iy + 343, "Open in Protégé", 9.5, TEXT, anchor="mm")
    tx(d, ix + 13, iy + 384, "Alignment Pack v3 draft", 9, MUTED)
    tx(d, ix + 13, iy + 398, "needs reviewers", 9, AMBER)
    tx(d, ix + 13, iy + 430, "SKOS-grade strengths:", 8.5, DIM)
    tx(d, ix + 13, iy + 444, "exact · close · broader", 8.5, MUTED)
    tx(d, ix + 13, iy + 458, "narrower · related · candidate", 8.5, MUTED)

    status(d, [("42 mapped", DIM), ("14 unresolved", DIM), ("profile v2.0", DIM),
               ("OWL-RL", DIM), ("run #38", DIM), ("local-only", GREEN)])
    img.save(path)


if __name__ == "__main__":
    import pathlib
    root = pathlib.Path(__file__).parent / "screens"
    root.mkdir(parents=True, exist_ok=True)
    screen_sources(root / "01_sources.png")
    screen_conflicts(root / "02_conflicts.png")
    screen_review(root / "03_review.png")
    screen_export(root / "04_export.png")
    screen_brief(root / "05_brief.png")
    screen_candidates(root / "06_candidates.png")
    screen_bulk(root / "07_bulk_review.png")
    screen_alignment(root / "08_alignment.png")
    print("wrote 8 screens to screens/v2")

