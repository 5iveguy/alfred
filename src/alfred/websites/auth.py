"""
websites/auth.py — Batcave terminal PIN gate and auth state.

PIN hashes are stored in data/config/batcave.yaml under
batcave.terminal.auth.session_pin_hash and operator_fallback_pin_hash.

Runtime state (attempt counter, lockout timestamp, unlock audit) is
stored in data/batcave_auth.json (gitignored, created lazily).

Short-lived bearer tokens are issued on successful unlock and held
in memory by preview.py (_active_tokens dict). The WS URL includes
?token=<token> when the PIN gate is enabled.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import os
import time
import uuid
from pathlib import Path

_REPO_ROOT      = Path(__file__).resolve().parents[3]
_BATCAVE_YAML   = _REPO_ROOT / "data" / "config" / "batcave.yaml"
_AUTH_STATE     = _REPO_ROOT / "data" / "batcave_auth.json"

_DEFAULT_AUTH_STATE: dict = {
    "attempts": 0,
    "lockout_until": None,
    "last_unlock_ts": None,
    "last_unlock_actor": None,
    "training_mode_enabled_ts": None,
}


# ── Config I/O ────────────────────────────────────────────────────────────────

def _load_batcave_cfg() -> dict:
    try:
        import yaml  # noqa: PLC0415
        if _BATCAVE_YAML.exists():
            with open(_BATCAVE_YAML, encoding="utf-8") as f:
                return yaml.safe_load(f) or {}
    except Exception:
        pass
    return {}


def _write_batcave_cfg(cfg: dict) -> None:
    import yaml  # noqa: PLC0415
    with open(_BATCAVE_YAML, "w", encoding="utf-8") as f:
        yaml.safe_dump(cfg, f, default_flow_style=False, allow_unicode=True)


def _auth_cfg(cfg: dict | None = None) -> dict:
    """Return the batcave.terminal.auth sub-dict."""
    return (cfg or _load_batcave_cfg()).get("batcave", {}).get("terminal", {}).get("auth", {})


# ── Auth state I/O ────────────────────────────────────────────────────────────

def _load_auth_state() -> dict:
    try:
        if _AUTH_STATE.exists():
            with open(_AUTH_STATE, encoding="utf-8") as f:
                data = json.load(f)
            return {**_DEFAULT_AUTH_STATE, **data}
    except Exception:
        pass
    return dict(_DEFAULT_AUTH_STATE)


def _save_auth_state(state: dict) -> None:
    _AUTH_STATE.parent.mkdir(parents=True, exist_ok=True)
    with open(_AUTH_STATE, "w", encoding="utf-8") as f:
        json.dump(state, f, indent=2)


# ── PIN helpers ───────────────────────────────────────────────────────────────

def hash_pin(pin: str) -> str:
    return hashlib.sha256(pin.encode()).hexdigest()


def verify_pin(pin: str, stored_hash: str) -> bool:
    if not stored_hash:
        return False
    return hmac.compare_digest(hash_pin(pin), stored_hash)


# ── Unlock logic ──────────────────────────────────────────────────────────────

def check_and_verify_pin(pin: str, allow_fallback: bool = False) -> dict:
    """
    Attempt to unlock the terminal gate with the given PIN.

    Returns {ok, reason, locked_until}.
    If no hashes are configured the gate passes through (ok=True, reason='no_pin_configured').
    """
    cfg  = _load_batcave_cfg()
    acfg = _auth_cfg(cfg)
    state = _load_auth_state()

    max_attempts     = int(acfg.get("max_attempts", 5))
    lockout_seconds  = int(acfg.get("lockout_seconds", 300))
    session_hash     = acfg.get("session_pin_hash", "") or ""
    fallback_hash    = acfg.get("operator_fallback_pin_hash", "") or ""

    # Check lockout
    if state.get("lockout_until"):
        remaining = state["lockout_until"] - time.time()
        if remaining > 0:
            return {"ok": False, "reason": "locked_out", "locked_until": state["lockout_until"]}
        else:
            state["attempts"] = 0
            state["lockout_until"] = None

    # No hashes configured → pass through
    if not session_hash and not fallback_hash:
        return {"ok": True, "reason": "no_pin_configured", "locked_until": None}

    # Determine which hash to check
    active_hash = session_hash if session_hash else fallback_hash
    matched = verify_pin(pin, active_hash)

    # Also allow fallback hash when explicitly requested
    if not matched and allow_fallback and fallback_hash:
        matched = verify_pin(pin, fallback_hash)

    if matched:
        state["attempts"] = 0
        state["lockout_until"] = None
        state["last_unlock_ts"] = time.time()
        state["last_unlock_actor"] = "operator" if allow_fallback else "session"
        _save_auth_state(state)
        return {"ok": True, "reason": "verified", "locked_until": None}

    # Failed attempt
    state["attempts"] = state.get("attempts", 0) + 1
    if state["attempts"] >= max_attempts:
        state["lockout_until"] = time.time() + lockout_seconds
    _save_auth_state(state)

    return {
        "ok": False,
        "reason": "wrong_pin",
        "locked_until": state.get("lockout_until"),
        "attempts_remaining": max(0, max_attempts - state["attempts"]),
    }


def get_auth_status() -> dict:
    cfg   = _load_batcave_cfg()
    acfg  = _auth_cfg(cfg)
    state = _load_auth_state()

    max_att     = int(acfg.get("max_attempts", 5))
    session_hash = acfg.get("session_pin_hash", "") or ""
    fallback_hash = acfg.get("operator_fallback_pin_hash", "") or ""
    training_mode = cfg.get("batcave", {}).get("workspace", {}).get("training_mode", False)

    locked_until = state.get("lockout_until")
    is_locked = bool(locked_until and locked_until > time.time())

    return {
        "require_pin":        bool(acfg.get("require_pin", False)),
        "session_pin_set":    bool(session_hash),
        "operator_pin_set":   bool(fallback_hash),
        "is_locked":          is_locked,
        "locked_until":       locked_until if is_locked else None,
        "attempts":           state.get("attempts", 0),
        "attempts_remaining": max(0, max_att - state.get("attempts", 0)),
        "last_unlock_ts":     state.get("last_unlock_ts"),
        "last_unlock_actor":  state.get("last_unlock_actor"),
        "training_mode":      bool(training_mode),
    }


# ── PIN management ────────────────────────────────────────────────────────────

def set_session_pin(pin: str) -> None:
    cfg = _load_batcave_cfg()
    auth = cfg.setdefault("batcave", {}).setdefault("terminal", {}).setdefault("auth", {})
    auth["session_pin_hash"] = hash_pin(pin)
    _write_batcave_cfg(cfg)
    state = _load_auth_state()
    state["attempts"] = 0
    state["lockout_until"] = None
    _save_auth_state(state)


def clear_session_pin() -> None:
    cfg = _load_batcave_cfg()
    auth = cfg.setdefault("batcave", {}).setdefault("terminal", {}).setdefault("auth", {})
    auth["session_pin_hash"] = ""
    _write_batcave_cfg(cfg)


def set_operator_pin(pin: str) -> None:
    cfg = _load_batcave_cfg()
    auth = cfg.setdefault("batcave", {}).setdefault("terminal", {}).setdefault("auth", {})
    auth["operator_fallback_pin_hash"] = hash_pin(pin)
    _write_batcave_cfg(cfg)


def clear_all_pins() -> None:
    cfg = _load_batcave_cfg()
    auth = cfg.setdefault("batcave", {}).setdefault("terminal", {}).setdefault("auth", {})
    auth["session_pin_hash"] = ""
    auth["operator_fallback_pin_hash"] = ""
    _write_batcave_cfg(cfg)
    state = _load_auth_state()
    state["attempts"] = 0
    state["lockout_until"] = None
    _save_auth_state(state)


# ── Training mode ─────────────────────────────────────────────────────────────

def enable_training_mode() -> None:
    cfg = _load_batcave_cfg()
    cfg.setdefault("batcave", {}).setdefault("workspace", {})["training_mode"] = True
    # Clear session PIN so a new one must be set before unlocking
    auth = cfg.setdefault("batcave", {}).setdefault("terminal", {}).setdefault("auth", {})
    auth["session_pin_hash"] = ""
    _write_batcave_cfg(cfg)
    state = _load_auth_state()
    state["training_mode_enabled_ts"] = time.time()
    state["attempts"] = 0
    state["lockout_until"] = None
    _save_auth_state(state)


def disable_training_mode() -> None:
    cfg = _load_batcave_cfg()
    cfg.setdefault("batcave", {}).setdefault("workspace", {})["training_mode"] = False
    _write_batcave_cfg(cfg)
