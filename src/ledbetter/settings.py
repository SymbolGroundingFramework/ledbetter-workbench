"""Settings, and the one credential the workbench uses.

The OpenRouter key is **never stored by the workbench**. It is read from
``OPENROUTER_KEY`` (or ``OPENROUTER_API_KEY``), in this order:

1. the process environment;
2. the user's persistent environment (``HKCU\\Environment``), which is where
   ``setx`` writes on Windows.  This is read at every analysis, so a key set
   while the app is running is picked up without a restart;
3. the machine environment
   (``HKLM\\SYSTEM\\CurrentControlSet\\Control\\Session Manager\\Environment``).

A key saved by an earlier build is deleted on load: the settings file is for
paths and model names, not secrets.
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

ENV_NAMES = ("OPENROUTER_KEY", "OPENROUTER_API_KEY")
LEGACY_FIELDS = ("openrouter_api_key", "openrouter_api_key_sealed")

# key, label, background, ink, accent, scheme — matches base.html's CSS blocks.
THEMES = (
    ("steel-amber", "Steel & Amber", "#eef0f1", "#1b2226", "#c46a1b", "light"),
    ("concrete-crimson", "Concrete & Crimson", "#ecece9", "#1c1c19", "#b3261e", "light"),
    ("signal-red", "Signal Red", "#141414", "#f2efe9", "#d7263d", "dark"),
    ("safety-orange", "Safety Orange", "#171411", "#f7f0e4", "#f26b21", "dark"),
    ("blueprint", "Blueprint", "#0b1722", "#e7eef5", "#8fc1e3", "dark"),
    ("ledger", "Ledger", "#f4efe5", "#232019", "#8a3d2f", "light"),
)
THEME_KEYS = frozenset(theme[0] for theme in THEMES)
DEFAULT_THEME = "steel-amber"


def theme_or_default(value: str | None) -> str:
    """An unknown or missing palette falls back rather than breaking the page."""
    return value if value in THEME_KEYS else DEFAULT_THEME


def path_for(db_path: str | Path) -> Path:
    return Path(db_path).with_suffix(".settings.json")


def load(db_path: str | Path) -> dict:
    """Read settings, dropping any credential an older build stored."""
    path = path_for(db_path)
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    if not isinstance(data, dict):
        return {}
    if purge_stored_key(data):
        try:
            save(db_path, data)
        except OSError:
            pass
    return data


def save(db_path: str | Path, settings: dict) -> None:
    path = path_for(db_path)
    path.write_text(json.dumps(settings, indent=2), encoding="utf-8")


def purge_stored_key(settings: dict) -> bool:
    """Remove credential fields left by an older build. True if any existed."""
    removed = False
    for field in LEGACY_FIELDS:
        if field in settings:
            settings.pop(field, None)
            removed = True
    return removed


# ---------------------------------------------------------------------------
# Environment resolution
# ---------------------------------------------------------------------------
def _process_env() -> tuple[str, str] | None:
    for name in ENV_NAMES:
        value = (os.environ.get(name) or "").strip()
        if value:
            return value, "process"
    return None


def _registry_env() -> tuple[str, str] | None:
    """Persisted environment, so `setx` is seen without restarting the app."""
    if sys.platform != "win32":
        return None
    try:
        import winreg
    except ImportError:  # pragma: no cover - Windows only
        return None

    locations = (
        (winreg.HKEY_CURRENT_USER, r"Environment", "user"),
        (winreg.HKEY_LOCAL_MACHINE,
         r"SYSTEM\CurrentControlSet\Control\Session Manager\Environment",
         "machine"),
    )
    for root, subkey, layer in locations:
        try:
            with winreg.OpenKey(root, subkey) as key:
                for name in ENV_NAMES:
                    try:
                        value, kind = winreg.QueryValueEx(key, name)
                    except OSError:
                        continue
                    if not isinstance(value, str):
                        continue
                    if kind == winreg.REG_EXPAND_SZ:
                        try:
                            value = winreg.ExpandEnvironmentStrings(value)
                        except OSError:
                            pass
                    value = value.strip()
                    if value:
                        return value, layer
        except OSError:
            continue
    return None


def _mercury_registry() -> tuple[str, str] | None:
    """The legacy wrapper credential, read last and named as legacy.

    The bundled wrapper falls back to ``SOFTWARE\\MercuryLabs\\MERCURY_KEY`` when
    no environment key exists. The workbench has to know that, or Settings
    reports one credential while the request uses another.
    """
    if sys.platform != "win32":
        return None
    try:
        import winreg
    except ImportError:  # pragma: no cover - Windows only
        return None
    for hive in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
        try:
            with winreg.OpenKey(hive, r"SOFTWARE\MercuryLabs") as key:
                value, _ = winreg.QueryValueEx(key, "MERCURY_KEY")
                if isinstance(value, str) and value.strip():
                    return value.strip(), "legacy"
        except OSError:
            continue
    return None


def resolve_key(settings: dict | None = None) -> tuple[str | None, str]:
    """The key to use, and where it came from.

    ``settings`` is accepted for call-site compatibility and is never read for
    a credential: paths and models live there, secrets do not.
    """
    found = _process_env() or _registry_env() or _mercury_registry()
    if found:
        return found
    return None, "none"


def key_source(settings: dict | None = None) -> str:
    return resolve_key(settings)[1]


def fingerprint(key: str | None) -> str:
    """Enough to recognize a key, not enough to use it."""
    if not key:
        return ""
    tail = key[-4:] if len(key) >= 4 else key
    return f"...{tail}"


def describe(source: str) -> str:
    return {
        "process": "this process's environment",
        "user": "your user environment (setx)",
        "machine": "the machine environment",
        "legacy": "the legacy MercuryLabs registry key",
        "none": "nowhere",
    }.get(source, source)


def llm_status(settings: dict | None = None) -> dict:
    """What the model configuration actually is, in words a user can act on.

    `configured` means an analysis can use a model right now: OpenRouter with a
    key, or Ollama with an endpoint.
    """
    data = settings or {}
    enabled = bool(data.get("llm_enabled"))
    provider = (data.get("llm_provider") or "openrouter").lower()
    key, origin = resolve_key(data)
    if provider == "ollama":
        model = data.get("ollama_model") or "qwen3:8b"
        endpoint = data.get("ollama_url") or "http://127.0.0.1:11434/api/generate"
        return {
            "enabled": enabled, "provider": "ollama", "model": model,
            "endpoint": endpoint, "key_origin": "not required",
            "configured": enabled, "reason": (
                "Ollama is local: no key is needed, but the server must be running."
                if enabled else
                "No model is connected. The ontology — concepts, relationships, "
                "taxonomy, rules — will be empty; only structure is extracted."),
        }
    model = data.get("openrouter_model") or "deepseek/deepseek-v4.1-flash-1017"
    configured = enabled and bool(key)
    if not enabled:
        reason = ("No model is connected. The ontology — concepts, relationships, "
                  "taxonomy, prose rules — will be empty; only structure is "
                  "extracted. Connect OpenRouter or Ollama in Settings.")
    elif not key:
        reason = ("No model is connected: OPENROUTER_KEY is not set. Without a "
                  "model the ontology is empty — only structure is extracted. "
                  "Set the key, or switch to a local Ollama model (no key).")
    else:
        reason = f"Ready to call {model}."
    return {
        "enabled": enabled, "provider": "openrouter", "model": model,
        "endpoint": "", "key_origin": describe(origin),
        "key_fingerprint": fingerprint(key), "configured": configured,
        "reason": reason,
    }


def for_connection_test(options, timeout: int = 15):
    """A copy of the analysis options bounded for a one-line probe.

    The test button exists so a user finds out quickly; inheriting a 90-second
    analysis timeout (plus retries) makes a dead endpoint look like a hang.
    """
    import dataclasses
    return dataclasses.replace(options, timeout=min(timeout, options.timeout),
                               retries=0, repairs=0)
