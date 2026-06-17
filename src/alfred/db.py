"""
db.py — Alfred v1 database connection and schema.

All tables are defined here. All other modules use get_connection().
Never open a raw sqlite3.connect() outside this file.

Area model (v1.1):
  area  TEXT  — primary area: the single main bucket for navigation and filtering.
                One slug only (e.g. "ops", "basketball"). Used in list displays.
  tags  TEXT  — secondary areas / findability labels, stored comma-separated
                (e.g. "content,marketing"). Used for search and show commands.
                Not shown in list output by default.

Soft delete: every table has is_deleted INTEGER DEFAULT 0.
Records are never physically removed. List commands filter is_deleted = 0.
"""

import hashlib
import sqlite3
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[2]
DATA_DIR     = PROJECT_ROOT / "data"
DB_PATH      = DATA_DIR / "alfred.db"

# Tables that carry soft-delete and the new tags column.
_SOFT_DELETE_TABLES = [
    "projects",
    "content_projects",
    "content_tasks",
    "tasks",
    "prompt_runs",
    "coaching_sessions",
    "learning_paths",
    "learning_items",
    "ronin_upgrades",
    "memory_links",
]

# Tables that have the area column and therefore need the tags column too.
_AREA_TABLES = [
    "projects",
    "content_projects",
    "tasks",
    "prompt_runs",
    "coaching_sessions",
    "ronin_upgrades",
    "memory_links",
]

# pinned: INTEGER DEFAULT 0 (boolean — floats to top of list views)
# priority: TEXT DEFAULT 'medium' (critical/high/medium/low)
_PINNED_TABLES = [
    "projects",
    "content_projects",
    "tasks",
    "learning_paths",
    "memory_links",
    "prompt_runs",
    "coaching_sessions",
    "ronin_upgrades",
]
_PRIORITY_TABLES = [
    "projects",
    "content_projects",
    "content_tasks",
    "tasks",
    "learning_paths",
    "learning_items",
    "memory_links",
    "prompt_runs",
    "coaching_sessions",
    "ronin_upgrades",   # already has priority column — migrate_db skips safely
]

# scheduled: TEXT (YYYY-MM-DD) — planned execution window; distinct from due_date (deadline)
_SCHEDULED_TABLES = [
    "projects",
    "tasks",
    "content_tasks",
]


