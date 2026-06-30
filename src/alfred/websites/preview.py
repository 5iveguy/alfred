"""
websites/preview.py — Local HTTP preview server with real terminal support.

Serves static files on http://localhost:<port>/
Exposes a real PTY terminal over WebSocket at ws://localhost:<port>/ws/terminal
Exposes runtime API endpoints for Batcave:
  GET /api/vault-state    → vault_state.json (shadow/freeze state, Batcave PID)
  GET /api/maya-summary   → Maya lead summary (total, called/uncalled, config)

Not for production hosting.
"""
from __future__ import annotations

import base64
import hashlib
import http.server
import json
import os
import select
import signal
import struct
import sys
import threading
import time
import uuid
from pathlib import Path

_REPO_ROOT         = Path(__file__).resolve().parents[3]
_VAULT_STATE_PATH  = _REPO_ROOT / "data" / "vault_state.json"
_MAYA_LEADS_FILE   = Path("/home/admin/agents/maya_agent1.0/data/leads.json")
_MAYA_CONFIG_FILE  = Path("/home/admin/agents/maya_agent1.0/config/business.json")

_BATCAVE_YAML            = _REPO_ROOT / "data" / "config" / "batcave.yaml"
_NOTE_ROUTING_YAML       = _REPO_ROOT / "data" / "config" / "batcave-note-routing.yaml"
_CAPTURE_TEMPLATES_YAML  = _REPO_ROOT / "data" / "config" / "batcave-capture-templates.yaml"
_CLIENT_CATEGORIES_YAML  = _REPO_ROOT / "data" / "config" / "batcave-client-categories.yaml"
_LANES_YAML              = _REPO_ROOT / "data" / "config" / "batcave-lanes.yaml"
_CAPTURE_DRAFTS_PATH     = _REPO_ROOT / "data" / "batcave_drafts.json"
_ALFRED_DB               = _REPO_ROOT / "data" / "alfred.db"

# Short-lived bearer tokens issued on successful PIN unlock: token → expiry ts
_active_tokens: dict[str, float] = {}

_WS_MAGIC          = "258EAFA5-E914-47DA-95CA-C5AB0DC85B11"
_CONNECTOR_MODULES = {
    "meta-ads":  "alfred.connectors.meta_ads",
    "instagram": "alfred.connectors.instagram",
    "tiktok":    "alfred.connectors.tiktok",
    "website":   "alfred.connectors.website_monitor",
    "elena":     "alfred.connectors.elena",
}


# ── Batcave config helpers ────────────────────────────────────────────────────

def _load_batcave_config() -> dict:
    """Load batcave.yaml; return {} on any failure."""
    try:
        import yaml  # noqa: PLC0415
        if _BATCAVE_YAML.exists():
            with open(_BATCAVE_YAML, encoding="utf-8") as f:
                return yaml.safe_load(f) or {}
    except Exception:
        pass
    return {}


def _issue_token(ttl: int = 3600) -> str:
    """Issue a new bearer token valid for ttl seconds. Prunes expired tokens."""
    now = time.time()
    expired = [t for t, exp in _active_tokens.items() if exp <= now]
    for t in expired:
        del _active_tokens[t]
    token = uuid.uuid4().hex
    _active_tokens[token] = now + ttl
    return token


def _validate_token(token: str) -> bool:
    exp = _active_tokens.get(token)
    return bool(exp and exp > time.time())


def _resolve_launcher() -> list[str]:
    """Return the argv list for the terminal launcher.

    Reads batcave.terminal.launcher from config (relative to repo root).
    Falls back to ['/bin/bash', '--login'] if the configured script is absent
    or not executable.
    """
    cfg = _load_batcave_config()
    rel = cfg.get("batcave", {}).get("terminal", {}).get("launcher", "bin/batcave-alfred-terminal")
    candidate = _REPO_ROOT / rel
    if candidate.exists() and os.access(str(candidate), os.X_OK):
        return [str(candidate)]
    return ["/bin/bash", "--login"]


# ── WebSocket helpers ─────────────────────────────────────────────────────────

