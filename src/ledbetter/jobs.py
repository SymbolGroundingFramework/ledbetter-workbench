"""Background analysis jobs with stage progress, cancel, and retry."""
from __future__ import annotations

import secrets
import threading
from pathlib import Path

from .exporters import run_export
from .kg import generate as generate_kg
from .llm_extract import LLMOptions
from . import settings as app_settings
from .pipeline import run_discover, run_ingest
from .report import write_completion, write_reports
from .tablematch import adjudicate as adjudicate_tables
from .reconcile import plan as reconcile_plan
from .reconcile import propose as reconcile_corpus
from .store import Store, now
from .validate import run_validate

STAGES = ("ingest", "discover", "report")
STAGE_SETS = {
    "quick": ("ingest", "discover", "report"),
    # Deep finishes the package instead of leaving three buttons for later.
    "deep": ("ingest", "discover", "reconcile", "report", "export", "kg",
             "validate"),
}
PROGRESS = {"ingest": 15, "discover": 35, "reconcile": 55, "report": 65,
            "export": 76, "kg": 88, "validate": 96}


def create_job(db_path: str | Path, folder: str, out_dir: str,
               mode: str = "quick", dist_dir: str = "") -> dict:
    job_id = "job-" + secrets.token_hex(8)
    store = Store(db_path)
    try:
        store.conn.execute(
            """INSERT INTO analysis_job
               (job_id, folder, out_dir, dist_dir, mode, status, stage, progress,
                files, message, error, cancel_requested, created_at)
               VALUES (?,?,?,?,?, 'queued', 'queued', 0, 0, 'queued', NULL, 0, ?)""",
            (job_id, folder, out_dir, dist_dir, mode, now()))
        store.conn.commit()
        return get_job(db_path, job_id) or {}
    finally:
        store.close()


def get_job(db_path: str | Path, job_id: str) -> dict | None:
    store = Store(db_path)
    try:
        row = store.conn.execute(
            "SELECT * FROM analysis_job WHERE job_id=?", (job_id,)).fetchone()
        return dict(row) if row else None
    finally:
        store.close()


def list_jobs(db_path: str | Path, limit: int = 10) -> list[dict]:
    store = Store(db_path)
    try:
        return [dict(r) for r in store.conn.execute(
            "SELECT * FROM analysis_job ORDER BY created_at DESC LIMIT ?", (limit,))]
    finally:
        store.close()


def mark_interrupted(db_path: str | Path) -> None:
    store = Store(db_path)
    try:
        store.conn.execute(
            "UPDATE analysis_job SET status='interrupted', "
            "message='process stopped before completion' WHERE status='running'")
        store.conn.commit()
    finally:
        store.close()


def cancel_job(db_path: str | Path, job_id: str) -> None:
    store = Store(db_path)
    try:
        store.conn.execute(
            "UPDATE analysis_job SET cancel_requested=1, message='cancel requested' "
            "WHERE job_id=? AND status IN ('queued','running')", (job_id,))
        store.conn.commit()
    finally:
        store.close()


def _update(db_path: str | Path, job_id: str, **fields) -> None:
    allowed = {"status", "stage", "progress", "files", "message", "error",
               "started_at", "finished_at"}
    fields = {k: v for k, v in fields.items() if k in allowed}
    if not fields:
        return
    store = Store(db_path)
    try:
        sets = ", ".join(f"{k}=?" for k in fields)
        store.conn.execute(f"UPDATE analysis_job SET {sets} WHERE job_id=?",
                           (*fields.values(), job_id))
        store.conn.commit()
    finally:
        store.close()


def _settings(db_path: str | Path) -> dict:
    return app_settings.load(db_path)


def _llm_options(db_path: str | Path) -> LLMOptions | None:
    """The analysis model, or None for a deterministic run.

    An unset toggle means "use the model when a key resolves", so the UI and the
    CLI agree. An explicit off is respected. Without a key there is no call that
    could work, so the run is deterministic rather than waiting on one.
    """
    data = _settings(db_path)
    toggle = data.get("llm_enabled")
    provider = (data.get("llm_provider") or "openrouter").lower()
    if provider == "ollama":
        if toggle is False:
            return None
        return LLMOptions(
            enabled=True, source="ollama",
            model=data.get("ollama_model") or "qwen3:8b",
            base_url=data.get("ollama_url") or "http://127.0.0.1:11434/api/generate",
        )
    key, _source = app_settings.resolve_key(data)
    if toggle is False or not key:
        return None
    return LLMOptions(
        enabled=True, source="openrouter",
        model=data.get("openrouter_model") or "deepseek/deepseek-v4.1-flash-1017",
        api_key=key,
    )


