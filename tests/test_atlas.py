"""Calhoun Industrial Group end-to-end fixture."""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

from ledbetter.lexicon import ground
from ledbetter.pipeline import run_discover, run_ingest
from ledbetter.profile import add_profile_candidates, profile_database
from ledbetter.store import Store

CORPUS = Path(__file__).resolve().parents[1] / "corpus" / "atlas"


@pytest.fixture(scope="session", autouse=True)
def atlas_database():
    """The Atlas database is generated, not committed: a clone has no binary.
    The generator is deterministic and takes about a second."""
    database = CORPUS / "atlas.db"
    if not database.exists():
        subprocess.run(
            [sys.executable, str(CORPUS / "tools" / "generate_atlas.py")],
            check=True, cwd=str(CORPUS.parents[1]),
            stdout=subprocess.DEVNULL)
    assert database.exists(), "atlas.db could not be generated"
    yield


def test_atlas_end_to_end(tmp_path):
    store = Store(tmp_path / "studio.db")
    run_ingest(store, str(CORPUS))
    run_discover(store, str(tmp_path / "out"))
    one = lambda sql: store.conn.execute(sql).fetchone()[0]
    assert one("SELECT COUNT(*) FROM source_table") == 30
    assert one("SELECT COUNT(*) FROM type_candidate WHERE kind='class'") >= 30
    assert one("SELECT COUNT(*) FROM definition_claim") >= 20
    domains = {r[0] for r in store.conn.execute("SELECT name FROM domain")}
    assert {"CRM", "ERP", "Finance", "HR", "Marketing", "Product",
            "Warehouse", "Support"} <= domains

    result = profile_database(store, CORPUS / "atlas.db", tmp_path / "out")
    assert result["tables"] == 30
    assert result["columns"] == 193
    assert one("SELECT COUNT(*) FROM data_profile WHERE candidate_key=1") >= 40
    added = add_profile_candidates(store, result["source_id"])
    assert added["keys"] >= 40

    stats = ground(store, None, "atlas")
    # Capturing DDL comments turned many ghosts into private senses: a term
    # with a definition is bound, not ghosted. Both are still proposals.
    assert stats["private"] >= 20
    assert stats["private"] + stats["ghost"] >= 20
    assert one("SELECT COUNT(*) FROM term_link WHERE status='proposed'") >= 10
    store.close()