def _ws_accept(client_key: str) -> str:
    combined = (client_key + _WS_MAGIC).encode()
    return base64.b64encode(hashlib.sha1(combined).digest()).decode()


def _recv_exact(conn, n: int) -> bytes:
    buf = b""
    while len(buf) < n:
        chunk = conn.recv(n - len(buf))
        if not chunk:
            raise ConnectionError("connection closed")
        buf += chunk
    return buf


def _ws_recv(conn) -> bytes | None:
    """Read one WebSocket frame. Returns payload bytes, b'' for ping/pong, None on close/error."""
    try:
        hdr = _recv_exact(conn, 2)
        opcode = hdr[0] & 0x0F
        masked = (hdr[1] & 0x80) != 0
        length = hdr[1] & 0x7F
        if length == 126:
            length = struct.unpack("!H", _recv_exact(conn, 2))[0]
        elif length == 127:
            length = struct.unpack("!Q", _recv_exact(conn, 8))[0]
        mask_key = _recv_exact(conn, 4) if masked else b"\x00\x00\x00\x00"
        payload = _recv_exact(conn, length)
        if masked:
            payload = bytes(b ^ mask_key[i % 4] for i, b in enumerate(payload))
        if opcode == 0x8:
            return None
        if opcode == 0x9:
            _ws_send(conn, b"", opcode=0xA)
            return b""
        return payload
    except Exception:
        return None


def _ws_send(conn, data: bytes, opcode: int = 0x2) -> None:
    """Send an unmasked WebSocket frame (server → client)."""
    length = len(data)
    if length < 126:
        hdr = struct.pack("!BB", 0x80 | opcode, length)
    elif length < 65536:
        hdr = struct.pack("!BBH", 0x80 | opcode, 126, length)
    else:
        hdr = struct.pack("!BBQ", 0x80 | opcode, 127, length)
    try:
        conn.sendall(hdr + data)
    except Exception:
        pass


# ── PTY terminal session ──────────────────────────────────────────────────────

from alfred.websites.terminal_sessions import _SESSION_MANAGER as _SESSIONS, TerminalSession  # noqa: E402


def _spawn_new_session(
    name: str | None = None,
    source_template: str = "",
) -> "TerminalSession | None":
    """Fork a new PTY session, register it, and return the TerminalSession.

    Returns None if the pty module is unavailable or if the session limit
    is reached.
    """
    if _SESSIONS.at_capacity():
        return None
    try:
        import pty  # noqa: PLC0415
    except ImportError:
        return None

    pid, fd = pty.fork()
    if pid == 0:
        os.chdir(str(_REPO_ROOT))
        env = dict(os.environ)
        env.setdefault("TERM", "xterm-256color")
        env["ALFRED_REPO_ROOT"] = str(_REPO_ROOT)
        launcher = _resolve_launcher()
        os.execvpe(launcher[0], launcher, env)
        sys.exit(1)

    session = _SESSIONS.register(pid, fd, name=name, source_template=source_template)
    return session


def _run_terminal_session_for(conn, session: "TerminalSession") -> None:
    """
    Relay raw bytes between the WebSocket socket and a live PTY session.
    Supports reattach: if the WS disconnected but the PTY is still alive,
    a new WS connection calls this function again on the same session.
    Runs in its own thread (via ThreadingHTTPServer).
    """
    fd = session.fd
    _SESSIONS.set_ws_active(session.session_id, True)
    stop = threading.Event()

    def pty_to_ws() -> None:
        try:
            while not stop.is_set():
                r, _, _ = select.select([fd], [], [], 0.25)
                if r:
                    try:
                        data = os.read(fd, 4096)
                        if data:
                            _ws_send(conn, data)
                    except OSError:
                        break
        finally:
            stop.set()
            _SESSIONS.mark_exited(session.session_id, 0)
            try:
                conn.close()
            except Exception:
                pass

    reader = threading.Thread(target=pty_to_ws, daemon=True)
    reader.start()

    try:
        while not stop.is_set():
            payload = _ws_recv(conn)
            if payload is None:
                break
            if payload:
                try:
                    os.write(fd, payload)
                except OSError:
                    break
    finally:
        stop.set()
        _SESSIONS.set_ws_active(session.session_id, False)
        reader.join(timeout=2)


