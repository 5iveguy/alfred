"""
tasks.py — Alfred v1 task management.

pinned   = floats to top of list
priority = critical / high / medium / low

Display-state derivation (from tags, presentation-layer only):
  blocked tag     → BLOCKED
  delegated tag   → DELEGATED  (grouped under WAITING on the board)
  waiting tag     → WAITING
  in-progress tag → IN PROGRESS
  otherwise       → OPEN

Marker slot order: pinned first, delegated second.
Recency-based reordering is not possible without per-field update timestamps;
this deterministic order is the stable fallback.

Commands:
  task-add, task-list, task-board, task-show, task-update, task-done, task-delete
  task-active  (alias for task-board)
"""

import sqlite3
from datetime import date

from .helpers import (
    ask, ask_clearable, ask_tags, ask_multiline,
    ask_text, ask_optional_text, ask_choice,
    ask_pinned, format_tags, format_tags_display,
    record_hash,
    confirm_delete, print_summary, PRIORITY_ORDER,
    VALID_AREAS, VALID_PRIORITIES,
)
from .theme import (
    RST, YELLOW, DIM, RED, ORANGE, CYAN,
    col, status_color, priority_color,
)

_BOARD_GROUPS = ["OPEN", "IN PROGRESS", "WAITING", "BLOCKED"]
_VALID_STATUSES = ["open", "done"]


# ── Display-state helpers ─────────────────────────────────────────────────────

def _display_state(tags: str | None, status: str) -> str:
    tag_list = [t.strip().lower() for t in (tags or "").split(",") if t.strip()]
    if "blocked" in tag_list:
        return "BLOCKED"
    if "delegated" in tag_list:
        return "DELEGATED"
    if "waiting" in tag_list:
        return "WAITING"
    if "in-progress" in tag_list:
        return "IN PROGRESS"
    if status == "done":
        return "DONE"
    return "OPEN"


def _top_tags(tags_disp: str, n: int = 3) -> str:
    if not tags_disp:
        return ""
    parts = [t.strip() for t in tags_disp.split(",") if t.strip()]
    return ", ".join(parts[:n])


def _trunc(text: str, width: int) -> str:
    """Truncate with ellipsis marker when text exceeds width."""
    if len(text) <= width:
        return text
    return text[:width - 1] + "…"


# ── Theme helpers for task display ───────────────────────────────────────────

def _state_code(state: str) -> str:
    s = state.upper()
    if s in ("BLOCKED",):            return RED
    if s in ("DONE",):               return DIM
    if s in ("DELEGATED", "WAITING"): return CYAN
    if s == "IN PROGRESS":           return YELLOW
    return ""  # OPEN — no color (terminal default)

def _pri_code(p: str | None) -> str:
    v = (p or "").lower()
    if v == "critical":  return RED
    if v == "high":      return ORANGE
    if v == "medium":    return YELLOW
    return ""


# ── Task row renderer (shared between list and board) ─────────────────────────

def _render_row(row: sqlite3.Row, today: str, *, show_state: bool = True) -> None:
    """Print one task row. show_state=True for list view, False for board view.

    Field order (list):  state  markers  id  title  area  pri  tags  due
    Field order (board): markers  id  title  area  pri  tags  due
    Markers: pinned first, delegated second (deterministic fallback — no per-field timestamps).
    Tags omitted cleanly when absent; never merged with ID.
    """
    delegated, tags_disp = format_tags_display(row["tags"])
    state     = _display_state(row["tags"], row["status"])
    pin_mark  = "📌" if row["pinned"] else "  "
    dlg_mark  = "⚙" if delegated else " "
    id_col    = f"[{row['id']}]".ljust(5)
    title_col = _trunc(row["title"], 22).ljust(22)
    area_col  = f"area={row['area'] or '—'}".ljust(16)
    pri_col   = f"pri={row['priority'] or 'medium'}".ljust(12)
    tags_str  = f"  tags={_top_tags(tags_disp)}" if tags_disp else ""
    due_str   = ""
    if row["due_date"]:
        if row["due_date"] < today:
            due_str = " !OVERDUE"
        elif row["due_date"] == today:
            due_str = " !TODAY"

    due_colored = col(due_str, RED if "!OVERDUE" in due_str else (ORANGE if "!TODAY" in due_str else ""))
    pri_colored = col(pri_col, _pri_code(row["priority"]))
    if show_state:
        state_plain = f"[{state}]".ljust(14)
        state_col   = col(state_plain, _state_code(state))
        print(f"{state_col}  {pin_mark}{dlg_mark}  {id_col}  {title_col}  {area_col}  {pri_colored}{tags_str}{due_colored}".rstrip())
    else:
        print(f"  {pin_mark}{dlg_mark}  {id_col}  {title_col}  {area_col}  {pri_colored}{tags_str}{due_colored}".rstrip())

    if row["notes"]:
        first = _trunc(row["notes"].splitlines()[0].strip(), 68)
        if first:
            indent = "                 " if show_state else "          "
            print(f"{indent}{first}")


# ── CRUD ─────────────────────────────────────────────────────────────────────

