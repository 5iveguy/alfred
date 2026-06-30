"""
websites/terminal_sessions.py — Multi-session PTY terminal manager for Batcave.

Each terminal tab gets its own PTY process and WebSocket connection.
Sessions are registered here after pty.fork() succeeds; preview.py
calls the lifecycle methods as WS connections open and close.

Reattach semantics: if a WS disconnects but the child process is still
alive, a new WS can reattach to the same PTY fd. The bash process and
its history survive across WS reconnects.
"""
from __future__ import annotations

import os
import signal
import threading
import time
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Optional


def _utcnow() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


@dataclass
class TerminalSession:
    session_id: str
    name: str
    pid: int
    fd: int
    created_at: str
    source_template: str = ""
    exit_code: Optional[int] = None
    exit_ts: Optional[str] = None
    ws_active: bool = False

    def is_alive(self) -> bool:
        """True if the child process is still running."""
        if self.exit_code is not None:
            return False
        try:
            os.kill(self.pid, 0)
            return True
        except (ProcessLookupError, PermissionError):
            return False

    def to_dict(self) -> dict:
        """Serializable summary — fd is intentionally excluded."""
        return {
            "session_id":      self.session_id,
            "name":            self.name,
            "pid":             self.pid,
            "created_at":      self.created_at,
            "source_template": self.source_template,
            "exit_code":       self.exit_code,
            "exit_ts":         self.exit_ts,
            "ws_active":       self.ws_active,
            "alive":           self.is_alive(),
        }


class TerminalSessionManager:
    def __init__(self, max_sessions: int = 8) -> None:
        self._sessions: dict[str, TerminalSession] = {}
        self._lock = threading.Lock()
        self._max = max_sessions
        self._counter = 0

    def _next_name(self, hint: Optional[str] = None) -> str:
        if hint:
            return hint
        self._counter += 1
        return f"term-{self._counter}"

    def register(
        self,
        pid: int,
        fd: int,
        *,
        name: Optional[str] = None,
        source_template: str = "",
    ) -> TerminalSession:
        """Register a new session after a successful pty.fork()."""
        with self._lock:
            session_id = uuid.uuid4().hex[:8]
            session = TerminalSession(
                session_id=session_id,
                name=self._next_name(name),
                pid=pid,
                fd=fd,
                created_at=_utcnow(),
                source_template=source_template,
            )
            self._sessions[session_id] = session
            return session

    def get(self, session_id: str) -> Optional[TerminalSession]:
        with self._lock:
            return self._sessions.get(session_id)

    def list_sessions(self) -> list[dict]:
        with self._lock:
            return [s.to_dict() for s in self._sessions.values()]

    def rename(self, session_id: str, new_name: str) -> bool:
        with self._lock:
            s = self._sessions.get(session_id)
            if s and new_name.strip():
                s.name = new_name.strip()
                return True
            return False

    def kill(self, session_id: str) -> bool:
        """Send SIGTERM → wait 0.3s → SIGKILL if alive. Close fd. Mark exited."""
        with self._lock:
            s = self._sessions.get(session_id)
            if not s:
                return False
        try:
            os.kill(s.pid, signal.SIGTERM)
            time.sleep(0.3)
            if s.is_alive():
                os.kill(s.pid, signal.SIGKILL)
        except Exception:
            pass
        try:
            os.close(s.fd)
        except Exception:
            pass
        self.mark_exited(session_id, -1)
        return True

    def mark_exited(self, session_id: str, exit_code: int) -> None:
        with self._lock:
            s = self._sessions.get(session_id)
            if s and s.exit_code is None:
                s.exit_code = exit_code
                s.exit_ts = _utcnow()
                s.ws_active = False

    def set_ws_active(self, session_id: str, active: bool) -> None:
        with self._lock:
            s = self._sessions.get(session_id)
            if s:
                s.ws_active = active

    def count_active(self) -> int:
        with self._lock:
            return sum(1 for s in self._sessions.values() if s.is_alive())

    def at_capacity(self) -> bool:
        return self.count_active() >= self._max

    def prune_dead(self, max_keep_dead: int = 20) -> int:
        """Remove dead sessions beyond max_keep_dead. Returns count removed."""
        with self._lock:
            dead = [sid for sid, s in self._sessions.items() if not s.is_alive()]
            to_remove = dead if max_keep_dead == 0 else dead[:-max_keep_dead] if len(dead) > max_keep_dead else []
            for sid in to_remove:
                del self._sessions[sid]
            return len(to_remove)


# Module-level singleton imported by preview.py
_SESSION_MANAGER = TerminalSessionManager()