# ── API helpers ───────────────────────────────────────────────────────────────

def _api_vault_state() -> bytes:
    """Serve vault_state.json as JSON. Returns empty object if unreadable."""
    try:
        if _VAULT_STATE_PATH.exists():
            with open(_VAULT_STATE_PATH, encoding="utf-8") as f:
                data = json.load(f)
        else:
            data = {}
    except Exception:
        data = {}
    return json.dumps(data).encode()


def _api_connector(provider_key: str) -> bytes:
    """Serve normalized connector summary for the given provider key."""
    module_path = _CONNECTOR_MODULES.get(provider_key)
    if not module_path:
        return json.dumps({"ok": False, "error": f"unknown provider: {provider_key}"}).encode()
    try:
        import importlib
        mod = importlib.import_module(module_path)
        return json.dumps(mod.get_summary()).encode()
    except Exception as exc:
        return json.dumps({"ok": False, "error": str(exc)}).encode()


def _api_ronin_awareness() -> bytes:
    """Serve Ronin v2 awareness fields."""
    try:
        from alfred.ronin_runtime import get_ronin_awareness
        return json.dumps(get_ronin_awareness()).encode()
    except Exception as exc:
        return json.dumps({"error": str(exc)}).encode()


def _api_maya_summary() -> bytes:
    """Serve Maya lead summary: total/called/uncalled and config context."""
    summary: dict = {
        "available": False,
        "total": 0,
        "called": 0,
        "uncalled": 0,
        "industry": "",
        "city": "",
        "limit": 0,
        "error": None,
    }
    try:
        if _MAYA_LEADS_FILE.exists():
            with open(_MAYA_LEADS_FILE, encoding="utf-8") as f:
                leads = json.load(f)
            if isinstance(leads, list):
                total    = len(leads)
                called   = sum(1 for l in leads if l.get("called"))
                uncalled = total - called
                summary.update({"available": True, "total": total,
                                 "called": called, "uncalled": uncalled})
        if _MAYA_CONFIG_FILE.exists():
            with open(_MAYA_CONFIG_FILE, encoding="utf-8") as f:
                cfg = json.load(f)
            summary["industry"] = cfg.get("industry", "")
            summary["city"]     = cfg.get("city", "")
            summary["limit"]    = cfg.get("limit", 0)
    except Exception as e:
        summary["error"] = str(e)
    return json.dumps(summary).encode()


# ── Note routing and capture helpers ─────────────────────────────────────────

def _load_client_categories() -> dict:
    try:
        import yaml  # noqa: PLC0415
        if _CLIENT_CATEGORIES_YAML.exists():
            with open(_CLIENT_CATEGORIES_YAML, encoding="utf-8") as f:
                return yaml.safe_load(f) or {}
    except Exception:
        pass
    return {}


def _load_lanes_config() -> dict:
    try:
        import yaml  # noqa: PLC0415
        if _LANES_YAML.exists():
            with open(_LANES_YAML, encoding="utf-8") as f:
                return yaml.safe_load(f) or {}
    except Exception:
        pass
    return {}


def _find_portfolio_lane(slug: str) -> "dict | None":
    cfg = _load_lanes_config()
    return next((l for l in cfg.get("portfolio_lanes", []) if l.get("slug") == slug), None)


def _alfred_db_query(sql: str, params: tuple = ()) -> list:
    """Query Alfred's SQLite DB. Returns list of row dicts. Returns [] on any error."""
    import sqlite3  # noqa: PLC0415
    conn = None
    try:
        conn = sqlite3.connect(str(_ALFRED_DB), timeout=2)
        conn.row_factory = sqlite3.Row
        cur = conn.execute(sql, params)
        return [dict(row) for row in cur.fetchall()]
    except Exception:
        return []
    finally:
        if conn:
            try:
                conn.close()
            except Exception:
                pass


