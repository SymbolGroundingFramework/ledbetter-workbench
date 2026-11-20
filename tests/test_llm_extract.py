"""LLM-assisted extraction tests. No network: the wrapper is stubbed."""
from __future__ import annotations

import json
from pathlib import Path

from ledbetter.llm_extract import (LLMOptions, build_prompt, extract_sources,
                                   resolve_model)
from ledbetter.pipeline import run_discover, run_ingest
from ledbetter.store import Store

SOURCE = '''"""Widget service."""
# A widget is a thing used by operations.
def make_widget():
    return {"kind": "widget"}
'''

CANNED = """<answer>
{"definitions": [
  {"term": "Widget", "definition": "A widget is a thing used by operations.",
   "holder": "A. Person", "asserted_at": "2025-01-01",
   "quote": "A widget is a thing used by operations."},
  {"term": "Ghost", "definition": "An invented term that is not in the file.",
   "holder": null, "asserted_at": null, "quote": "this quote is absent from the source"}
],
 "concepts": [
  {"name": "Widget", "parent": null, "quote": "A widget is a thing used by operations."}
 ],
 "relations": [
  {"subject": "Widget", "predicate": "used by", "object": "Operations",
   "quote": "A widget is a thing used by operations."}
 ]}
</answer>"""


def _corpus(tmp_path: Path) -> Path:
    root = tmp_path / "corpus"
    root.mkdir()
    (root / "widget_service.py").write_text(SOURCE, encoding="utf-8")
    return root


def test_prompt_has_required_sections():
    prompt = build_prompt("text", "x.py", "code")
    for tag in ("<system>", "<context>", "<rules>", "<output_format>", "<reminder>"):
        assert tag in prompt


def test_llamacpp_alias_resolves_to_local_default():
    assert resolve_model(LLMOptions(source="llamacpp")) == "qwen3.8-27b"
    assert resolve_model(LLMOptions(source="qwen", model="Llama-3.2-3B")) == "Llama-3.2-3B"
    assert resolve_model(LLMOptions(source="openrouter")) == "deepseek/deepseek-v4.1-flash-1017"
    assert resolve_model(LLMOptions(source="ollama")) == "qwen3:8b"


def test_llm_items_require_verifiable_quotes(tmp_path, monkeypatch):
    calls = []

    def fake_wrapper(prompt, options, out_dir):
        calls.append(prompt)
        return CANNED, None

    monkeypatch.setattr("ledbetter.llm_extract.run_wrapper", fake_wrapper)
    store = Store(tmp_path / "studio.db")
    run_ingest(store, str(_corpus(tmp_path)))
    options = LLMOptions(enabled=True, model="stub", max_calls=1,
                         wrapper=Path("unused"))
    run_discover(store, str(tmp_path / "out"), llm=options)

    claims = store.definition_claims()
    assert len(claims) == 1                       # Ghost rejected on quote
    assert claims[0]["term"] == "Widget"
    assert claims[0]["holder"] == "A. Person"

    from ledbetter.llm_extract import PROMPT_VERSION
    extractors = {r[0] for r in store.conn.execute(
        "SELECT DISTINCT extractor FROM type_candidate WHERE extractor LIKE 'llm:%'")}
    assert extractors == {f"llm:stub@{PROMPT_VERSION}"}
    assert store.conn.execute(
        "SELECT 1 FROM type_candidate WHERE kind='class' AND label='Widget'").fetchone()
    assert store.conn.execute(
        "SELECT 1 FROM type_candidate WHERE kind='relation' "
        "AND label='Widget --used by--> Operations'").fetchone()

    gap = store.conn.execute(
        "SELECT reason FROM gap_item WHERE reason LIKE '%rejected%'").fetchone()
    assert gap and "1" in gap["reason"]
    assert json.loads((tmp_path / "out" / "llm-run.json").read_text())["calls"] == 1
    store.close()


def test_wrapper_failure_is_a_gap_not_a_crash(tmp_path, monkeypatch):
    def failing(prompt, options, out_dir):
        return None, "credential missing"

    monkeypatch.setattr("ledbetter.llm_extract.run_wrapper", failing)
    store = Store(tmp_path / "studio.db")
    run_ingest(store, str(_corpus(tmp_path)))
    run_discover(store, str(tmp_path / "out"),
                 llm=LLMOptions(enabled=True, model="stub", max_calls=1))
    gap = store.conn.execute(
        "SELECT reason FROM gap_item WHERE reason LIKE 'LLM unavailable%'").fetchone()
    assert gap and "credential missing" in gap["reason"]
    assert store.conn.execute("SELECT COUNT(*) FROM source_table").fetchone()[0] == 0
    store.close()