def run_job(db_path: str | Path, job_id: str) -> None:
    job = get_job(db_path, job_id)
    if not job:
        return
    _update(db_path, job_id, status="running", started_at=now(),
            message="starting")
    llm = _llm_options(db_path)
    stages = STAGE_SETS.get((job.get("mode") or "quick").lower(),
                            STAGE_SETS["quick"])
    dist = Path(job.get("dist_dir") or "") \
        if (job.get("dist_dir") or "").strip() else Path(job["out_dir"]).parent / "dist"

    def on_file(done: int, total: int, name: str) -> None:
        span = PROGRESS["discover"] - 20
        _update(db_path, job_id, files=done,
                progress=20 + int(span * done / max(1, total)),
                message=f"discovering {done}/{total}: {name}")

    try:
        for stage in stages:
            current = get_job(db_path, job_id)
            if current and current["cancel_requested"]:
                _update(db_path, job_id, status="canceled",
                        message="canceled before " + stage, finished_at=now())
                try:
                    write_completion(db_path, job["out_dir"],
                                     get_job(db_path, job_id) or job)
                except Exception:  # noqa: BLE001
                    pass
                return
            _update(db_path, job_id, stage=stage,
                    progress=max(0, PROGRESS[stage] - 10),
                    message=f"{stage}: starting")
            store = Store(db_path)
            try:
                if stage == "ingest":
                    rows = run_ingest(store, job["folder"])
                    _update(db_path, job_id, files=len(rows),
                            progress=PROGRESS[stage],
                            message=f"registered {len(rows)} file(s)")
                elif stage == "discover":
                    run_discover(store, job["out_dir"], llm=llm,
                                 progress=on_file)
                    _update(db_path, job_id, files=len(store.sources()),
                            progress=PROGRESS[stage],
                            message="candidates, domains, and conflicts built")
                elif stage == "reconcile":
                    if llm is None:
                        _update(db_path, job_id, progress=PROGRESS[stage],
                                message="reconciliation skipped: LLM is off")
                    else:
                        info = reconcile_plan(store, llm.pair_limit, llm.sweep_terms)
                        _update(db_path, job_id, progress=PROGRESS[stage] - 12,
                                message=(f"reconciliation: {info['terms']} grounded term(s), "
                                         f"{info['pairs']} candidate pair(s), "
                                         f"about {info['calls']} call(s) planned"))

                        def on_pass(done: int, total: int, label: str) -> None:
                            span = 12
                            _update(db_path, job_id,
                                    progress=PROGRESS[stage] - 12
                                    + int(span * done / max(1, total)),
                                    message=f"reconciliation: {label} {done}/{total}")

                        stats = reconcile_corpus(store, llm, job["out_dir"],
                                                 progress=on_pass)
                        try:
                            adjudicate_tables(store, llm, job["out_dir"], limit=8)
                        except Exception:  # noqa: BLE001 - table alignment is additive
                            pass
                        _update(db_path, job_id, progress=PROGRESS[stage],
                                message=(f"reconciliation: {stats['accepted']} proposal(s) "
                                         f"from {stats['pairs']} pair(s), "
                                         f"{stats['calls']} call(s)"))
                elif stage == "report":
                    write_reports(store, job["out_dir"])
                    _update(db_path, job_id, progress=PROGRESS[stage],
                            message="register and reports written")
                elif stage == "export":
                    run_export(store, dist)
                    _update(db_path, job_id, progress=PROGRESS[stage],
                            message=f"standards exports written to {dist}")
                elif stage == "kg":
                    generate_kg(store, dist / "kg")
                    _update(db_path, job_id, progress=PROGRESS[stage],
                            message="KG architecture pack generated")
                elif stage == "validate":
                    try:
                        result = run_validate(dist / "shapes.ttl",
                                              dist / "ontology-candidate.ttl", dist)
                        verdict = ("conforms" if result["conforms"]
                                   else "violations")
                    except Exception as exc:  # noqa: BLE001 - a check, not a gate
                        verdict = f"could not run ({type(exc).__name__})"
                    _update(db_path, job_id, progress=PROGRESS[stage],
                            message=f"conformance: {verdict}")
            finally:
                store.close()
        _update(db_path, job_id, status="completed", progress=100,
                message="analysis complete", finished_at=now())
        try:
            write_completion(db_path, job["out_dir"], get_job(db_path, job_id) or job)
        except Exception:  # noqa: BLE001 - a report must never fail a run
            pass
    except Exception as exc:  # noqa: BLE001 - job errors belong in the row
        _update(db_path, job_id, status="failed", error=str(exc),
                message="analysis failed", finished_at=now())


def start_thread(db_path: str | Path, job_id: str) -> None:
    threading.Thread(target=run_job, args=(str(db_path), job_id),
                     daemon=True).start()