def _api_batcave_health() -> bytes:
    """Health check for Batcave workspace: launcher, auth state, active sessions."""
    try:
        from alfred.websites.auth import get_auth_status  # noqa: PLC0415
        auth = get_auth_status()
    except Exception:
        auth = {}

    cfg = _load_batcave_config()
    launcher_rel = cfg.get("batcave", {}).get("terminal", {}).get("launcher", "")
    launcher_path = str(_REPO_ROOT / launcher_rel) if launcher_rel else ""
    launcher_ok = bool(launcher_path and __import__("os").path.isfile(launcher_path) and __import__("os").access(launcher_path, __import__("os").X_OK))

    return json.dumps({
        "launcher_ok":       launcher_ok,
        "launcher_path":     launcher_path,
        "training_mode":     auth.get("training_mode", False),
        "require_pin":       auth.get("require_pin", False),
        "session_pin_set":   auth.get("session_pin_set", False),
        "operator_pin_set":  auth.get("operator_pin_set", False),
        "sessions_active":   _SESSIONS.count_active(),
    }).encode()


def _api_hq_summary() -> bytes:
    """Top-strip counts for All Profit homepage, sourced from Alfred DB."""
    try:
        open_tasks = _alfred_db_query(
            "SELECT COUNT(*) AS n FROM tasks WHERE status='open' AND is_deleted=0"
        )
        blocked = _alfred_db_query(
            "SELECT COUNT(*) AS n FROM tasks "
            "WHERE status='open' AND is_deleted=0 "
            "AND (',' || COALESCE(tags,'') || ',') LIKE '%,blocked,%'"
        )
        active_projects = _alfred_db_query(
            "SELECT COUNT(*) AS n FROM projects WHERE status='active' AND is_deleted=0"
        )
        content_backlog = _alfred_db_query(
            "SELECT COUNT(*) AS n FROM content_tasks "
            "WHERE status NOT IN ('published') AND is_deleted=0"
        )
        return json.dumps({
            "open_tasks":      open_tasks[0]["n"] if open_tasks else 0,
            "blocked_tasks":   blocked[0]["n"] if blocked else 0,
            "active_projects": active_projects[0]["n"] if active_projects else 0,
            "content_backlog": content_backlog[0]["n"] if content_backlog else 0,
            "db_available":    True,
        }).encode()
    except Exception:
        return json.dumps({
            "open_tasks": 0, "blocked_tasks": 0,
            "active_projects": 0, "content_backlog": 0,
            "db_available": False,
        }).encode()


def _api_lane_summary(slug: str) -> bytes:
    """Per-lane task and content counts for Lane View."""
    lane = _find_portfolio_lane(slug)
    if not lane:
        return json.dumps({"error": "lane not found", "db_available": False}).encode()
    area = lane.get("alfred_area", "")
    if not area:
        return json.dumps({"open_tasks": 0, "blocked_tasks": 0,
                           "content_ideas": 0, "db_available": True}).encode()
    open_t = _alfred_db_query(
        "SELECT COUNT(*) n FROM tasks WHERE area=? AND status='open' AND is_deleted=0",
        (area,)
    )
    blocked = _alfred_db_query(
        "SELECT COUNT(*) n FROM tasks "
        "WHERE area=? AND status='open' AND is_deleted=0 "
        "AND (',' || COALESCE(tags,'') || ',') LIKE '%,blocked,%'",
        (area,)
    )
    ideas = _alfred_db_query(
        "SELECT COUNT(*) n FROM content_tasks WHERE status='idea' AND is_deleted=0"
    )
    return json.dumps({
        "open_tasks":    open_t[0]["n"] if open_t else 0,
        "blocked_tasks": blocked[0]["n"] if blocked else 0,
        "content_ideas": ideas[0]["n"] if ideas else 0,
        "db_available":  True,
    }).encode()


def _api_lane_tasks(slug: str) -> bytes:
    """Last 10 open tasks for a portfolio lane. Returns JSON array."""
    lane = _find_portfolio_lane(slug)
    if not lane:
        return json.dumps([]).encode()
    area = lane.get("alfred_area", "")
    if not area:
        return json.dumps([]).encode()
    rows = _alfred_db_query(
        "SELECT title, priority, due_date, tags FROM tasks "
        "WHERE area=? AND status='open' AND is_deleted=0 "
        "ORDER BY pinned DESC, created_at DESC LIMIT 10",
        (area,)
    )
    return json.dumps(rows).encode()