def test_unexpected_wrapper_error_is_a_gap_not_a_failed_run(tmp_path, monkeypatch):
    def exploding(prompt, options, out_dir):
        raise RuntimeError("os is not defined")

    monkeypatch.setattr("ledbetter.llm_extract.run_wrapper", exploding)
    store = Store(tmp_path / "studio.db")
    run_ingest(store, str(_corpus(tmp_path)))
    run_discover(store, str(tmp_path / "out"),
                 llm=LLMOptions(enabled=True, model="stub", max_calls=1))

    gap = store.conn.execute(
        "SELECT reason FROM gap_item WHERE reason LIKE 'LLM%'").fetchone()
    assert gap and "RuntimeError: os is not defined" in gap["reason"]
    # The deterministic pass still lands: an LLM fault never fails a run.
    assert store.sources()
    store.close()


def test_real_wrapper_spawns_subprocess_with_env(tmp_path):
    """Exercises the real run_wrapper: environment, argv, response file."""
    stub = tmp_path / "stub_wrapper.py"
    stub.write_text(
        "import sys\n"
        "a = sys.argv[1:]\n"
        "open(a[a.index('--out-file') + 1], 'w', encoding='utf-8').write(\n"
        "    '<answer>{\"definitions\": [], \"concepts\": [], \"relations\": []}</answer>')\n",
        encoding="utf-8")

    from ledbetter.llm_extract import run_wrapper
    options = LLMOptions(enabled=True, source="openrouter", model="stub",
                         api_key="sk-test", wrapper=stub)
    raw, error = run_wrapper("prompt text", options, tmp_path / "out")
    assert error is None
    assert raw.startswith("<answer>")
    assert (tmp_path / "out" / "llm").is_dir()


def test_wrapper_calls_only_flags_the_vendored_cli_accepts(tmp_path):
    """The vendored wrapper takes --in-file/--out-file/--source/--temp/--model."""
    stub = tmp_path / "strict_wrapper.py"
    stub.write_text(
        "import sys\n"
        "allowed = {'--in-file', '--out-file', '--source', '--temp', '--model',\n"
        "           '--verbose'}\n"
        "for arg in sys.argv[1:]:\n"
        "    if arg.startswith('--') and arg not in allowed:\n"
        "        sys.exit(3)\n"
        "a = sys.argv[1:]\n"
        "open(a[a.index('--out-file') + 1], 'w', encoding='utf-8').write('<answer>{}</answer>')\n",
        encoding="utf-8")

    from ledbetter.llm_extract import _wrapper_source, run_wrapper
    options = LLMOptions(enabled=True, source="openrouter", model="stub",
                         api_key="sk-test", wrapper=stub)
    raw, error = run_wrapper("prompt", options, tmp_path / "out")
    assert error is None, error
    assert raw == "<answer>{}</answer>"

    assert _wrapper_source("openrouter") == "cloud"
    assert _wrapper_source("ollama") == "local"
    assert _wrapper_source("qwen") == "llama"


GHOST_RELATION = """<answer>{"definitions": [], "concepts": [],
 "relations": [{"subject": "GhostEntity", "predicate": "has", "object": "Widget",
   "file": "widget_service.py",
   "quote": "A widget is a thing used by operations."}]}</answer>"""


def test_transient_failure_is_retried(tmp_path, monkeypatch):
    attempts = []

    def flaky(prompt, options, out_dir):
        attempts.append(1)
        if len(attempts) == 1:
            return None, "HTTP 503 temporarily unavailable"
        return CANNED, None

    monkeypatch.setattr("ledbetter.llm_extract.run_wrapper", flaky)
    store = Store(tmp_path / "studio.db")
    run_ingest(store, str(_corpus(tmp_path)))
    run_discover(store, str(tmp_path / "out"),
                 llm=LLMOptions(enabled=True, model="stub", max_calls=1, retries=1))
    assert len(attempts) == 2
    assert store.definition_claims()
    store.close()


