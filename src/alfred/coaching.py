"""
coaching.py — Alfred v1 coaching session tracking.

Phase 1A: cyber domain only. Sessions are operator-invoked (no background
capture) and link to a prompt_runs row that holds the raw captured context.
Hermes scoring (score_overall, severity, findings, weakness_themes, etc.)
is not implemented yet — those fields stay empty until a later phase, so
coaching-taskify has nothing to act on until weakness_themes is populated.
coaching-taskify --apply is a safe placeholder in this phase; it does not
create tasks yet.

Commands: coaching-run, coaching-list, coaching-show, coaching-taskify
"""

import sqlite3
import sys
from datetime import date
from pathlib import Path

from .helpers import format_tags, format_tags_display, record_hash
from .theme import YELLOW, DIM, col, severity_color

_DEFAULT_TAGS = "coaching,cyber-coaching"

# weakness theme slug -> proposed task title prefix
_TASKIFY_PREFIXES = {
    "playbook-gap":           "Document",
    "visibility-gap":         "Harden",
    "containment-gap":        "Fix",
    "drill-required":         "Drill",
    "false-positive-review":  "Review",
}


def _resolve_source(args) -> tuple[str, str | None]:
    """Pick the first provided source flag. Returns (source_kind, source_ref)."""
    if args.incident:
        return "incident", args.incident
    if args.scan_target:
        return "scan", args.scan_target
    if args.files:
        return "files", args.files
    if args.activity_file:
        return "activity-file", args.activity_file
    if args.stdin:
        return "stdin", None
    return "manual", None


def _read_activity(args) -> str | None:
    """Read raw activity content from --activity-file or --stdin, if given."""
    if args.activity_file:
        path = Path(args.activity_file)
        if not path.exists():
            print(f"Error: activity file not found: {args.activity_file}", file=sys.stderr)
            return None
        return path.read_text()
    if args.stdin:
        return sys.stdin.read()
    return None


def cmd_coaching_run(conn: sqlite3.Connection, args) -> None:
    print("=== Log Coaching Session ===")
    source_kind, source_ref = _resolve_source(args)

    activity = None
    if args.activity_file or args.stdin:
        activity = _read_activity(args)
        if activity is None and args.activity_file:
            return  # missing activity file already reported

    subject      = args.incident or args.scan_target or "general"
    session_date = date.today().isoformat()
    label        = f"cyber-coaching-{session_date}-{subject}"

    prompt_text_parts = ["domain=cyber", f"source={source_kind}:{source_ref or '—'}"]
    if args.files:
        prompt_text_parts.append(f"files={args.files}")
    if args.notes:
        prompt_text_parts.append(f"notes={args.notes}")
    if activity:
        prompt_text_parts.append(f"--- activity ---\n{activity}")
    prompt_text = "\n".join(prompt_text_parts)

    cursor = conn.cursor()
    cursor.execute(
        """INSERT INTO prompt_runs
           (label, area, tags, prompt_text, tool, priority, pinned)
           VALUES (?, 'ronin', ?, ?, 'claude', 'medium', 0)""",
        (label, _DEFAULT_TAGS, prompt_text),
    )
    prompt_run_id = cursor.lastrowid

    cursor.execute(
        """INSERT INTO coaching_sessions
           (label, domain, area, tags, source_kind, source_ref, subject,
            taskification_status, prompt_run_id, session_date, notes,
            priority, pinned)
           VALUES (?, 'cyber', 'ronin', ?, ?, ?, ?,
                   'not-taskified', ?, ?, ?,
                   'medium', 0)""",
        (label, _DEFAULT_TAGS, source_kind, source_ref, subject,
         prompt_run_id, session_date, args.notes),
    )
    coaching_id = cursor.lastrowid
    conn.commit()
    print(f"Coaching session logged: [{coaching_id}] {label}  (prompt_run [{prompt_run_id}])")


