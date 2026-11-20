"""Alignment Pack: a versioned mapping contract to an adopted profile.

A mapping is a row with status, never an assertion by implication.  Unmapped
classes stay unresolved and the pack declares that loss.
"""
from __future__ import annotations

from pathlib import Path

import yaml

from .store import Store, now, uid

MATCH_TYPES = ("exact", "close", "broader", "narrower", "related",
               "candidate", "rejected")
STATUSES = ("candidate", "asserted", "rejected", "unresolved")


def ensure_profile(store: Store, name: str, version: str,
                   iri: str | None = None, authority: str | None = None,
                   license_: str | None = None) -> str:
    row = store.conn.execute(
        "SELECT profile_id FROM profile WHERE name=? AND version=?",
        (name, version)).fetchone()
    if row:
        return row["profile_id"]
    profile_id = uid("profile", name, version)
    store.conn.execute(
        """INSERT INTO profile (profile_id, name, version, iri, license,
                                reasoning, authority)
           VALUES (?,?,?,?,?, 'none', ?)""",
        (profile_id, name, version, iri, license_, authority))
    store.conn.commit()
    return profile_id


def profiles(store: Store):
    return store.conn.execute(
        "SELECT * FROM profile ORDER BY name, version").fetchall()


def find_profile(store: Store, spec: str):
    name, _, version = spec.partition("@")
    return store.conn.execute(
        "SELECT * FROM profile WHERE name=? AND version=?",
        (name, version)).fetchone()


def set_mapping(store: Store, candidate_id: str, profile_id: str,
                target_iri: str, match_type: str, reviewer: str,
                basis: str | None = None, status: str = "candidate") -> dict:
    if match_type not in MATCH_TYPES:
        raise ValueError(f"unknown match type: {match_type}")
    if status not in STATUSES:
        raise ValueError(f"unknown mapping status: {status}")
    if not reviewer or not reviewer.strip():
        raise ValueError("a named reviewer is required")
    candidate = store.conn.execute(
        "SELECT * FROM type_candidate WHERE candidate_id=?", (candidate_id,)).fetchone()
    if candidate is None:
        raise ValueError(f"no such candidate: {candidate_id}")
    profile = store.conn.execute(
        "SELECT * FROM profile WHERE profile_id=?", (profile_id,)).fetchone()
    if profile is None:
        raise ValueError(f"no such profile: {profile_id}")
    if not target_iri.strip():
        raise ValueError("target IRI is required")

    existing = store.conn.execute(
        "SELECT * FROM mapping WHERE candidate_id=? AND profile_id=?",
        (candidate_id, profile_id)).fetchone()
    before = dict(existing) if existing else {}
    if existing:
        store.conn.execute(
            """UPDATE mapping SET target_iri=?, match_type=?, assessment_basis=?,
               reviewer=?, status=?, effective_date=? WHERE mapping_id=?""",
            (target_iri, match_type, basis, reviewer, status, now(),
             existing["mapping_id"]))
        mapping_id = existing["mapping_id"]
    else:
        mapping_id = uid("mapping", candidate_id, profile_id)
        store.conn.execute(
            """INSERT INTO mapping
               (mapping_id, candidate_id, profile_id, target_iri, match_type,
                assessment_basis, reviewer, status, effective_date, created_at)
               VALUES (?,?,?,?,?,?,?,?,?,?)""",
            (mapping_id, candidate_id, profile_id, target_iri, match_type,
             basis, reviewer, status, now(), now()))
    store.conn.commit()
    store.add_review_event(
        "mapping", mapping_id, "edit", reviewer.strip(),
        note=basis, before=before,
        after={"target_iri": target_iri, "match_type": match_type,
               "status": status, "candidate": candidate["label"]})
    return {"mapping_id": mapping_id, "candidate": candidate["label"],
            "target_iri": target_iri, "match_type": match_type, "status": status}


def mappings(store: Store, profile_id: str | None = None):
    sql = """SELECT m.*, c.label AS candidate_label, c.kind,
                    c.standing AS candidate_standing, p.name AS profile_name,
                    p.version AS profile_version
             FROM mapping m
             JOIN type_candidate c USING (candidate_id)
             JOIN profile p USING (profile_id)"""
    params = []
    if profile_id:
        sql += " WHERE m.profile_id=?"
        params.append(profile_id)
    sql += " ORDER BY c.label"
    return store.conn.execute(sql, params).fetchall()


def coverage(store: Store, profile_id: str) -> dict:
    classes = store.conn.execute(
        "SELECT * FROM type_candidate WHERE kind='class' ORDER BY label").fetchall()
    mapped = {m["candidate_id"]: m for m in store.conn.execute(
        "SELECT * FROM mapping WHERE profile_id=?", (profile_id,))}
    unmapped = [c for c in classes if c["candidate_id"] not in mapped]
    by_match: dict[str, int] = {}
    asserted = 0
    for m in mapped.values():
        by_match[m["match_type"]] = by_match.get(m["match_type"], 0) + 1
        if m["status"] == "asserted":
            asserted += 1
    return {
        "profile_id": profile_id,
        "classes": len(classes),
        "mapped": len(mapped),
        "unmapped": unmapped,
        "by_match": by_match,
        "asserted": asserted,
        "candidate_mappings": len(mapped) - asserted,
    }


def export_pack(store: Store, profile_id: str, out_path: str | Path) -> dict:
    profile = store.conn.execute(
        "SELECT * FROM profile WHERE profile_id=?", (profile_id,)).fetchone()
    if profile is None:
        raise ValueError(f"no such profile: {profile_id}")
    cov = coverage(store, profile_id)
    rows = mappings(store, profile_id)
    entries = []
    for m in rows:
        prov = store.provenance_for(m["candidate_id"]) or {}
        entries.append({
            "candidate": m["candidate_label"],
            "kind": m["kind"],
            "candidate_standing": m["candidate_standing"],
            "target_iri": m["target_iri"],
            "match_type": m["match_type"],
            "status": m["status"],
            "reviewer": m["reviewer"],
            "basis": m["assessment_basis"],
            "evidence": {"source": prov.get("source"),
                         "selector": str(prov.get("selector") or ""),
                         "quote": prov.get("quote")},
        })
    loss = [
        f"{len(cov['unmapped'])} class(es) have no mapping and stay unresolved.",
        f"{cov['candidate_mappings']} mapping(s) are candidate status, not asserted.",
        "Evidence multiplicity is reduced to one span per candidate.",
        "Review events, scope, and bitemporal validity are not encoded in this pack.",
    ]
    pack = {
        "profile": {"name": profile["name"], "version": profile["version"],
                    "iri": profile["iri"], "license": profile["license"],
                    "authority": profile["authority"]},
        "generated_at": now(),
        "mappings": entries,
        "unresolved": [c["label"] for c in cov["unmapped"]],
        "coverage": {"classes": cov["classes"], "mapped": cov["mapped"],
                     "asserted": cov["asserted"], "by_match": cov["by_match"]},
        "declared_loss": loss,
    }
    path = Path(out_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(yaml.safe_dump(pack, sort_keys=False, allow_unicode=True),
                    encoding="utf-8")
    if not path.read_text(encoding="utf-8").strip():
        raise RuntimeError("empty Alignment Pack")
    return {"path": str(path), "mappings": len(entries),
            "unresolved": len(cov["unmapped"]), "pack": pack}