def add_task(conn: sqlite3.Connection) -> None:
    print("=== Add Task ===")
    title     = ask_text("Title", required=True)
    area      = ask_choice("Area", VALID_AREAS, default="ops")
    priority  = ask_choice("Priority", list(VALID_PRIORITIES), default="medium")
    tags      = ask_tags("")
    scheduled = ask_optional_text("Scheduled (YYYY-MM-DD)")
    due_date  = ask_optional_text("Deadline (YYYY-MM-DD)")
    notes     = ask_multiline("Notes")
    pinned    = ask_pinned(False)
    project_id: int | None = None
    p = ask_optional_text("Project ID (blank for none)")
    if p.isdigit():
        project_id = int(p)
    conn.execute(
        """INSERT INTO tasks
           (project_id, title, area, tags, status, priority, pinned, scheduled, due_date, notes)
           VALUES (?, ?, ?, ?, 'open', ?, ?, ?, ?, ?)""",
        (project_id, title, area or None, tags or None,
         priority, 1 if pinned else 0, scheduled or None, due_date or None, notes or None),
    )
    conn.commit()
    print(f"Task added: {title}")


def list_tasks(
    conn: sqlite3.Connection,
    area: str | None = None,
    tag: str | None = None,
    all_tasks: bool = False,
) -> None:
    """Linear task list — stable columns, low noise, quick scanning."""
    today = date.today().strftime("%Y-%m-%d")
    query = """
        SELECT t.id, t.title, t.area, t.tags, t.status, t.priority, t.pinned,
               t.scheduled, t.due_date, t.notes, p.name as project_name
        FROM tasks t LEFT JOIN projects p ON t.project_id = p.id
        WHERE 1=1"""
    params: list = []
    if not all_tasks:
        query += " AND t.status = 'open'"
    if area:
        query += " AND t.area = ?"
        params.append(area)
    if tag:
        query += " AND t.tags LIKE ?"
        params.append(f"%{tag}%")
    query += " AND t.is_deleted = 0"
    rows = conn.execute(query, params).fetchall()
    if not rows:
        print("No tasks found.")
        return
    rows = sorted(rows, key=lambda r: (
        0 if r["pinned"] else 1,
        PRIORITY_ORDER.get(r["priority"] or "medium", 2),
        r["due_date"] or "9999",
    ))
    print(col("=== Tasks ===" if all_tasks else "=== Open Tasks ===", YELLOW))
    for row in rows:
        _render_row(row, today, show_state=True)


def board_tasks(
    conn: sqlite3.Connection,
    area: str | None = None,
    tag: str | None = None,
) -> None:
    """Grouped active-task board. Buckets: OPEN / IN PROGRESS / WAITING / BLOCKED."""
    today = date.today().strftime("%Y-%m-%d")
    query = """
        SELECT t.id, t.title, t.area, t.tags, t.status, t.priority, t.pinned,
               t.scheduled, t.due_date, t.notes, p.name as project_name
        FROM tasks t LEFT JOIN projects p ON t.project_id = p.id
        WHERE t.status = 'open' AND t.is_deleted = 0"""
    params: list = []
    if area:
        query += " AND t.area = ?"
        params.append(area)
    if tag:
        query += " AND t.tags LIKE ?"
        params.append(f"%{tag}%")
    rows = conn.execute(query, params).fetchall()
    if not rows:
        print("No open tasks.")
        return

    groups: dict[str, list] = {g: [] for g in _BOARD_GROUPS}
    for row in rows:
        state  = _display_state(row["tags"], row["status"])
        bucket = state if state in groups else "OPEN"
        if bucket == "DELEGATED":
            bucket = "WAITING"
        groups[bucket].append(row)

    sort_key = lambda r: (
        0 if r["pinned"] else 1,
        PRIORITY_ORDER.get(r["priority"] or "medium", 2),
        r["due_date"] or "9999",
    )
    for bucket in _BOARD_GROUPS:
        groups[bucket].sort(key=sort_key)

    print(col("=== Task Board ===", YELLOW))
    for bucket in _BOARD_GROUPS:
        group = groups[bucket]
        if not group:
            continue
        print(f"\n{col(bucket, _state_code(bucket) or DIM)} ({len(group)})")
        for row in group:
            _render_row(row, today, show_state=False)