def db_hash() -> str:
    """Return SHA256 hex digest of the current database file, or empty string if not found."""
    if not DB_PATH.exists():
        return ""
    h = hashlib.sha256()
    with open(DB_PATH, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def get_connection() -> sqlite3.Connection:
    """Return an open connection to the Alfred database."""
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def migrate_db() -> None:
    """
    Idempotent migration: add missing columns to existing databases.
    Safe to run on a fresh or existing alfred.db.

    Adds:
      - is_deleted INTEGER DEFAULT 0  (to all tables)
      - tags       TEXT               (to tables with an area column)
    """
    with get_connection() as conn:
        for table in _SOFT_DELETE_TABLES:
            cols = {
                row[1]
                for row in conn.execute(f"PRAGMA table_info({table})").fetchall()
            }
            if "is_deleted" not in cols:
                conn.execute(
                    f"ALTER TABLE {table} ADD COLUMN is_deleted INTEGER DEFAULT 0"
                )

        for table in _AREA_TABLES:
            cols = {
                row[1]
                for row in conn.execute(f"PRAGMA table_info({table})").fetchall()
            }
            if "tags" not in cols:
                conn.execute(f"ALTER TABLE {table} ADD COLUMN tags TEXT")

        for table in _PINNED_TABLES:
            cols = {
                row[1]
                for row in conn.execute(f"PRAGMA table_info({table})").fetchall()
            }
            if "pinned" not in cols:
                conn.execute(f"ALTER TABLE {table} ADD COLUMN pinned INTEGER DEFAULT 0")

        for table in _PRIORITY_TABLES:
            cols = {
                row[1]
                for row in conn.execute(f"PRAGMA table_info({table})").fetchall()
            }
            if "priority" not in cols:
                conn.execute(f"ALTER TABLE {table} ADD COLUMN priority TEXT DEFAULT 'medium'")

        for table in _SCHEDULED_TABLES:
            cols = {
                row[1]
                for row in conn.execute(f"PRAGMA table_info({table})").fetchall()
            }
            if "scheduled" not in cols:
                conn.execute(f"ALTER TABLE {table} ADD COLUMN scheduled TEXT")

        conn.commit()


def repair_bad_area_values() -> int:
    """
    One-time repair for records where area accidentally contains multiple
    space-separated slugs (e.g. "alfred ops ronin noah-knight basketball").

    Strategy:
      - First token  → kept as area (primary area)
      - Remaining tokens → moved to tags (comma-separated)
      - Existing tags are preserved; new tokens are appended if not already present

    Returns the number of rows fixed.
    """
    fixed = 0
    with get_connection() as conn:
        for table in _AREA_TABLES:
            # Check the table actually has a tags column before touching it
            cols = {
                row[1]
                for row in conn.execute(f"PRAGMA table_info({table})").fetchall()
            }
            if "tags" not in cols:
                continue

            rows = conn.execute(
                f"SELECT id, area, tags FROM {table} WHERE area LIKE '% %' AND is_deleted = 0"
            ).fetchall()

            for row in rows:
                raw_area   = (row["area"] or "").strip()
                tokens     = raw_area.split()
                if len(tokens) < 2:
                    continue

                primary   = tokens[0]
                secondary = tokens[1:]

                # Merge with existing tags without duplicating
                existing_tags = [
                    t.strip()
                    for t in (row["tags"] or "").split(",")
                    if t.strip()
                ]
                for s in secondary:
                    if s and s not in existing_tags:
                        existing_tags.append(s)

                new_tags = ",".join(existing_tags) if existing_tags else None

                conn.execute(
                    f"UPDATE {table} SET area = ?, tags = ? WHERE id = ?",
                    (primary, new_tags, row["id"]),
                )
                fixed += 1

        conn.commit()
    return fixed


def init_db() -> None:
    """
    Create all Alfred v1 tables if they don't exist, then run migrate_db().
    Safe to run more than once.
    """
    DATA_DIR.mkdir(parents=True, exist_ok=True)

    with get_connection() as conn:
        cursor = conn.cursor()

        # area  = primary area (single slug, shown in list output)
        # tags  = secondary areas / extra labels (comma-separated, shown in show output)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS projects (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                name        TEXT NOT NULL,
                area        TEXT,
                tags        TEXT,
                status      TEXT DEFAULT 'active',
                priority    TEXT DEFAULT 'medium',
                pinned      INTEGER DEFAULT 0,
                scheduled   TEXT,
                description TEXT,
                notes       TEXT,
                is_deleted  INTEGER DEFAULT 0,
                created_at  TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at  TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS content_projects (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                title       TEXT NOT NULL,
                area        TEXT,
                tags        TEXT,
                platform    TEXT,
                status      TEXT DEFAULT 'active',
                priority    TEXT DEFAULT 'medium',
                pinned      INTEGER DEFAULT 0,
                description TEXT,
                notes       TEXT,
                is_deleted  INTEGER DEFAULT 0,
                created_at  TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at  TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS content_tasks (
                id                  INTEGER PRIMARY KEY AUTOINCREMENT,
                content_project_id  INTEGER,
                title               TEXT NOT NULL,
                type                TEXT,
                status              TEXT DEFAULT 'idea',
                priority            TEXT DEFAULT 'medium',
                scheduled           TEXT,
                due_date            TEXT,
                published_date      TEXT,
                notes               TEXT,
                is_deleted          INTEGER DEFAULT 0,
                created_at          TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at          TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (content_project_id) REFERENCES content_projects(id)
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS tasks (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                project_id  INTEGER,
                title       TEXT NOT NULL,
                area        TEXT,
                tags        TEXT,
                status      TEXT DEFAULT 'open',
                priority    TEXT DEFAULT 'medium',
                pinned      INTEGER DEFAULT 0,
                scheduled   TEXT,
                due_date    TEXT,
                done_at     TEXT,
                notes       TEXT,
                is_deleted  INTEGER DEFAULT 0,
                created_at  TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (project_id) REFERENCES projects(id)
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS prompt_runs (
                id           INTEGER PRIMARY KEY AUTOINCREMENT,
                label        TEXT,
                area         TEXT,
                tags         TEXT,
                prompt_text  TEXT,
                output_notes TEXT,
                tool         TEXT DEFAULT 'claude',
                priority     TEXT DEFAULT 'medium',
                pinned       INTEGER DEFAULT 0,
                is_deleted   INTEGER DEFAULT 0,
                created_at   TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS coaching_sessions (
                id                   INTEGER PRIMARY KEY AUTOINCREMENT,
                label                TEXT,
                domain               TEXT DEFAULT 'cyber',
                area                 TEXT DEFAULT 'ronin',
                tags                 TEXT,
                source_kind          TEXT,
                source_ref           TEXT,
                subject              TEXT,
                score_overall        REAL,
                severity             TEXT,
                strengths            TEXT,
                weakness_themes      TEXT,
                findings             TEXT,
                recommended_actions  TEXT,
                drills               TEXT,
                taskification_status TEXT DEFAULT 'not-taskified',
                prompt_run_id        INTEGER,
                created_task_ids     TEXT,
                session_date         TEXT,
                notes                TEXT,
                priority             TEXT DEFAULT 'medium',
                pinned               INTEGER DEFAULT 0,
                is_deleted           INTEGER DEFAULT 0,
                created_at           TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at           TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (prompt_run_id) REFERENCES prompt_runs(id)
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS learning_paths (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                name        TEXT NOT NULL,
                description TEXT,
                status      TEXT DEFAULT 'active',
                priority    TEXT DEFAULT 'medium',
                pinned      INTEGER DEFAULT 0,
                is_deleted  INTEGER DEFAULT 0,
                created_at  TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS learning_items (
                id           INTEGER PRIMARY KEY AUTOINCREMENT,
                path_id      INTEGER,
                topic        TEXT NOT NULL,
                resource_url TEXT,
                status       TEXT DEFAULT 'todo',
                priority     TEXT DEFAULT 'medium',
                notes        TEXT,
                is_deleted   INTEGER DEFAULT 0,
                created_at   TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                completed_at TEXT,
                FOREIGN KEY (path_id) REFERENCES learning_paths(id)
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS ronin_upgrades (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                area        TEXT,
                tags        TEXT,
                title       TEXT NOT NULL,
                priority    TEXT DEFAULT 'medium',
                pinned      INTEGER DEFAULT 0,
                status      TEXT DEFAULT 'idea',
                next_action TEXT,
                notes       TEXT,
                is_deleted  INTEGER DEFAULT 0,
                created_at  TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at  TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS memory_links (
                id           INTEGER PRIMARY KEY AUTOINCREMENT,
                label        TEXT NOT NULL,
                url_or_path  TEXT NOT NULL,
                source       TEXT DEFAULT 'other',
                area         TEXT,
                tags         TEXT,
                priority     TEXT DEFAULT 'medium',
                pinned       INTEGER DEFAULT 0,
                notes        TEXT,
                is_deleted   INTEGER DEFAULT 0,
                created_at   TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS operator_actions (
                id              INTEGER PRIMARY KEY AUTOINCREMENT,
                action          TEXT NOT NULL,
                target          TEXT NOT NULL,
                target_type     TEXT DEFAULT 'path',
                file_hash       TEXT,
                trust_level     TEXT,
                incident_id     TEXT,
                reason          TEXT,
                baseline_synced INTEGER DEFAULT 0,
                created_at      TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        conn.commit()

    migrate_db()
    digest = db_hash()
    if digest:
        print(f"  db  {digest[:16]}…{digest[-8:]}  {DB_PATH}")