def _api_search(query: str, area: str = "", tag: str = "") -> bytes:
    """Cross-resource text search across Alfred DB: tasks, projects, content.

    area — Alfred area slug (ops, vlog, ronin…); coarse classification filter.
    tag  — lane differentiation tag (alfred_tag from batcave-lanes.yaml);
           filters tasks/projects whose tags column contains this value.
           content_tasks has no tags or area column — always title-only.
    """
    results: dict = {"tasks": [], "projects": [], "content": [], "query": query}
    if not query or len(query.strip()) < 2:
        return json.dumps(results).encode()
    q = f"%{query.strip()}%"
    try:
        area_clause = "AND area=? "        if area else ""
        tag_clause  = "AND tags LIKE ? "   if tag  else ""
        area_params: tuple = (area,)       if area else ()
        tag_params:  tuple = (f"%{tag.strip()}%",) if tag else ()
        row_filter = area_clause + tag_clause
        row_params = area_params + tag_params
        results["tasks"] = _alfred_db_query(
            f"SELECT title, status, priority, tags, area FROM tasks "
            f"WHERE is_deleted=0 AND (title LIKE ? OR tags LIKE ?) {row_filter}"
            f"ORDER BY created_at DESC LIMIT 15",
            (q, q) + row_params,
        )
        results["projects"] = _alfred_db_query(
            f"SELECT name AS title, status, tags, area FROM projects "
            f"WHERE is_deleted=0 AND (name LIKE ? OR tags LIKE ?) {row_filter}"
            f"ORDER BY created_at DESC LIMIT 8",
            (q, q) + row_params,
        )
        # content_tasks: title-only search. No tags/area columns — lane filter not applicable.
        results["content"] = _alfred_db_query(
            "SELECT title, status FROM content_tasks "
            "WHERE is_deleted=0 AND title LIKE ? "
            "ORDER BY created_at DESC LIMIT 8",
            (q,),
        )
    except Exception:
        pass
    return json.dumps(results).encode()


def _load_note_routing() -> list:
    try:
        import yaml  # noqa: PLC0415
        if _NOTE_ROUTING_YAML.exists():
            with open(_NOTE_ROUTING_YAML, encoding="utf-8") as f:
                data = yaml.safe_load(f) or {}
            return data.get("note_types", [])
    except Exception:
        pass
    return []


def _load_capture_templates() -> list:
    try:
        import yaml  # noqa: PLC0415
        if _CAPTURE_TEMPLATES_YAML.exists():
            with open(_CAPTURE_TEMPLATES_YAML, encoding="utf-8") as f:
                data = yaml.safe_load(f) or {}
            return data.get("templates", [])
    except Exception:
        pass
    return []


def _load_capture_drafts() -> list:
    try:
        if _CAPTURE_DRAFTS_PATH.exists():
            with open(_CAPTURE_DRAFTS_PATH, encoding="utf-8") as f:
                return json.load(f)
    except Exception:
        pass
    return []


def _save_capture_drafts(drafts: list) -> None:
    _CAPTURE_DRAFTS_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(_CAPTURE_DRAFTS_PATH, "w", encoding="utf-8") as f:
        json.dump(drafts, f, indent=2)


def _render_note_markdown(note_type: str, title: str, frontmatter_fields: dict, sections: dict) -> str:
    """Produce a markdown note with YAML frontmatter and H2 section headers."""
    import yaml  # noqa: PLC0415
    fm = {"note_type": note_type, "title": title}
    fm.update(frontmatter_fields)
    fm_text = yaml.safe_dump(fm, default_flow_style=False, allow_unicode=True).rstrip()
    lines = [f"---\n{fm_text}\n---", f"", f"# {title}", ""]
    for section_name, content in sections.items():
        lines.append(f"## {section_name}")
        lines.append("")
        if content and content.strip():
            lines.append(content.strip())
        lines.append("")
    return "\n".join(lines)


