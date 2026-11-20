from PIL import Image, ImageDraw, ImageFont
from pathlib import Path

ROOT = Path(__file__).resolve().parent / "screens" / "v2"
BG = (11, 15, 20)
PANEL = (17, 24, 35)
BORDER = (30, 42, 58)
TEXT = (220, 230, 242)
MUTED = (139, 160, 184)
ACCENT = (77, 163, 255)

files = [
    ("01_sources.png", "Sources"),
    ("02_conflicts.png", "Conflict Explorer"),
    ("03_review.png", "Review Queue"),
    ("04_export.png", "Export & Conformance"),
    ("05_brief.png", "Executive Brief"),
    ("06_candidates.png", "Candidate Explorer"),
    ("07_bulk_review.png", "Bulk Review"),
    ("08_alignment.png", "Alignment"),
]

TW, TH = 660, 412
GAP = 24
COLS = 2
HEAD = 110
W = COLS * TW + (COLS + 1) * GAP
H = HEAD + 4 * (TH + 34) + GAP

img = Image.new("RGB", (W, H), BG)
d = ImageDraw.Draw(img)
reg = ImageFont.truetype(r"C:\Windows\Fonts\calibri.ttf", 14)
bold = ImageFont.truetype(r"C:\Windows\Fonts\calibrib.ttf", 15)
title = ImageFont.truetype(r"C:\Windows\Fonts\calibrib.ttf", 22)
small = ImageFont.truetype(r"C:\Windows\Fonts\calibri.ttf", 12)

d.text((GAP, 24), "LEDBETTER STUDIO — SCREEN SET v2", font=title, fill=TEXT)
d.text((GAP, 56), "Eight screens · 1440×900 target · the Studio half of Ledbetter Workbench", font=small, fill=MUTED)
d.text((W - GAP - 250, 30), "v2 · 2026-11-06", font=small, fill=ACCENT)

for i, (fn, label) in enumerate(files):
    r, c = divmod(i, COLS)
    x = GAP + c * (TW + GAP)
    y = HEAD + r * (TH + 34)
    im = Image.open(ROOT / fn).convert("RGB")
    im.thumbnail((TW, TH), Image.LANCZOS)
    # center thumbnail in its cell
    px = x + (TW - im.width) // 2
    py = y + (TH - im.height) // 2
    d.rounded_rectangle([x - 1, y - 1, x + TW + 1, y + TH + 1], radius=6, outline=BORDER, width=1)
    img.paste(im, (px, py))
    d.text((x, y + TH + 7), label, font=bold, fill=TEXT)
    d.text((x + TW - 80, y + TH + 9), "PNG", font=small, fill=MUTED)

img.save(ROOT / "00_contact_sheet.png")
print("wrote", ROOT / "00_contact_sheet.png", img.size)