def cmd_coaching_list(conn: sqlite3.Connection, args) -> None:
    """Compact list: id, date, domain, severity, score, subject."""
    query = """SELECT id, label, domain, severity, score_overall, subject,
                      session_date, tags, pinned
               FROM coaching_sessions WHERE is_deleted=0"""
    params: list = []
    if getattr(args, "domain", None):
        query += " AND domain=?"
        params.append(args.domain)
    if getattr(args, "tag", None):
        query += " AND tags LIKE ?"
        params.append(f"%{args.tag}%")
    query += " ORDER BY created_at DESC"
    rows = conn.execute(query, params).fetchall()
    if not rows:
        print("No coaching sessions logged yet.")
        return
    rows = sorted(rows, key=lambda r: (0 if r["pinned"] else 1,))[: args.limit]
    print(col("=== Coaching Sessions ===", YELLOW))
    for row in rows:
        delegated, _ = format_tags_display(row["tags"])
        pin_mark = "📌" if row["pinned"] else "  "
        dlg_mark = "⚙" if delegated else " "
        date_tag = row["session_date"] or "—"
        sev      = severity_color(row["severity"]) if row["severity"] else "—"
        score    = f"{row['score_overall']:.0f}" if row["score_overall"] is not None else "—"
        subject  = row["subject"] or "—"
        print(f"  {pin_mark}{dlg_mark}  [{row['id']}]  {date_tag}  "
              f"domain={row['domain']}  severity={sev}  score={score}  subject={subject}")


def cmd_coaching_show(conn: sqlite3.Connection, args) -> None:
    row = conn.execute(
        "SELECT * FROM coaching_sessions WHERE id=? AND is_deleted=0",
        (args.coaching_id,),
    ).fetchone()
    if not row:
        print(f"Coaching session {args.coaching_id} not found.")
        return
    print(col(f"=== Coaching Session [{row['id']}]: {row['label']} ===", YELLOW))
    if row["pinned"]:
        print("  📌 PINNED")
    print(f"  {col('Domain   :', DIM)} {row['domain']}")
    print(f"  {col('Area     :', DIM)} {row['area'] or '—'}")
    if format_tags(row["tags"]):
        print(f"  {col('Tags     :', DIM)} {format_tags(row['tags'])}")
    print(f"  {col('Subject  :', DIM)} {row['subject'] or '—'}")
    print(f"  {col('Source   :', DIM)} {row['source_kind']}: {row['source_ref'] or '—'}")
    print(f"  {col('Session  :', DIM)} {row['session_date'] or '—'}")
    print(f"  {col('Severity :', DIM)} {severity_color(row['severity']) if row['severity'] else '—'}")
    print(f"  {col('Score    :', DIM)} {row['score_overall'] if row['score_overall'] is not None else '—'}")
    print(f"  {col('Priority :', DIM)} {row['priority'] or 'medium'}")
    print(f"  {col('Status   :', DIM)} {row['taskification_status']}")
    print(f"  {col('PromptRun:', DIM)} {row['prompt_run_id'] or '—'}")
    if row["created_task_ids"]:
        print(f"  {col('Tasks    :', DIM)} {row['created_task_ids']}")
    for field, heading in (
        ("strengths", "Strengths"), ("weakness_themes", "Weakness themes"),
        ("findings", "Findings"), ("recommended_actions", "Recommended actions"),
        ("drills", "Drills"), ("notes", "Notes"),
    ):
        if row[field]:
            print(f"\n  --- {heading} ---")
            for line in str(row[field]).splitlines():
                print(f"  {line}")
    fp = record_hash({"id": row["id"], "label": row["label"], "created_at": row["created_at"]})
    print(f"\n  {col('Fingerprint :', DIM)} {fp[:24]}…{fp[-8:]}")


def _proposed_tasks_for_themes(row) -> list[dict]:
    """Map weakness_themes -> proposed task dicts. Pure function, no I/O."""
    themes = [t.strip() for t in (row["weakness_themes"] or "").split(",") if t.strip()]
    proposed = []
    for theme in themes:
        prefix = _TASKIFY_PREFIXES.get(theme, "Review")
        title  = f"{prefix} {theme.replace('-', ' ')} — {row['subject'] or row['label']}"
        proposed.append({
            "title": title,
            "area":  "ronin",
            "tags":  f"{_DEFAULT_TAGS},{theme}",
        })
    return proposed


def cmd_coaching_taskify(conn: sqlite3.Connection, args) -> None:
    row = conn.execute(
        "SELECT * FROM coaching_sessions WHERE id=? AND is_deleted=0",
        (args.coaching_id,),
    ).fetchone()
    if not row:
        print(f"Coaching session {args.coaching_id} not found.")
        return

    if args.apply:
        print("coaching-taskify --apply: not yet implemented")
        return

    proposed = _proposed_tasks_for_themes(row)
    print(col("=== Taskify Preview (no task created) ===", YELLOW))
    if not proposed:
        print("  No weakness themes recorded for this session — nothing to preview.")
        return
    for i, task in enumerate(proposed, start=1):
        print(f"  {i}. {col('Title :', DIM)} {task['title']}")
        print(f"     {col('Area  :', DIM)} {task['area']}")
        print(f"     {col('Tags  :', DIM)} {task['tags']}")
