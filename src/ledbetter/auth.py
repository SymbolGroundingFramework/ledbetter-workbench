"""Local users and role checks.

This is honest RBAC, not authentication theatre: passwords are PBKDF2-hashed,
sessions are signed cookies, and roles gate the HTTP mutation surface.  The
CLI remains a local admin shell — it cannot verify a human, only record the
actor string it is given.
"""
from __future__ import annotations

import hashlib
import hmac
import secrets

from .store import Store, now, uid

ROLE_RANK = {"viewer": 0, "reviewer": 1, "admin": 2}
ROLES = tuple(ROLE_RANK)
ITERATIONS = 200_000


def hash_password(password: str, salt: str | None = None) -> tuple[str, str]:
    salt = salt or secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"),
                                 bytes.fromhex(salt), ITERATIONS)
    return salt, digest.hex()


def add_user(store: Store, name: str, role: str, password: str) -> dict:
    name = (name or "").strip()
    if not name:
        raise ValueError("user name is required")
    if role not in ROLE_RANK:
        raise ValueError(f"unknown role: {role}")
    if len(password or "") < 8:
        raise ValueError("password must be at least 8 characters")
    salt, digest = hash_password(password)
    user_id = uid("user", name.lower())
    try:
        store.conn.execute(
            """INSERT INTO app_user (user_id, name, role, pw_salt, pw_hash,
                                     created_at, disabled)
               VALUES (?,?,?,?,?,?,0)""",
            (user_id, name, role, salt, digest, now()))
    except Exception as exc:
        if "UNIQUE" in str(exc).upper():
            raise ValueError(f"user already exists: {name}") from exc
        raise
    store.conn.commit()
    return {"user_id": user_id, "name": name, "role": role}


def users(store: Store):
    return store.conn.execute(
        "SELECT user_id, name, role, created_at, disabled FROM app_user "
        "ORDER BY name").fetchall()


def get_user(store: Store, name: str):
    return store.conn.execute(
        "SELECT * FROM app_user WHERE name=? AND disabled=0", (name,)).fetchone()


def authenticate(store: Store, name: str, password: str):
    row = get_user(store, name)
    if row is None:
        return None
    salt, expected = row["pw_salt"], row["pw_hash"]
    _, actual = hash_password(password or "", salt)
    return row if hmac.compare_digest(expected, actual) else None


def allowed(role: str | None, minimum: str) -> bool:
    if role not in ROLE_RANK:
        return False
    return ROLE_RANK[role] >= ROLE_RANK[minimum]