def show_task(conn: sqlite3.Connection, task_id: int) -> None:
    row = conn.execute(
        """SELECT t.id, t.title, t.area, t.tags, t.status, t.priority, t.pinned,
                  t.scheduled, t.due_date, t.done_at, t.notes, t.created_at, p.name as project_name
           FROM tasks t LEFT JOIN projects p ON t.project_id = p.id
           WHERE t.id=? AND t.is_deleted=0""",
        (task_id,),
    ).fetchone()
    if not row:
        print(f"Task {task_id} not found.")
        return
    print(col(f"=== Task [{row['id']}] ===", YELLOW))
    if row["pinned"]:
        print("  📌 PINNED")
    print(f"  {col('Task     :', DIM)} {row['title']}")
    print(f"  {col('Status   :', DIM)} {status_color(row['status'])}")
    if row["scheduled"]:
        print(f"  {col('Scheduled:', DIM)} {row['scheduled']}")
    if row["due_date"]:
        print(f"  {col('Deadline :', DIM)} {row['due_date']}")
    print(f"  {col('Priority :', DIM)} {priority_color(row['priority'] or 'medium')}")
    print(f"  {col('Area     :', DIM)} {row['area'] or '—'}")
    if format_tags(row["tags"]):
        print(f"  {col('Tags     :', DIM)} {format_tags(row['tags'])}")
    if row["project_name"]:
        print(f"  {col('Project  :', DIM)} {row['project_name']}")
    if row["done_at"]:
        print(f"  {col('Done     :', DIM)} {row['done_at']}")
    fp = record_hash({"id": row["id"], "title": row["title"], "status": row["status"], "created_at": row["created_at"], "notes": row["notes"]})
    print(f"\n  {col('Created     :', DIM)} {col(_ts(row['created_at']), DIM)}")
    print(f"  {col('Fingerprint :', DIM)} {col(f'{fp[:24]}…{fp[-8:]}', DIM)}")
    if row["notes"]:
        print(f"\n  {col('Notes:', DIM)}\n{_indent(row['notes'])}")


def update_task(conn: sqlite3.Connection, task_id: int) -> None:
    row = conn.execute(
        """SELECT id, title, area, tags, status, priority, pinned, scheduled, due_date, notes
           FROM tasks WHERE id=? AND is_deleted=0""",
        (task_id,),
    ).fetchone()
    if not row:
        print(f"Task {task_id} not found.")
        return
    print(f"=== Update Task [{row['id']}]: {row['title']} ===")
    print_summary([
        ("Pinned",    "yes" if row["pinned"] else "no"),
        ("Priority",  row["priority"] or "medium"),
        ("Status",    row["status"]),
        ("Scheduled", row["scheduled"] or ""),
        ("Deadline",  row["due_date"] or ""),
        ("Area",      row["area"] or ""),
        ("Tags",      format_tags(row["tags"])),
        ("Title",     row["title"]),
        ("Notes",     row["notes"] or ""),
    ])
    new_pinned   = ask_pinned(bool(row["pinned"]))
    new_priority = ask_choice("Priority", list(VALID_PRIORITIES), default=row["priority"] or "medium")
    new_status   = ask_choice("Status", _VALID_STATUSES, default=row["status"])
    new_sched    = ask_clearable("  Scheduled (YYYY-MM-DD)", row["scheduled"] or "")
    new_due      = ask_clearable("  Deadline (YYYY-MM-DD)", row["due_date"] or "")
    new_area     = ask_choice("Area", VALID_AREAS, default=row["area"] or "ops")
    new_tags     = ask_tags(row["tags"] or "")
    new_title    = ask("  Title", row["title"])
    new_notes = (
        ask_multiline("Notes")
        if ask("  Edit notes? (y/n)", "n").lower() == "y"
        else (row["notes"] or "")
    )
    if not new_title:
        print("  Title cannot be blank. Update cancelled.")
        return
    done_at = None
    if new_status == "done" and row["status"] != "done":
        done_at = date.today().strftime("%Y-%m-%d")
    conn.execute(
        """UPDATE tasks
           SET title=?, area=?, tags=?, status=?, priority=?, pinned=?,
               scheduled=?, due_date=?, notes=?, done_at=COALESCE(done_at, ?)
           WHERE id=?""",
        (new_title, new_area or None, new_tags or None, new_status,
         new_priority, 1 if new_pinned else 0,
         new_sched or None, new_due or None, new_notes or None, done_at, task_id),
    )
    conn.commit()
    print("Task updated.")


def done_task(conn: sqlite3.Connection, task_id: int) -> None:
    row = conn.execute(
        "SELECT title FROM tasks WHERE id=? AND is_deleted=0", (task_id,)
    ).fetchone()
    if not row:
        print(f"Task {task_id} not found.")
        return
    conn.execute(
        "UPDATE tasks SET status='done', done_at=? WHERE id=?",
        (date.today().strftime("%Y-%m-%d"), task_id),
    )
    conn.commit()
    print(f"Done: {row['title']}")


def delete_task(conn: sqlite3.Connection, task_id: int) -> None:
    row = conn.execute(
        "SELECT id, title, area, status FROM tasks WHERE id=? AND is_deleted=0",
        (task_id,),
    ).fetchone()
    if not row:
        print(f"Task {task_id} not found.")
        return
    print("=== Delete Task ===")
    area_tag = f" [{row['area']}]" if row["area"] else ""
    if not confirm_delete(f"[{row['id']}] {row['title']}{area_tag} — {row['status']}"):
        print("Cancelled.")
        return
    conn.execute("UPDATE tasks SET is_deleted=1 WHERE id=?", (task_id,))
    conn.commit()
    print(f"Task '{row['title']}' deleted.")


def _indent(text: str, prefix: str = "    ") -> str:
    return "\n".join(prefix + line for line in text.splitlines())

def _ts(v: str | None) -> str:
    return v[:19] if v else "—"