def test_permanent_failure_is_not_retried(tmp_path, monkeypatch):
    attempts = []

    def denied(prompt, options, out_dir):
        attempts.append(1)
        return None, "HTTP 401 unauthorized"

    monkeypatch.setattr("ledbetter.llm_extract.run_wrapper", denied)
    store = Store(tmp_path / "studio.db")
    run_ingest(store, str(_corpus(tmp_path)))
    run_discover(store, str(tmp_path / "out"),
                 llm=LLMOptions(enabled=True, model="stub", max_calls=1, retries=2))
    assert len(attempts) == 1
    gap = store.conn.execute(
        "SELECT reason FROM gap_item WHERE reason LIKE 'LLM unavailable%'").fetchone()
    assert gap and "401" in gap["reason"]
    store.close()


def test_relation_with_an_invented_subject_is_rejected(tmp_path, monkeypatch):
    monkeypatch.setattr("ledbetter.llm_extract.run_wrapper",
                        lambda prompt, options, out: (GHOST_RELATION, None))
    store = Store(tmp_path / "studio.db")
    run_ingest(store, str(_corpus(tmp_path)))
    run_discover(store, str(tmp_path / "out"),
                 llm=LLMOptions(enabled=True, model="stub", max_calls=1))
    assert not store.conn.execute(
        "SELECT 1 FROM type_candidate WHERE kind='relation'").fetchone()
    gap = store.conn.execute(
        "SELECT reason FROM gap_item WHERE reason LIKE '%endpoint%'").fetchone()
    assert gap is not None
    store.close()


FRAMED = """<answer>{"definitions": [
 {"term": "Archived employee",
  "definition": "An archived employee must not receive a new assignment.",
  "holder": null, "asserted_at": null, "assertion_mode": "policy",
  "polarity": "positive", "conditions": ["employment status is archived"],
  "exceptions": [], "file": "widget_service.py",
  "quote": "A widget is a thing used by operations."},
 {"term": "Ghost scenario",
  "definition": "A hypothetical rule that must never become a stored definition.",
  "holder": null, "asserted_at": null, "assertion_mode": "hypothetical",
  "file": "widget_service.py",
  "quote": "A widget is a thing used by operations."}
]}</answer>"""


def test_claim_framing_is_stored_and_hypothetical_is_rejected(tmp_path, monkeypatch):
    monkeypatch.setattr("ledbetter.llm_extract.run_wrapper",
                        lambda prompt, options, out: (FRAMED, None))
    store = Store(tmp_path / "studio.db")
    run_ingest(store, str(_corpus(tmp_path)))
    run_discover(store, str(tmp_path / "out"),
                 llm=LLMOptions(enabled=True, model="stub", max_calls=1))

    row = store.conn.execute(
        """SELECT term, assertion_mode, polarity, conditions
           FROM definition_claim WHERE term='Archived employee'""").fetchone()
    assert row is not None
    assert row["assertion_mode"] == "policy"
    # The rule text contains "must not", but the source affirms it.
    assert row["polarity"] == "positive"
    assert "archived" in row["conditions"]

    ghost = store.conn.execute(
        "SELECT 1 FROM definition_claim WHERE term='Ghost scenario'").fetchone()
    assert ghost is None
    store.close()


def test_unparseable_response_is_repaired_once(tmp_path, monkeypatch):
    calls = []

    def flaky(prompt, options, out_dir):
        calls.append(prompt)
        if len(calls) == 1:
            return "this is not JSON at all", None
        return CANNED, None

    monkeypatch.setattr("ledbetter.llm_extract.run_wrapper", flaky)
    store = Store(tmp_path / "studio.db")
    run_ingest(store, str(_corpus(tmp_path)))
    run_discover(store, str(tmp_path / "out"),
                 llm=LLMOptions(enabled=True, model="stub", max_calls=1))
    assert len(calls) == 2
    assert "<repair_instruction>" in calls[1]
    assert store.definition_claims()
    import json
    stats = json.loads((tmp_path / "out" / "llm-run.json").read_text())
    assert stats["repairs"] == 1
    store.close()


def test_repair_is_bounded_and_fails_cleanly(tmp_path, monkeypatch):
    calls = []

    def broken(prompt, options, out_dir):
        calls.append(prompt)
        return "still not JSON", None

    monkeypatch.setattr("ledbetter.llm_extract.run_wrapper", broken)
    store = Store(tmp_path / "studio.db")
    run_ingest(store, str(_corpus(tmp_path)))
    run_discover(store, str(tmp_path / "out"),
                 llm=LLMOptions(enabled=True, model="stub", max_calls=1))
    assert len(calls) == 2          # original plus exactly one repair
    gap = store.conn.execute(
        "SELECT reason FROM gap_item WHERE reason LIKE '%unparseable%'").fetchone()
    assert gap is not None
    store.close()
