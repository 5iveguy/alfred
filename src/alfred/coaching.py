"""
coaching.py — Alfred v1 coaching session tracking.

Multi-domain evaluation engine (cyber, marketing, paid-ads, sales, business).
Sessions are operator-invoked (no background capture) and link to a
prompt_runs row that holds the raw captured context. Hermes scoring
(score_overall, severity, findings, weakness_themes, etc.) is not
implemented yet — those fields stay empty until a later phase, so
coaching-taskify has nothing to act on until weakness_themes is populated.

coaching-taskify --apply creates normal Alfred tasks from a session's
weakness_themes (area is domain-dependent, see DOMAIN_DEFAULT_AREA) and is
idempotent: once applied, re-running --apply reports the previously
created task ids instead of writing again.

Commands: coaching-run, coaching-list, coaching-show, coaching-taskify
"""

import sqlite3
import sys
from datetime import date
from pathlib import Path

from .helpers import (
    format_tags, format_tags_display, record_hash,
    ask_choice, ask_text, ask_optional_text,
)
from .theme import YELLOW, DIM, col, severity_color

DOMAIN_DEFAULT_AREA = {
    "cyber": "ronin",
    "marketing": "ops",
    "paid-ads": "ops",
    "sales": "ops",
    "business": "ops",
}

DOMAIN_BASE_TAG = {
    "cyber": "cyber-coaching",
    "marketing": "marketing-coaching",
    "paid-ads": "paid-ads-coaching",
    "sales": "sales-coaching",
    "business": "business-coaching",
}

DOMAIN_CHOICES = list(DOMAIN_DEFAULT_AREA.keys())

# domain -> weakness theme slug -> taskify task prefix + extra tags
DOMAIN_THEME_MAPS = {
    "cyber": {
        "playbook-gap":      {"prefix": "Review",     "tags": ["process-fix", "playbook-gap"]},
        "visibility-gap":    {"prefix": "Harden",      "tags": ["hardening", "visibility-gap"]},
        "triage-gap":        {"prefix": "Improve",     "tags": ["triage", "triage-gap"]},
        "containment-gap":   {"prefix": "Strengthen",  "tags": ["containment", "containment-gap"]},
        "documentation-gap": {"prefix": "Document",    "tags": ["documentation", "documentation-gap"]},
    },
    "marketing": {
        "positioning-gap":   {"prefix": "Clarify",     "tags": ["positioning", "positioning-gap"]},
        "content-gap":       {"prefix": "Build",       "tags": ["content", "content-gap"]},
        "nurture-gap":       {"prefix": "Improve",     "tags": ["nurture", "nurture-gap"]},
        "reviews-gap":       {"prefix": "Improve",     "tags": ["reviews", "reviews-gap"]},
        "conversion-gap":    {"prefix": "Improve",     "tags": ["conversion", "conversion-gap"]},
    },
    "paid-ads": {
        "tracking-gap":      {"prefix": "Fix",         "tags": ["tracking", "tracking-gap"]},
        "creative-gap":      {"prefix": "Refresh",     "tags": ["creative", "creative-gap"]},
        "offer-gap":         {"prefix": "Improve",     "tags": ["offer", "offer-gap"]},
        "landing-page-gap":  {"prefix": "Improve",     "tags": ["landing-page", "landing-page-gap"]},
        "follow-up-gap":     {"prefix": "Fix",         "tags": ["follow-up", "follow-up-gap"]},
    },
    "sales": {
        "response-gap":      {"prefix": "Improve",     "tags": ["response", "response-gap"]},
        "qualification-gap": {"prefix": "Tighten",     "tags": ["qualification", "qualification-gap"]},
        "follow-up-gap":     {"prefix": "Fix",         "tags": ["follow-up", "follow-up-gap"]},
        "closing-gap":       {"prefix": "Strengthen",  "tags": ["closing", "closing-gap"]},
        "pipeline-gap":      {"prefix": "Review",      "tags": ["pipeline", "pipeline-gap"]},
    },
    "business": {
        "handoff-gap":       {"prefix": "Fix",         "tags": ["handoff", "handoff-gap"]},
        "pricing-gap":       {"prefix": "Review",      "tags": ["pricing", "pricing-gap"]},
        "process-gap":       {"prefix": "Improve",     "tags": ["process", "process-gap"]},
        "reviews-gap":       {"prefix": "Improve",     "tags": ["reviews", "reviews-gap"]},
        "retention-gap":     {"prefix": "Strengthen",  "tags": ["retention", "retention-gap"]},
    },
}
_TASKIFY_FALLBACK = {"prefix": "Review", "tags": []}