def _resolve_note_destination(note_type: str) -> "Path | None":
    """Return the absolute output path for a note_type based on routing config."""
    routing = _load_note_routing()
    entry = next((r for r in routing if r.get("note_type") == note_type), None)
    if not entry:
        return None
    bc_cfg = _load_batcave_config()
    obs_root = bc_cfg.get("batcave", {}).get("capture", {}).get("obsidian_root", "")
    fallback = _REPO_ROOT / bc_cfg.get("batcave", {}).get("capture", {}).get("output_root", "data/imports/notesinbox")
    dest_folder = entry.get("destination_folder", "00-Inbox/Untriaged")
    if obs_root and Path(obs_root).exists():
        return Path(obs_root) / dest_folder
    return fallback / dest_folder


def _api_save_note(body: dict) -> bytes:
    """Save a structured note to the resolved destination folder."""
    from datetime import datetime, timezone  # noqa: PLC0415
    note_type    = body.get("note_type", "quick_capture")
    title        = (body.get("title") or "untitled").strip()
    fm_fields    = body.get("frontmatter_fields", {})
    sections     = body.get("sections", {})

    dest_dir = _resolve_note_destination(note_type)
    if dest_dir is None:
        return json.dumps({"ok": False, "error": f"unknown note_type: {note_type}"}).encode()

    try:
        dest_dir.mkdir(parents=True, exist_ok=True)
        ts = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
        safe_title = "".join(c if c.isalnum() or c in " -_" else "-" for c in title)[:60].strip("-")
        filename = f"{ts}-{safe_title}.md"
        filepath = dest_dir / filename
        content = _render_note_markdown(note_type, title, fm_fields, sections)
        with open(filepath, "w", encoding="utf-8") as f:
            f.write(content)
        return json.dumps({"ok": True, "path": str(filepath), "note_type": note_type}).encode()
    except Exception as exc:
        return json.dumps({"ok": False, "error": str(exc)}).encode()


def _api_upsert_draft(body: dict) -> bytes:
    from datetime import datetime, timezone  # noqa: PLC0415
    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    drafts = _load_capture_drafts()
    draft_id = body.get("draft_id") or uuid.uuid4().hex[:8]
    existing = next((d for d in drafts if d.get("draft_id") == draft_id), None)
    draft = {
        "draft_id":      draft_id,
        "note_type":     body.get("note_type", ""),
        "template_slug": body.get("template_slug", ""),
        "title":         body.get("title", ""),
        "frontmatter_fields": body.get("frontmatter_fields", {}),
        "sections":      body.get("sections", {}),
        "raw_text":      body.get("raw_text", ""),
        "target":        body.get("target", "note"),
        "created_at":    existing.get("created_at") if existing else now,
        "updated_at":    now,
    }
    if existing:
        idx = next(i for i, d in enumerate(drafts) if d["draft_id"] == draft_id)
        drafts[idx] = draft
    else:
        drafts.append(draft)
    _save_capture_drafts(drafts)
    return json.dumps({"ok": True, "draft_id": draft_id}).encode()


def _api_delete_draft(draft_id: str) -> bytes:
    drafts = _load_capture_drafts()
    before = len(drafts)
    drafts = [d for d in drafts if d.get("draft_id") != draft_id]
    _save_capture_drafts(drafts)
    return json.dumps({"ok": before != len(drafts)}).encode()


# ── HTTP handler ──────────────────────────────────────────────────────────────

