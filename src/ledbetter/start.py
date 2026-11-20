"""One-command demo start: seed, analyze, open the browser, serve locally."""
from __future__ import annotations

import threading
import webbrowser
from pathlib import Path

import uvicorn

from .demo import seed as seed_demo
from .exporters import run_export
from .kg import generate as generate_kg
from .pipeline import run_discover, run_ingest
from .report import write_reports
from .store import Store
from .web import create_app


def prepare_demo(root: Path) -> tuple[Path, Path, Path, Path]:
    root = root.resolve()
    corpus = seed_demo(root / "demo_corpus" / "easy")
    work = root / "demo"
    out = work / "out"
    dist = work / "dist"
    db = work / "studio.db"
    out.mkdir(parents=True, exist_ok=True)
    dist.mkdir(parents=True, exist_ok=True)
    store = Store(db)
    try:
        existing = store.conn.execute("SELECT COUNT(*) FROM source").fetchone()[0]
        if not existing:
            run_ingest(store, str(corpus))
            run_discover(store, str(out))
            write_reports(store, str(out))
        # A demo that opens on an empty Export or KG page is a dead end: fill
        # both whenever they are missing, even for an existing register.
        if not (dist / "export-manifest.json").is_file():
            try:
                run_export(store, str(dist))
            except Exception as exc:  # noqa: BLE001 - a demo still starts
                print(f"export skipped: {exc}")
        if not (dist / "kg" / "mapping.yaml").is_file():
            try:
                generate_kg(store, dist / "kg")
            except Exception as exc:  # noqa: BLE001
                print(f"kg architecture skipped: {exc}")
    finally:
        store.close()
    return db, out, dist, corpus


def run(port: int = 8765, open_browser: bool = True,
        db_path: str | Path | None = None) -> int:
    """Serve the demo workspace, or the store named by --db when one is given."""
    root = Path.cwd()
    if db_path:
        db = Path(db_path).expanduser().resolve()
        out = db.parent / "out"
        dist = db.parent / "dist"
        out.mkdir(parents=True, exist_ok=True)
        dist.mkdir(parents=True, exist_ok=True)
        Store(db).close()          # create on first use; never seed a real store
        corpus = None
        demo = False
    else:
        db, out, dist, corpus = prepare_demo(root)
        demo = True
    url = f"http://127.0.0.1:{port}/welcome"
    print(f"{'Demo workspace' if demo else 'Workspace'}: {db}")
    if corpus:
        print(f"Corpus:         {corpus}")
    print(f"Open:           {url}")
    if open_browser:
        threading.Timer(1.2, lambda: webbrowser.open(url)).start()
    uvicorn.run(create_app(db, str(dist), str(out), demo=demo),
                host="127.0.0.1", port=port, log_level="warning")
    return 0
