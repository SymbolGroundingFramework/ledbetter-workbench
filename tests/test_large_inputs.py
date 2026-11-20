"""Large-input handling: archives, streamed mailboxes, oversize guard."""
from __future__ import annotations

import mailbox
import tarfile
import zipfile
from email.message import EmailMessage
from pathlib import Path

from ledbetter.pipeline import run_discover, run_ingest
from ledbetter.store import Store

DDL = "CREATE TABLE customer (customer_id INTEGER PRIMARY KEY);\n"


def test_zip_members_are_registered_and_parsed(tmp_path):
    archive = tmp_path / "corpus.zip"
    with zipfile.ZipFile(archive, "w") as z:
        z.writestr("schemas/customer.sql", DDL)
    store = Store(tmp_path / "studio.db")
    run_ingest(store, str(archive))
    run_discover(store, str(tmp_path / "out"))
    names = {r[0] for r in store.conn.execute("SELECT display_name FROM source")}
    assert "corpus.zip/schemas/customer.sql" in names
    assert store.conn.execute(
        "SELECT 1 FROM type_candidate WHERE kind='class' AND label='Customer'"
    ).fetchone()
    store.close()


def test_tar_members_are_registered(tmp_path):
    source = tmp_path / "customer.sql"
    source.write_text(DDL, encoding="utf-8")
    archive = tmp_path / "corpus.tar"
    with tarfile.open(archive, "w") as t:
        t.add(source, arcname="schemas/customer.sql")
    store = Store(tmp_path / "studio.db")
    run_ingest(store, str(archive))
    assert store.conn.execute(
        "SELECT 1 FROM source WHERE display_name='corpus.tar/schemas/customer.sql'"
    ).fetchone()
    store.close()


def test_mbox_is_processed_messages_at_a_time(tmp_path):
    box = mailbox.mbox(str(tmp_path / "thread.mbox"))
    box.lock()
    for i in range(50):
        msg = EmailMessage()
        msg["From"] = "D. Okafor <d.okafor@example.com>"
        msg["Date"] = "Mon, 04 Mar 2024 09:12:00 -0600"
        msg["Message-ID"] = f"<m{i}@example.com>"
        msg.set_content(f"Active customer means an account with invoice {i} in 12 months.")
        box.add(msg)
    box.flush()
    box.unlock()
    box.close()

    store = Store(tmp_path / "studio.db")
    run_ingest(store, str(tmp_path / "thread.mbox"))
    run_discover(store, str(tmp_path / "out"))
    claims = store.conn.execute("SELECT COUNT(*) FROM definition_claim").fetchone()[0]
    assert claims == 50
    store.close()


def test_zip_traversal_is_rejected(tmp_path):
    archive = tmp_path / "evil.zip"
    with zipfile.ZipFile(archive, "w") as z:
        z.writestr("../../escape.sql", DDL)
        z.writestr("safe.sql", DDL)
    store = Store(tmp_path / "studio.db")
    rows = run_ingest(store, str(archive))
    names = {r["name"] for r in rows}
    assert "evil.zip/safe.sql" in names
    assert not any("escape" in n for n in names)
    store.close()