class _BatcaveHandler(http.server.SimpleHTTPRequestHandler):
    def do_GET(self) -> None:  # type: ignore[override]
        path = self.path.split("?")[0]
        if path == "/ws/terminal" or path.startswith("/ws/terminal/"):
            if self.headers.get("Upgrade", "").lower() == "websocket":
                self._upgrade_to_terminal()
            else:
                self.send_error(400, "WebSocket upgrade required for /ws/terminal")
            return
        if path == "/api/vault-state":
            self._send_json(_api_vault_state())
            return
        if path == "/api/maya-summary":
            self._send_json(_api_maya_summary())
            return
        if path.startswith("/api/connectors/"):
            key = path[len("/api/connectors/"):]
            self._send_json(_api_connector(key))
            return
        if path == "/api/ronin-awareness":
            self._send_json(_api_ronin_awareness())
            return
        if path == "/api/auth/status":
            from alfred.websites.auth import get_auth_status  # noqa: PLC0415
            self._send_json(json.dumps(get_auth_status()).encode())
            return
        if path == "/api/batcave/health":
            self._send_json(_api_batcave_health())
            return
        if path == "/api/terminals":
            _SESSIONS.prune_dead()
            self._send_json(json.dumps(_SESSIONS.list_sessions()).encode())
            return
        if path.startswith("/api/terminals/") and path.endswith("/status"):
            sid = path[len("/api/terminals/"):-len("/status")]
            s = _SESSIONS.get(sid)
            resp = s.to_dict() if s else {"error": "not found"}
            self._send_json(json.dumps(resp).encode())
            return
        if path == "/api/capture/note-types":
            self._send_json(json.dumps(_load_note_routing()).encode())
            return
        if path == "/api/capture/templates":
            self._send_json(json.dumps(_load_capture_templates()).encode())
            return
        if path == "/api/capture/drafts":
            self._send_json(json.dumps(_load_capture_drafts()).encode())
            return
        if path == "/api/clients/categories":
            self._send_json(json.dumps(_load_client_categories()).encode())
            return
        if path == "/api/clients/lanes":
            cfg = _load_lanes_config()
            self._send_json(json.dumps(cfg.get("lanes", [])).encode())
            return
        if path == "/api/portfolio/lanes":
            cfg = _load_lanes_config()
            self._send_json(json.dumps(cfg.get("portfolio_lanes", [])).encode())
            return
        if path == "/api/hq/summary":
            self._send_json(_api_hq_summary())
            return
        if path.startswith("/api/lanes/") and path.endswith("/summary"):
            slug = path[len("/api/lanes/"):-len("/summary")]
            self._send_json(_api_lane_summary(slug))
            return
        if path.startswith("/api/lanes/") and path.endswith("/tasks"):
            slug = path[len("/api/lanes/"):-len("/tasks")]
            self._send_json(_api_lane_tasks(slug))
            return
        if path == "/api/search":
            from urllib.parse import parse_qs, urlparse  # noqa: PLC0415
            qs  = parse_qs(urlparse(self.path).query)
            q   = (qs.get("q")    or [""])[0]
            ar  = (qs.get("area") or [""])[0]
            tag = (qs.get("tag")  or [""])[0]
            self._send_json(_api_search(q, ar, tag))
            return
        super().do_GET()

    def do_POST(self) -> None:
        path = self.path.split("?")[0]
        length = int(self.headers.get("Content-Length", 0))
        body: dict = {}
        if length > 0:
            try:
                body = json.loads(self.rfile.read(length))
            except Exception:
                body = {}
        if path == "/api/auth/unlock":
            from alfred.websites.auth import check_and_verify_pin  # noqa: PLC0415
            pin = body.get("pin", "")
            result = check_and_verify_pin(pin, allow_fallback=False)
            if result.get("ok"):
                result["session_token"] = _issue_token()
            self._send_json(json.dumps(result).encode())
            return
        if path == "/api/auth/unlock-fallback":
            from alfred.websites.auth import check_and_verify_pin  # noqa: PLC0415
            if not body.get("override"):
                self._send_json(json.dumps({"ok": False, "reason": "override_flag_required"}).encode())
                return
            pin = body.get("pin", "")
            result = check_and_verify_pin(pin, allow_fallback=True)
            if result.get("ok"):
                result["session_token"] = _issue_token()
            self._send_json(json.dumps(result).encode())
            return
        if path == "/api/terminals/create":
            name = body.get("name")
            tmpl = body.get("source_template", "")
            bc_cfg = _load_batcave_config()
            max_t = bc_cfg.get("batcave", {}).get("terminal", {}).get("session", {}).get("max_terminals", 8)
            if _SESSIONS.count_active() >= max_t:
                self._send_json(json.dumps({"error": "max_sessions_reached"}).encode())
                return
            session = _spawn_new_session(name=name, source_template=tmpl)
            if session:
                self._send_json(json.dumps(session.to_dict()).encode())
            else:
                self._send_json(json.dumps({"error": "spawn_failed"}).encode())
            return
        if path.startswith("/api/terminals/") and path.endswith("/rename"):
            sid = path[len("/api/terminals/"):-len("/rename")]
            ok = _SESSIONS.rename(sid, body.get("name", ""))
            self._send_json(json.dumps({"ok": ok}).encode())
            return
        if path.startswith("/api/terminals/") and path.endswith("/kill"):
            sid = path[len("/api/terminals/"):-len("/kill")]
            ok = _SESSIONS.kill(sid)
            self._send_json(json.dumps({"ok": ok}).encode())
            return
        if path == "/api/capture/notes/save":
            self._send_json(_api_save_note(body))
            return
        if path == "/api/capture/drafts":
            self._send_json(_api_upsert_draft(body))
            return
        self.send_error(404)

    def do_DELETE(self) -> None:
        path = self.path.split("?")[0]
        if path.startswith("/api/capture/drafts/"):
            draft_id = path[len("/api/capture/drafts/"):]
            self._send_json(_api_delete_draft(draft_id))
            return
        self.send_error(404)

    def _send_json(self, body: bytes) -> None:
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        self.wfile.write(body)

    def _upgrade_to_terminal(self) -> None:
        from urllib.parse import parse_qs, urlparse  # noqa: PLC0415

        # PIN gate check
        bc_cfg = _load_batcave_config()
        require_pin = bc_cfg.get("batcave", {}).get("terminal", {}).get("auth", {}).get("require_pin", False)
        if require_pin:
            qs = parse_qs(urlparse(self.path).query)
            token = (qs.get("token") or [""])[0]
            if not _validate_token(token):
                self.send_error(401, "PIN gate: valid session token required")
                return

        # Parse optional session_id from /ws/terminal/<session_id>
        raw_path = urlparse(self.path).path.rstrip("/")
        prefix = "/ws/terminal/"
        session_id = raw_path[len(prefix):] if raw_path.startswith(prefix) else None

        # Complete WebSocket handshake
        key = self.headers.get("Sec-WebSocket-Key", "")
        self.send_response(101, "Switching Protocols")
        self.send_header("Upgrade", "websocket")
        self.send_header("Connection", "Upgrade")
        self.send_header("Sec-WebSocket-Accept", _ws_accept(key))
        self.end_headers()
        self.wfile.flush()

        if session_id:
            session = _SESSIONS.get(session_id)
            if session and session.is_alive():
                _run_terminal_session_for(self.connection, session)
            else:
                _ws_send(self.connection, b"\r\n\x1b[31m[session not found or dead]\x1b[0m\r\n")
        else:
            # Create new session
            max_t = bc_cfg.get("batcave", {}).get("terminal", {}).get("session", {}).get("max_terminals", 8)
            if _SESSIONS.count_active() >= max_t:
                _ws_send(self.connection, b"\r\n\x1b[31m[max terminal sessions reached]\x1b[0m\r\n")
                return
            session = _spawn_new_session()
            if session:
                _run_terminal_session_for(self.connection, session)
            else:
                _ws_send(self.connection, b"\r\n\x1b[31m[failed to spawn terminal session]\x1b[0m\r\n")

    def log_message(self, fmt: str, *args: object) -> None:  # type: ignore[override]
        pass


# ── Entry point ───────────────────────────────────────────────────────────────

def serve_project(slug: str, port: int = 8000) -> None:
    public_dir = _REPO_ROOT / "artifacts" / "websites" / slug / "public"
    if not public_dir.exists():
        print(
            f"Error: build output not found: {public_dir}\n"
            f"  Run first: alfred website-build {slug}",
            file=sys.stderr,
        )
        sys.exit(1)

    os.chdir(public_dir)

    server = http.server.ThreadingHTTPServer(("", port), _BatcaveHandler)
    server.allow_reuse_address = True

    print(f"\n  [local preview only — not production hosting]")
    print(f"  URL      : http://localhost:{port}/")
    print(f"  Terminal : ws://localhost:{port}/ws/terminal")
    print(f"  Serving  : {public_dir}")
    print(f"  Stop     : Ctrl+C\n")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n  Preview server stopped.")