def _humanize_theme(theme: str) -> str:
    """e.g. 'playbook-gap' -> 'playbook gaps', 'unknown-theme' -> 'unknown themes'."""
    phrase = theme.replace("-", " ")
    if phrase.endswith("gap"):
        return phrase[:-3] + "gaps"
    if phrase.endswith("s"):
        return phrase
    return phrase + "s"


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

    domain = args.domain or ask_choice("Domain", DOMAIN_CHOICES)
    source_kind, source_ref = _resolve_source(args)

    activity = None
    if args.activity_file or args.stdin:
        activity = _read_activity(args)
        if activity is None and args.activity_file:
            return  # missing activity file already reported

    subject      = args.incident or args.scan_target or ask_text("Subject", required=True)
    notes        = args.notes if args.notes is not None else ask_optional_text("Notes")
    session_date = date.today().isoformat()

    area     = DOMAIN_DEFAULT_AREA[domain]
    base_tag = DOMAIN_BASE_TAG[domain]

    if domain == "cyber":
        label = f"cyber-coaching-{session_date}-{subject}"
        tags  = "coaching,cyber-coaching"
    else:
        label = f"{base_tag}-{session_date}-{subject}"
        tags  = f"coaching,{base_tag}"

    prompt_text_parts = [f"domain={domain}", f"source={source_kind}:{source_ref or '—'}"]
    if args.files:
        prompt_text_parts.append(f"files={args.files}")
    if notes:
        prompt_text_parts.append(f"notes={notes}")
    if activity:
        prompt_text_parts.append(f"--- activity ---\n{activity}")
    prompt_text = "\n".join(prompt_text_parts)

    cursor = conn.cursor()
    cursor.execute(
        """INSERT INTO prompt_runs
           (label, area, tags, prompt_text, tool, priority, pinned)
           VALUES (?, ?, ?, ?, 'claude', 'medium', 0)""",
        (label, area, tags, prompt_text),
    )
    prompt_run_id = cursor.lastrowid

    cursor.execute(
        """INSERT INTO coaching_sessions
           (label, domain, area, tags, source_kind, source_ref, subject,
            taskification_status, prompt_run_id, session_date, notes,
            priority, pinned)
           VALUES (?, ?, ?, ?, ?, ?, ?,
                   'not-taskified', ?, ?, ?,
                   'medium', 0)""",
        (label, domain, area, tags, source_kind, source_ref, subject,
         prompt_run_id, session_date, notes),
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


def _task_specs_for_session(row) -> list[dict]:
    """Map weakness_themes -> task specs. Pure function, no I/O.

    Used by both --preview and --apply so preview shows exactly what
    apply would create.
    """
    domain = row["domain"]
    area = DOMAIN_DEFAULT_AREA.get(domain, "ops")
    base_tag = DOMAIN_BASE_TAG.get(domain, domain)
    theme_map = DOMAIN_THEME_MAPS.get(domain, {})

    themes = [t.strip() for t in (row["weakness_themes"] or "").split(",") if t.strip()]
    subject_or_label = row["subject"] or row["label"] or f"coaching-session-{row['id']}"
    priority = row["priority"] or "medium"
    prompt_run_id = row["prompt_run_id"] if row["prompt_run_id"] is not None else "—"

    specs = []
    for theme in themes:
        mapping = theme_map.get(theme, _TASKIFY_FALLBACK)
        title = f"{mapping['prefix']} {subject_or_label} {_humanize_theme(theme)}"
        tags = ",".join([base_tag, *mapping["tags"], domain])
        notes = (f"Coaching session #{row['id']} — domain: {domain} — "
                 f"theme: {theme} — prompt_run_id: {prompt_run_id}")
        specs.append({
            "theme":    theme,
            "title":    title,
            "area":     area,
            "tags":     tags,
            "priority": priority,
            "notes":    notes,
        })
    return specs


def cmd_coaching_taskify(conn: sqlite3.Connection, args) -> None:
    row = conn.execute(
        "SELECT * FROM coaching_sessions WHERE id=? AND is_deleted=0",
        (args.coaching_id,),
    ).fetchone()
    if not row:
        print("Coaching session not found.")
        return

    has_themes = bool([t.strip() for t in (row["weakness_themes"] or "").split(",") if t.strip()])

    if args.preview:
        if not has_themes:
            print("No weakness themes recorded for this session — nothing to preview.")
            return
        specs = _task_specs_for_session(row)
        print(col("PREVIEW — no task created", YELLOW))
        for i, spec in enumerate(specs, start=1):
            print(f"  {i}. {col('Title :', DIM)} {spec['title']}")
            print(f"     {col('Area  :', DIM)} {spec['area']}")
            print(f"     {col('Tags  :', DIM)} {spec['tags']}")
        return

    # args.apply
    if not has_themes:
        print("No weakness themes recorded for this session — nothing to apply.")
        return

    if row["taskification_status"] == "applied" and row["created_task_ids"]:
        print(f"Already applied. Tasks: {row['created_task_ids']}")
        return

    specs = _task_specs_for_session(row)
    cursor = conn.cursor()
    new_ids = []
    for spec in specs:
        cursor.execute(
            """INSERT INTO tasks
               (title, area, tags, status, priority, pinned, notes)
               VALUES (?, ?, ?, 'open', ?, 0, ?)""",
            (spec["title"], spec["area"], spec["tags"], spec["priority"], spec["notes"]),
        )
        new_ids.append(cursor.lastrowid)

    created_ids_str = ",".join(str(i) for i in new_ids)
    cursor.execute(
        """UPDATE coaching_sessions
           SET created_task_ids=?, taskification_status='applied', updated_at=CURRENT_TIMESTAMP
           WHERE id=?""",
        (created_ids_str, row["id"]),
    )
    conn.commit()
    print(f"Applied. Created tasks: {created_ids_str}")
