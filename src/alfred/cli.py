"""
cli.py — Alfred v1 command-line interface.

All commands are registered here. Logic lives in each module.

To add a new command:
  1. Add the argparse subparser in build_parser()
  2. Add the dispatch case in main()
  3. Add any new tables to db.py init_db()
  4. Update docs/schema.md and docs/workflows.md
"""

import argparse
import sys

from .db import get_connection, init_db, repair_bad_area_values
from .repair import cmd_repair
from .vault import (
    cmd_vault_export, cmd_vault_config_show, cmd_vault_config_set, cmd_vault_seed,
    cmd_vault_open, cmd_vault_close, cmd_vault_status, cmd_vault_health,
)
from .helpers import did_you_mean, validate_area, VALID_AREAS, AREAS_DISPLAY, format_tags
from .websites.registry import OWNER_TYPES, STATUSES, SITE_KINDS

from .projects import (
    add_project, list_projects, show_project,
    update_project, done_project, delete_project,
)
from .content import (
    add_content_task, list_content_tasks, show_content_task,
    content_today, update_content_task, delete_content_task,
)
from .tasks import (
    add_task, list_tasks, board_tasks, show_task,
    update_task, done_task, delete_task,
)
from .learning import (
    add_learning_path, list_learning_paths,
    show_learning_path, update_learning_path, delete_learning_path,
    add_learning_item, list_learning_items, show_learning_item,
    learning_today, update_learning_item,
    start_learning_item, done_learning_item, delete_learning_item,
)
from .memory import (
    add_memory_link, list_memory_links, show_memory_link,
    update_memory_link, delete_memory_link,
)
from .prompts import (
    log_prompt, list_prompts, show_prompt,
    update_prompt, delete_prompt,
)
from .coaching import (
    cmd_coaching_run, cmd_coaching_list, cmd_coaching_show, cmd_coaching_taskify,
)
from .agents import list_agents, show_agent
from .ronin_runtime import (
    cmd_ronin_status, cmd_ronin_scan,
    cmd_ronin_approve, cmd_ronin_quarantine,
    cmd_ronin_lockdown, cmd_ronin_safe_mode,
    cmd_ronin_resume, cmd_ronin_rebuild_baseline,
    cmd_ronin_timeline, cmd_ronin_incidents, cmd_ronin_incident_show,
    cmd_ronin_logs,
    cmd_ronin_monitor_status, cmd_ronin_monitor_start,
    cmd_ronin_monitor_stop, cmd_ronin_monitor_restart,
    cmd_ronin_monitor_dashboard,
    cmd_ronin_vault_shadow, cmd_ronin_vault_unshadow,
    cmd_ronin_vault_freeze, cmd_ronin_vault_unfreeze,
    cmd_ronin_vault_status,
)
from .maya_ops import (
    cmd_maya_target, cmd_maya_set, cmd_maya_run, cmd_maya_calls,
    cmd_maya_called, cmd_maya_rotate, cmd_maya_db, cmd_maya_clean,
    cmd_maya_reset_day, cmd_maya_analyze,
)
from .elena_ops import cmd_elena_health, cmd_elena_logs
from .elena_client import cmd_elena_connect
from .websites.auth import (
    set_session_pin, set_operator_pin, clear_all_pins,
    enable_training_mode, disable_training_mode, get_auth_status,
)
from .perf import cmd_perf
from .clients import list_clients, show_client
from .telegram_intake import cmd_telegram_intake_run
from .telegram_agents import cmd_telegram_setup, cmd_telegram_check, cmd_telegram_run
from .notion.client_mirror import cmd_notion_client_sync
from .delivery import cmd_task_deliver

# ── YouTube / Websites / Publish (lazy — optional deps) ──────────────────────
try:
    from .youtube.commands import cmd_youtube_upload
    _YOUTUBE_AVAILABLE = True
except ImportError:
    _YOUTUBE_AVAILABLE = False

try:
    from .websites.commands import (
        cmd_website_init, cmd_website_build,
        cmd_website_preview, cmd_website_video_publish,
        cmd_website_list,
    )
    from .publish.commands import cmd_video_publish_all
    _WEBSITES_AVAILABLE = True
except ImportError:
    _WEBSITES_AVAILABLE = False

try:
    from .shopify.commands import (
        cmd_shopify_connect, cmd_shopify_status,
        cmd_shopify_seed_store, cmd_shopify_launch_store,
    )
    _SHOPIFY_AVAILABLE = True
except ImportError:
    _SHOPIFY_AVAILABLE = False


# ── Notion lazy imports ───────────────────────────────────────────────────────
# Exposed as notion-* to avoid colliding with SQLite content-list/content-update.
# Primary interface is the standalone console scripts in entrypoints.py.
try:
    from .notion.commands import (
        cmd_content_create,
        cmd_content_update,
        cmd_content_list,
        cmd_content_publish,
        cmd_content_platform_add,
        cmd_content_doctor,
        cmd_content_create_from_preset,
        cmd_publish_due,
    )
    from .notion.entrypoints import add_common_content_fields
    _NOTION_AVAILABLE = True
except ImportError:
    _NOTION_AVAILABLE = False

# ── Briefings lazy imports ────────────────────────────────────────────────────
try:
    from .briefings.commands import (
        cmd_briefing_fetch,
        cmd_briefing_rank,
        cmd_briefing_render,
        cmd_briefing_send,
        cmd_briefing_run,
        cmd_briefing_config_show,
        cmd_briefing_config_update,
        cmd_briefing_track_show,
        cmd_briefing_track_done,
        cmd_briefing_track_enable,
        cmd_briefing_track_disable,
        cmd_briefing_book_set,
        cmd_briefing_book_show,
    )
    _BRIEFINGS_AVAILABLE = True
except ImportError:
    _BRIEFINGS_AVAILABLE = False


# ── Parser ────────────────────────────────────────────────────────────────────

def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="alfred",
        description="Alfred — personal CLI orchestration system",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    # ── system ────────────────────────────────────────────────────────────────
    sub.add_parser("init-db",      help="Initialize the Alfred database")
    sub.add_parser("area-list",    help="List standard area slugs")
    sub.add_parser("repair-areas", help="Fix corrupted multi-word area values")

    rp = sub.add_parser("repair", help="Verify and repair Alfred-owned local state (DB, config, safety audit)")
    rp.add_argument("--dry-run", dest="dry_run", action="store_true",
                     help="Report only — make no writes")
    rp.add_argument("--scope", choices=["db", "config", "safety", "all"], default="all",
                     help="Limit repair to one area (default: all)")
    rp.add_argument("--strict", action="store_true",
                     help="Exit non-zero if any warnings or blockers remain unresolved")

    sub.add_parser("hq",           help="Command center — morning opener (all agents + GOTHAM STATE)")

    # ── vault export (flat legacy commands) ──────────────────────────────────
    ve = sub.add_parser("vault-export",       help="Create vault folder structure at configured export root")
    ve.add_argument("--dry-run", dest="dry_run", action="store_true", help="Show what would be created without writing")
    sub.add_parser("vault-config-show",       help="Show vault export configuration (root path + folders)")
    vcs = sub.add_parser("vault-config-set",  help="Set vault export root path in data/config/export.yaml")
    vcs.add_argument("path",                  help="Absolute path for vault root (e.g. /mnt/Chromeos/MyFiles/unionsine)")
    vs = sub.add_parser("vault-seed",         help="Copy note templates from data/vault-templates/ into vault export root")
    vs.add_argument("--dry-run", dest="dry_run", action="store_true", help="Show what would be copied without writing")
    vs.add_argument("--config", dest="config_path", default=None, metavar="PATH",
                    help="Alternate export.yaml config path (default: data/config/export.yaml)")

    # ── vault (Batcave surface: open / close / status / health) ──────────────
    vault_p   = sub.add_parser("vault", help="Vault and Batcave surface commands (open/close/status/health)")
    vault_sub = vault_p.add_subparsers(dest="vault_subcommand", metavar="subcommand")
    vault_sub.add_parser("open",   help="Launch Batcave local website surface")
    vault_sub.add_parser("close",  help="Stop managed Batcave local website surface")
    vault_sub.add_parser("status", help="Report vault and Batcave operational state")
    vault_sub.add_parser("health", help="Report vault and Batcave dependency health")

    # ── batcave (terminal auth, PIN, training mode) ───────────────────────────
    bc_p   = sub.add_parser("batcave", help="Batcave workspace config: PIN, training mode, status")
    bc_sub = bc_p.add_subparsers(dest="batcave_subcommand", metavar="subcommand")
    bc_setup = bc_sub.add_parser("setup-pin", help="Set operator fallback PIN (prompts if --pin omitted)")
    bc_setup.add_argument("--pin", help="PIN to set (prompted securely if omitted)")
    bc_sess  = bc_sub.add_parser("set-session-pin", help="Set session-scoped PIN and disable training mode")
    bc_sess.add_argument("--pin", help="PIN to set (prompted securely if omitted)")
    bc_sub.add_parser("clear-pin",      help="Clear all PINs (both session and operator hashes)")
    bc_train = bc_sub.add_parser("training-mode", help="Enable or disable training mode")
    bc_train.add_argument("action", choices=["enable", "disable"], help="enable or disable")
    bc_sub.add_parser("status", help="Print Batcave config summary and auth state")

    # ── projects ──────────────────────────────────────────────────────────────
    sub.add_parser("project-add", help="Add a new project")

    pl = sub.add_parser("project-list", help="List active projects")
    pl.add_argument("--area",   help="Filter by primary area")
    pl.add_argument("--tag",    help="Filter by secondary tag")
    pl.add_argument("--status", help="Filter by status (active/paused/done/archived)")
    pl.add_argument("--ops",     action="store_true", help="Shortcut for --area ops")
    pl.add_argument("--youtube", action="store_true", help="Shortcut for --tag youtube")

    pj = sub.add_parser("project", help="[alias: project-list] List active projects")
    pj.add_argument("--area",   help="Filter by primary area")
    pj.add_argument("--tag",    help="Filter by secondary tag")
    pj.add_argument("--status", help="Filter by status (active/paused/done/archived)")
    pj.add_argument("--ops",     action="store_true", help="Shortcut for --area ops")
    pj.add_argument("--youtube", action="store_true", help="Shortcut for --tag youtube")

    ps = sub.add_parser("project-show",   help="Show full project detail")
    ps.add_argument("project_id", type=int)
    pu = sub.add_parser("project-update", help="Update a project")
    pu.add_argument("project_id", type=int)
    pdn = sub.add_parser("project-done",  help="Mark a project as done")
    pdn.add_argument("project_id", type=int)
    pdel = sub.add_parser("project-delete", help="Delete a project (soft)")
    pdel.add_argument("project_id", type=int)

    # ── content tasks ─────────────────────────────────────────────────────────
    sub.add_parser("content-add",   help="Add a content piece or episode")
    sub.add_parser("content-today", help="[legacy] Show content items due today")

    cl = sub.add_parser("content-list", help="List content tasks")
    cl.add_argument("--area"); cl.add_argument("--tag"); cl.add_argument("--status")
    cl.add_argument("--ops",     action="store_true", help="Shortcut for --area ops")
    cl.add_argument("--youtube", action="store_true", help="Shortcut for --tag youtube")

    ct = sub.add_parser("content", help="[alias: content-list] List content tasks")
    ct.add_argument("--area"); ct.add_argument("--tag"); ct.add_argument("--status")
    ct.add_argument("--ops",     action="store_true", help="Shortcut for --area ops")
    ct.add_argument("--youtube", action="store_true", help="Shortcut for --tag youtube")

    cs = sub.add_parser("content-show",   help="Show full content task detail")
    cs.add_argument("task_id", type=int)
    cu = sub.add_parser("content-update", help="Update a content task")
    cu.add_argument("task_id", type=int)
    cdel = sub.add_parser("content-delete", help="Delete a content task (soft)")
    cdel.add_argument("task_id", type=int)

    # ── tasks ─────────────────────────────────────────────────────────────────
    sub.add_parser("task-add", help="Add a new task")

    tl = sub.add_parser("task-list", help="Linear task list — stable columns, quick scanning")
    tl.add_argument("--area"); tl.add_argument("--tag")
    tl.add_argument("--all", dest="all_tasks", action="store_true", help="Include done tasks")
    tl.add_argument("--ops",     action="store_true", help="Shortcut for --area ops")
    tl.add_argument("--youtube", action="store_true", help="Shortcut for --tag youtube")

    tk = sub.add_parser("task", help="[alias: task-list] Linear task list")
    tk.add_argument("--area"); tk.add_argument("--tag")
    tk.add_argument("--all", dest="all_tasks", action="store_true", help="Include done tasks")
    tk.add_argument("--ops",     action="store_true", help="Shortcut for --area ops")
    tk.add_argument("--youtube", action="store_true", help="Shortcut for --tag youtube")

    tb = sub.add_parser("task-board",  help="Grouped task board: OPEN / IN PROGRESS / WAITING / BLOCKED")
    tb.add_argument("--area"); tb.add_argument("--tag")
    tb.add_argument("--ops",     action="store_true", help="Shortcut for --area ops")
    tb.add_argument("--youtube", action="store_true", help="Shortcut for --tag youtube")

    ta = sub.add_parser("task-active", help="[alias: task-board] Grouped active-task board")
    ta.add_argument("--area"); ta.add_argument("--tag")
    ta.add_argument("--ops",     action="store_true", help="Shortcut for --area ops")
    ta.add_argument("--youtube", action="store_true", help="Shortcut for --tag youtube")

    ts  = sub.add_parser("task-show",   help="Show full task detail"); ts.add_argument("task_id", type=int)
    tu  = sub.add_parser("task-update", help="Update a task");         tu.add_argument("task_id", type=int)
    tdn = sub.add_parser("task-done",   help="Mark a task as done");   tdn.add_argument("task_id", type=int)
    tdel= sub.add_parser("task-delete", help="Delete a task (soft)");  tdel.add_argument("task_id", type=int)

    # ── learning paths ────────────────────────────────────────────────────────
    sub.add_parser("learning-path-add",  help="Add a new learning path")
    sub.add_parser("learning-path-list", help="List learning paths")
    lps  = sub.add_parser("learning-path-show",   help="Show learning path detail");   lps.add_argument("path_id", type=int)
    lpu  = sub.add_parser("learning-path-update", help="Update a learning path");      lpu.add_argument("path_id", type=int)
    lpdel= sub.add_parser("learning-path-delete", help="Delete a learning path (soft)"); lpdel.add_argument("path_id", type=int)

    # ── learning items ────────────────────────────────────────────────────────
    sub.add_parser("learning-add",   help="Add a learning topic or resource")
    sub.add_parser("learning-today", help="Show active learning items")

    ll = sub.add_parser("learning-list", help="List learning items")
    ll.add_argument("--status", help="Filter by status (todo/in-progress/done)")

    lshow = sub.add_parser("learning-show",   help="Show full learning item detail"); lshow.add_argument("item_id", type=int)
    lu    = sub.add_parser("learning-update", help="Update a learning item");         lu.add_argument("item_id", type=int)
    lstart= sub.add_parser("learning-start",  help="Mark learning item as in-progress"); lstart.add_argument("item_id", type=int)
    ldone = sub.add_parser("learning-done",   help="Mark a learning item as done");   ldone.add_argument("item_id", type=int)
    ldel  = sub.add_parser("learning-delete", help="Delete a learning item (soft)");  ldel.add_argument("item_id", type=int)

    # ── memory ────────────────────────────────────────────────────────────────
    sub.add_parser("memory-link", help="Save a Notion, Obsidian, or web reference")

    mml = sub.add_parser("memory-list", help="List memory references")
    mml.add_argument("--source"); mml.add_argument("--area"); mml.add_argument("--tag")
    mml.add_argument("--ops",     action="store_true", help="Shortcut for --area ops")
    mml.add_argument("--youtube", action="store_true", help="Shortcut for --tag youtube")

    mms  = sub.add_parser("memory-show",   help="Show full memory link detail"); mms.add_argument("link_id", type=int)
    mmu  = sub.add_parser("memory-update", help="Update a memory reference");    mmu.add_argument("link_id", type=int)
    mmdel= sub.add_parser("memory-delete", help="Delete a memory reference (soft)"); mmdel.add_argument("link_id", type=int)

    # ── prompts ───────────────────────────────────────────────────────────────
    sub.add_parser("prompt-log", help="Log a prompt run")

    prl = sub.add_parser("prompt-list", help="List recent prompt runs")
    prl.add_argument("--area"); prl.add_argument("--tag")
    prl.add_argument("--limit", type=int, default=20)
    prl.add_argument("--ops",     action="store_true", help="Shortcut for --area ops")
    prl.add_argument("--youtube", action="store_true", help="Shortcut for --tag youtube")

    prs  = sub.add_parser("prompt-show",   help="Show full prompt text and notes"); prs.add_argument("prompt_id", type=int)
    pru  = sub.add_parser("prompt-update", help="Update a prompt run");              pru.add_argument("prompt_id", type=int)
    prdel= sub.add_parser("prompt-delete", help="Delete a prompt run (soft)");       prdel.add_argument("prompt_id", type=int)

    # ── Notion aliases (notion-* avoids collision with SQLite content-*) ─────
    _nc = sub.add_parser("notion-create", help="[Notion] Start a new content idea")
    _nc.add_argument("title", nargs="?", default=None)
    _nc.add_argument("--idea-name", dest="idea_name", help="[DEPRECATED] Use --title instead")
    add_common_content_fields(_nc)
    _nc.add_argument("--platform")
    _nc.add_argument("--dry-run", dest="dry_run", action="store_true")
    _nc.add_argument("--verbose", action="store_true")
    _nc.add_argument("--open",    action="store_true")

    _nu = sub.add_parser("notion-update", help="[Notion] Update a content record")
    _nu.add_argument("identifier")
    _nu.add_argument("--title"); _nu.add_argument("--idea-name", dest="idea_name", help="[DEPRECATED] Use --title instead")
    add_common_content_fields(_nu)
    _nu.add_argument("--dry-run", dest="dry_run", action="store_true")
    _nu.add_argument("--verbose", action="store_true")
    _nu.add_argument("--open",    action="store_true")

    _nl = sub.add_parser("notion-list", help="[Notion] List content pipeline")
    _nl.add_argument("--search")
    _nl.add_argument("--high-priority",       dest="high_priority",       action="store_true")
    _nl.add_argument("--ready-to-script",     dest="ready_to_script",     action="store_true")
    _nl.add_argument("--published-this-week", dest="published_this_week", action="store_true")
    _nl.add_argument("--limit", type=int, default=50)
    _nl.add_argument("--verbose", action="store_true")

    _np = sub.add_parser("notion-publish", help="[Notion] Mark content as published")
    _np.add_argument("identifier")
    _np.add_argument("--url"); _np.add_argument("--platform"); _np.add_argument("--date")
    _np.add_argument("--dry-run", dest="dry_run", action="store_true")
    _np.add_argument("--verbose", action="store_true")
    _np.add_argument("--open",    action="store_true")

    _npd = sub.add_parser("notion-publish-due",
                          help="[Notion] Publish all rows in 'Ready to Publish' with Scheduled Publish Date <= today")
    _npd.add_argument("--dry-run", dest="dry_run", action="store_true")
    _npd.add_argument("--verbose", action="store_true")

    _npa = sub.add_parser("notion-platform-add",
                          help="[Notion] Show platform adaptation plan [v1 — plan only, no Notion write]")
    _npa.add_argument("identifier")
    _npa.add_argument("--platform", required=True)
    _npa.add_argument("--dry-run", dest="dry_run", action="store_true")
    _npa.add_argument("--verbose", action="store_true")

    _nd = sub.add_parser("notion-doctor", help="[Notion] Verify environment and connectivity")
    _nd.add_argument("--verbose", action="store_true")

    _ncfp = sub.add_parser(
        "notion-create-from-preset",
        help="[Notion] Create a content idea using a Hermes preset (no flags = interactive wizard)",
    )
    _ncfp.add_argument("--preset",      default=None,   help="Preset name (e.g. podcast-episode, movie-review, tv-recap, hot-take, short-social). Prompted if omitted along with --title.")
    _ncfp.add_argument("--title",       default=None,   help="Page title (canonical idea field)")
    _ncfp.add_argument("--idea-name",   dest="idea_name", default=None, help="[DEPRECATED] Use --title instead")
    _ncfp.add_argument("--series",      default=None,   help="Series / Format override")
    _ncfp.add_argument("--priority",    default=None,   help="Priority override (Low / Medium / High)")
    _ncfp.add_argument("--platform",    dest="platforms", action="append", default=[], metavar="PLATFORM",
                       help="Platform (repeatable: --platform TikTok --platform 'IG Reel')")
    _ncfp.add_argument("--slug",        default=None,   help="Slug / Handle override")
    _ncfp.add_argument("--team",        dest="teams",   action="append", default=[], metavar="TEAM",
                       help="Team name (repeatable)")
    _ncfp.add_argument("--player",      dest="players", action="append", default=[], metavar="PLAYER",
                       help="Player name (repeatable)")
    _ncfp.add_argument("--source-link", dest="source_link", default=None, help="Source URL")
    _ncfp.add_argument("--notes",       default=None,   help="Notes / Angle text")
    _ncfp.add_argument("--dry-run",     dest="dry_run", action="store_true")
    _ncfp.add_argument("--verbose",     action="store_true")
    _ncfp.add_argument("--open",        action="store_true", help="Open page in browser after creation")

    sub.add_parser("notion-platforms", help="[Notion] List all platform profiles")

    # ── agents ────────────────────────────────────────────────────────────────
    sub.add_parser("agent-list", help="List all configured agents (reads agents.yaml)")
    ags = sub.add_parser("agent-show", help="Show detail for a configured agent")
    ags.add_argument("name", help="Agent name (e.g. ronin, maya, alfred)")

    # ── Ronin — cybersecurity runtime ─────────────────────────────────────────
    ronin_p   = sub.add_parser("ronin", help="Ronin security runtime (scan, approve, lockdown, incidents, …)")
    ronin_sub = ronin_p.add_subparsers(dest="ronin_subcommand", metavar="subcommand")

    rsc = ronin_sub.add_parser(
        "scan",
        help="Scan a path or agent — delegates to Ronin CLI, then shows scan history",
    )
    rsc.add_argument("target", nargs="?", default=None,
                     help="Agent name (e.g. alfred, maya, ronin) or absolute/relative path")
    rsc.add_argument("--all-agents", dest="all_agents", action="store_true",
                     help="Scan all configured agent roots (from agents.yaml)")

    rap = ronin_sub.add_parser(
        "approve",
        help="Mark a path or incident as trusted/accepted; optionally refreshes Ronin baseline",
    )
    rap.add_argument(
        "target",
        help="Agent name (e.g. alfred), absolute path, or incident ID (e.g. inc_xxx)",
    )
    rap.add_argument(
        "--reason", default="",
        help="Operator note describing why this is approved",
    )

    rqu = ronin_sub.add_parser(
        "quarantine",
        help="Mark a path or incident as isolated/suspicious with an audit record",
    )
    rqu.add_argument(
        "target",
        help="Agent name (e.g. alfred), absolute path, or incident ID (e.g. inc_xxx)",
    )
    rqu.add_argument(
        "--reason", default="",
        help="Operator note describing why this is quarantined",
    )

    ronin_sub.add_parser("status",           help="Posture overview: services, CLI, DB, baseline")
    ronin_sub.add_parser("lockdown",         help="Engage Ronin lockdown mode")
    ronin_sub.add_parser("safe-mode",        help="Engage Ronin safe mode")
    ronin_sub.add_parser("resume",           help="Resume normal operations (exit safe-mode/lockdown)")
    ronin_sub.add_parser("rebuild-baseline", help="Rebuild the Ronin integrity baseline")

    rtl = ronin_sub.add_parser("timeline", help="Show agent event timeline")
    rtl.add_argument("agent_id", type=int, nargs="?", default=1, help="Agent ID (default: 1)")
    rtl.add_argument("--limit", type=int, default=20)

    rin = ronin_sub.add_parser("incidents", help="List recent incidents")
    rin.add_argument("--limit", type=int, default=20)

    ris = ronin_sub.add_parser("incident", help="Show incident detail")
    ris.add_argument("incident_id", help="Incident ID (e.g. inc_1774933889289)")

    rlo = ronin_sub.add_parser("logs", help="Show recent service logs")
    rlo.add_argument("--lines", type=int, default=50)

    rmon = ronin_sub.add_parser(
        "monitor",
        help="Daemon lifecycle and health monitoring (status / start / stop / restart / dashboard)",
    )
    rmon_sub = rmon.add_subparsers(dest="monitor_action", metavar="action")
    rmon_sub.add_parser("status",    help="Daemon health: services, uptime, heartbeat, mode")
    rmon_sub.add_parser("start",     help="Start ronin.service + ronin-watchdog.service")
    rmon_sub.add_parser("stop",      help="Stop ronin.service + ronin-watchdog.service")
    rmon_sub.add_parser("restart",   help="Restart ronin.service + ronin-watchdog.service")
    rmon_sub.add_parser("dashboard", help="Full monitoring dashboard snapshot")

    rvault_p   = ronin_sub.add_parser(
        "vault",
        help="Batcave-scoped vault protection (shadow / unshadow / freeze / unfreeze / status)",
    )
    rvault_sub = rvault_p.add_subparsers(dest="ronin_vault_action", metavar="action")
    rvault_sub.add_parser("shadow",   help="Apply Batcave privacy mode")
    rvault_sub.add_parser("unshadow", help="Restore normal Batcave UI")
    rvault_sub.add_parser("freeze",   help="Apply Batcave execution brake")
    rvault_sub.add_parser("unfreeze", help="Restore normal Batcave execution")
    rvault_sub.add_parser("status",   help="Report Batcave protection state")

    # ── Maya operations ───────────────────────────────────────────────────────
    sub.add_parser("maya-target",    help="[Maya] Show current lead-gen target config")

    mset = sub.add_parser("maya-set", help="[Maya] Set industry, state, city, zip, or limit")
    mset.add_argument("key",   help="Field: industry | state | city | zip | limit")
    mset.add_argument("value", nargs="+", help="New value (multiple words OK for city/state)")

    sub.add_parser("maya-run",       help="[Maya] Trigger lead scraper run")

    mcl = sub.add_parser("maya-calls", help="[Maya] Show call list")
    mcl.add_argument("--open",    action="store_true", help="Only uncalled leads")
    mcl.add_argument("--website", action="store_true", help="Only leads with a website")
    mcl.add_argument("--top",     action="store_true", help="Top 10 by lead score")
    mcl.add_argument("--reviews", action="store_true", help="Sort by review count desc")

    mcd = sub.add_parser("maya-called",    help="[Maya] Mark a lead as called (IDX from maya-calls)")
    mcd.add_argument("n", type=int, help="Lead index (1-based full-list IDX from maya-calls)")

    sub.add_parser("maya-rotate",   help="[Maya] Re-sort uncalled leads by priority score")
    sub.add_parser("maya-db",       help="[Maya] Show JSON storage file overview")
    sub.add_parser("maya-clean",    help="[Maya] Remove nameless and duplicate-phone leads")
    sub.add_parser("maya-reset-day",help="[Maya] Clear all called flags (keeps all leads)")
    sub.add_parser("maya-analyze",  help="[Maya] Analyze lead data: score, ratings, coverage")

    # ── Elena operational awareness (read-only) ───────────────────────────────
    sub.add_parser("elena-health", help="[Elena] Service health and lead status overview")
    elo = sub.add_parser("elena-logs",   help="[Elena] Recent log/activity output")
    elo.add_argument("--lines", type=int, default=50)
    elc = sub.add_parser("elena-connect", help="[Elena] Configure Alfred's API credentials for Elena's control API")
    elc.add_argument("--base-url", dest="base_url", default=None, help="e.g. http://127.0.0.1:3000")
    elc.add_argument("--token",    dest="token",    default=None, help="token from Elena's .api_token file")

    # ── Telegram client intake pipeline ────────────────────────────────────────
    sub.add_parser("client-list", help="[Clients] List onboarded clients (SQLite identity store)")
    cs = sub.add_parser("client-show", help="[Clients] Show one client's detail")
    cs.add_argument("client_id", help="e.g. GA-XXXXX")

    tir = sub.add_parser("telegram-intake-run", help="[Clients] Run the Telegram client-intake polling bot")
    tir.add_argument("--max-iterations", dest="max_iterations", type=int, default=None,
                      help="Stop after N poll iterations (default: run forever)")
    tir.add_argument("--poll-interval", dest="poll_interval", type=float, default=2.0,
                      help="Seconds between polls (default: 2.0)")

    # ── Agent-aware Telegram surface (setup/check/run across Telegram-facing agents) ──
    tg_p   = sub.add_parser("telegram", help="[Telegram] Agent-aware setup/check/run across Telegram-facing agents (intake, briefing, alfred)")
    tg_sub = tg_p.add_subparsers(dest="telegram_subcommand", metavar="subcommand")

    tgs = tg_sub.add_parser("setup", help="Configure/update Telegram-facing settings for selected agents")
    tgs.add_argument("--agents", required=True, help="Comma-separated agent names (intake,briefing,alfred) or 'all'")
    tgs.add_argument("--username", default=None, help="Bot username to resolve into website deep links (intake/alfred)")
    tgs.add_argument("--run-tests", dest="run_tests", action="store_true", help="Run the local test suite after setup")
    tgs.add_argument("--dry-run", dest="dry_run", action="store_true", help="Show planned changes without writing")

    tgc = tg_sub.add_parser("check", help="Verify Telegram-facing readiness for selected agents")
    tgc.add_argument("--agents", required=True, help="Comma-separated agent names (intake,briefing,alfred) or 'all'")
    tgc.add_argument("--run-tests", dest="run_tests", action="store_true", help="Run relevant tests as part of the check")
    tgc.add_argument("--fast", action="store_true", help="Skip slower checks (file reads, tests) for a quick pass")

    tgr = tg_sub.add_parser("run", help="Run one Telegram runtime surface")
    tgr.add_argument("--agent", required=True, help="Agent name to run (currently: intake)")
    tgr.add_argument("--max-iterations", dest="max_iterations", type=int, default=None,
                      help="Stop after N poll iterations (default: run forever)")
    tgr.add_argument("--poll-interval", dest="poll_interval", type=float, default=2.0,
                      help="Seconds between polls (default: 2.0)")

    sub.add_parser("notion-client-sync", help="[Clients] Best-effort mirror of SQLite clients into the Notion Client DB")

    td = sub.add_parser("task-deliver", help="[Clients] Deliver a client task: writes Notion Delivery Status + Dropbox Link, marks the task done, notifies the client")
    td.add_argument("task_id", type=int)
    td.add_argument("--dropbox-link", dest="dropbox_link", required=True, help="Operator-supplied, delivery-scoped Dropbox link")
    td.add_argument("--note", dest="note", default=None, help="Optional note appended to the delivery audit trail")
    td.add_argument("--force-redeliver", dest="force_redeliver", action="store_true", help="Allow re-sending the exact same link already recorded for this task")

    # ── Briefing pipeline ─────────────────────────────────────────────────────
    bf   = sub.add_parser("briefing-fetch",  help="[Briefing] Fetch from all configured sources")
    bf.add_argument("--verbose", action="store_true")

    br   = sub.add_parser("briefing-rank",   help="[Briefing] Rank and filter fetched items")
    br.add_argument("--verbose", action="store_true")
    br.add_argument("--top-n", dest="top_n", type=int, default=30)

    brd  = sub.add_parser("briefing-render", help="[Briefing] Render markdown briefing")
    brd.add_argument("--verbose", action="store_true")

    bs   = sub.add_parser("briefing-send",   help="[Briefing] Send briefing to Telegram")
    bs.add_argument("--verbose", action="store_true")

    brun = sub.add_parser("briefing-run",    help="[Briefing] Full pipeline: fetch→rank→render→send")
    brun.add_argument("--verbose", action="store_true")
    brun.add_argument("--send",    action="store_true", help="Send to Telegram after rendering")

    # ── Briefing config and track management ──────────────────────────────────
    sub.add_parser("briefing-config-show",   help="[Briefing] Show current config and track status")
    sub.add_parser("briefing-config-update", help="[Briefing] Update model/caps interactively")
    sub.add_parser("briefing-track-show",    help="[Briefing] Show all tracks with status and progress")

    btd = sub.add_parser("briefing-track-done",    help="[Briefing] Mark a track as done for today")
    btd.add_argument("track", help="Track name (e.g. bible, lesson, civics, market, quiz)")

    bte = sub.add_parser("briefing-track-enable",  help="[Briefing] Enable a track")
    bte.add_argument("track", help="Track name")

    btx = sub.add_parser("briefing-track-disable", help="[Briefing] Disable a track")
    btx.add_argument("track", help="Track name")

    # ── Book of the month ─────────────────────────────────────────────────────
    bbs = sub.add_parser("briefing-book-set",  help="[Briefing] Set the book of the month")
    bbs.add_argument("title",  help="Book title (use quotes)")
    bbs.add_argument("author", help="Author name (use quotes)")

    sub.add_parser("briefing-book-show", help="[Briefing] Show the current book of the month")

    # ── YouTube ───────────────────────────────────────────────────────────────
    ytu = sub.add_parser("youtube-upload", help="[YouTube] Upload a video file to YouTube")
    ytu.add_argument("file",                                  help="Local video file path")
    ytu.add_argument("--title",       required=True,          help="Video title")
    ytu.add_argument("--description", default="",             help="Video description")
    ytu.add_argument("--tags",        default="",             help="Comma-separated tags")
    ytu.add_argument("--privacy",     default="private",      help="public | private | unlisted")
    ytu.add_argument("--thumbnail",   default=None,           help="Thumbnail image path")
    ytu.add_argument("--notion-id",   dest="notion_id",       help="Notion page ID or slug for write-back")
    ytu.add_argument("--client",      default=None,           help="Client label")

    # ── Websites ──────────────────────────────────────────────────────────────
    wsi = sub.add_parser("website-init",    help="[Website] Initialize a website project")
    wsi.add_argument("slug",                     help="Project slug (e.g. my-site)")
    wsi.add_argument("--title",      default=None,        help="Site title (defaults to slug)")
    wsi.add_argument("--label",      default=None,        help="Display label (defaults to title)")
    wsi.add_argument("--owner-type", dest="owner_type",   default="internal",
                     choices=list(OWNER_TYPES),
                     help="Owner type (default: internal)")
    wsi.add_argument("--status",     default="draft",
                     choices=list(STATUSES),
                     help="Initial status (default: draft)")
    wsi.add_argument("--site-kind",  dest="site_kind",    default="content",
                     choices=list(SITE_KINDS),
                     help="Site kind (default: content)")
    wsi.add_argument("--pinned",     action="store_true", help="Pin this project in website-list")

    wsb = sub.add_parser("website-build",   help="[Website] Build static HTML into artifacts/")
    wsb.add_argument("slug",                help="Project slug")

    wsp = sub.add_parser("website-preview", help="[Website] Serve site locally for preview (not production)")
    wsp.add_argument("slug",                help="Project slug")
    wsp.add_argument("--port", type=int, default=8000, help="Local port (default: 8000)")

    wvp = sub.add_parser("website-video-publish", help="[Website] Add/update a video record and rebuild")
    wvp.add_argument("--project",     required=True,             help="Project slug")
    wvp.add_argument("--title",       required=True,             help="Video title")
    wvp.add_argument("--youtube-id",  dest="youtube_id",  default="", help="YouTube video ID")
    wvp.add_argument("--youtube-url", dest="youtube_url", default="", help="YouTube URL (computed from ID if omitted)")
    wvp.add_argument("--description", default="",                help="Video description")
    wvp.add_argument("--no-rebuild",  dest="no_rebuild",  action="store_true", help="Skip site rebuild")

    vpa = sub.add_parser("video-publish-all", help="[Publish] Full pipeline: upload → website → Notion")
    vpa.add_argument("file",                              help="Local video file path")
    vpa.add_argument("--title",      required=True,       help="Video title")
    vpa.add_argument("--project",    required=True,       help="Website project slug")
    vpa.add_argument("--description", default="",         help="Video description")
    vpa.add_argument("--tags",        default="",         help="Comma-separated tags")
    vpa.add_argument("--privacy",     default="private",  help="public | private | unlisted")
    vpa.add_argument("--thumbnail",   default=None,       help="Thumbnail image path")
    vpa.add_argument("--notion-id",   dest="notion_id",   help="Notion page ID or slug for write-back")
    vpa.add_argument("--force", action="store_true", help="Skip Ronin posture preflight and proceed")

    sub.add_parser("website-list", help="[Website] List all registered website projects")

    # ── Perf ──────────────────────────────────────────────────────────────────
    pf = sub.add_parser("perf", help="Time key Alfred commands and report threshold grades")
    pf.add_argument("--project", default=None, help="Project slug for website-build sample (auto-detected if omitted)")

    # ── Shopify ───────────────────────────────────────────────────────────────
    shc = sub.add_parser("shopify-connect", help="[Shopify] Save and validate store credentials")
    shc.add_argument("--shop-domain",  dest="shop_domain",  default=None, help="e.g. your-store.myshopify.com")
    shc.add_argument("--access-token", dest="access_token", default=None, help="shpat_... admin token")

    sub.add_parser("shopify-status",       help="[Shopify] Show connected store info")

    sss = sub.add_parser("shopify-seed-store", help="[Shopify] Write data/shopify/seed.json scaffold")
    sss.add_argument("--force", action="store_true", help="Overwrite existing seed file")

    sls = sub.add_parser("shopify-launch-store", help="[Shopify] Push seed.json products + pages to store")
    sls.add_argument("--force", action="store_true", help="Skip Ronin posture preflight and proceed")

    # ── Coaching ──────────────────────────────────────────────────────────────
    cr = sub.add_parser("coaching-run", help="[Coaching] Log a coaching session")
    cr.add_argument("--domain", default=None, choices=["cyber", "marketing", "paid-ads", "sales", "business"], help="Coaching domain")
    cr.add_argument("--incident", default=None, help="Related Ronin incident ID (e.g. INC014)")
    cr.add_argument("--scan-target", dest="scan_target", default=None, help="Related Ronin scan target")
    cr.add_argument("--files", default=None, help="Comma-separated file paths reviewed in this session")
    cr.add_argument("--notes", default=None, help="Free-text notes for this session")
    cr.add_argument("--activity-file", dest="activity_file", default=None, help="Path to a file containing raw session activity")
    cr.add_argument("--stdin", action="store_true", help="Read raw session activity from stdin")

    cl = sub.add_parser("coaching-list", help="[Coaching] List logged coaching sessions")
    cl.add_argument("--domain", default=None, choices=["cyber", "marketing", "paid-ads", "sales", "business"], help="Filter by domain")
    cl.add_argument("--tag", default=None, help="Filter by tag")
    cl.add_argument("--limit", type=int, default=20, help="Max rows to show (default: 20)")

    cs = sub.add_parser("coaching-show", help="[Coaching] Show full coaching session detail")
    cs.add_argument("coaching_id", type=int)

    ctf = sub.add_parser("coaching-taskify", help="[Coaching] Convert a coaching session into a task")
    ctf.add_argument("coaching_id", type=int)
    ctf_group = ctf.add_mutually_exclusive_group(required=True)
    ctf_group.add_argument("--preview", action="store_true", help="Preview the task that would be created, without saving")
    ctf_group.add_argument("--apply", action="store_true", help="Create the task")

    return parser


# ── Helpers ───────────────────────────────────────────────────────────────────

def _all_commands(parser: argparse.ArgumentParser) -> list[str]:
    return list(parser._subparsers._actions[-1].choices.keys())  # type: ignore[union-attr]


def _missing_id_hint(command: str) -> str:
    examples = {
        "project-show":    "alfred project-show 3",
        "project-update":  "alfred project-update 3",
        "project-done":    "alfred project-done 3",
        "project-delete":  "alfred project-delete 3",
        "content-show":    "alfred content-show 5",
        "content-update":  "alfred content-update 5",
        "content-delete":  "alfred content-delete 5",
        "task-show":       "alfred task-show 4",
        "task-update":     "alfred task-update 4",
        "task-done":       "alfred task-done 4",
        "task-delete":     "alfred task-delete 4",
        "learning-path-show":   "alfred learning-path-show 1",
        "learning-path-update": "alfred learning-path-update 1",
        "learning-path-delete": "alfred learning-path-delete 1",
        "learning-show":   "alfred learning-show 6",
        "learning-update": "alfred learning-update 6",
        "learning-start":  "alfred learning-start 6",
        "learning-done":   "alfred learning-done 6",
        "learning-delete": "alfred learning-delete 6",
        "memory-show":     "alfred memory-show 8",
        "memory-update":   "alfred memory-update 8",
        "memory-delete":   "alfred memory-delete 8",
        "prompt-show":     "alfred prompt-show 9",
        "prompt-update":   "alfred prompt-update 9",
        "prompt-delete":   "alfred prompt-delete 9",
        "agent-show":      "alfred agent-show maya",
        "coaching-show":     "alfred coaching-show 2",
        "coaching-taskify":  "alfred coaching-taskify 2 --preview",
    }
    example = examples.get(command, f"alfred {command} <id>")
    return f"  This command requires an ID. Example: {example}"


# ── Main ──────────────────────────────────────────────────────────────────────

# Thin filter-flag aliases: flag dest -> (canonical attr, canonical value).
_FILTER_FLAG_ALIASES: dict[str, tuple[str, str]] = {
    "ops":     ("area", "ops"),
    "youtube": ("tag",  "youtube"),
}


def _resolve_filter_aliases(args: argparse.Namespace) -> str | None:
    """
    Translate thin filter-flag aliases (e.g. --ops) into their canonical
    --area/--tag attrs on args, in place. Returns an error message on a
    conflicting combination (e.g. --ops --area ronin), else None.
    """
    for flag_dest, (target_attr, value) in _FILTER_FLAG_ALIASES.items():
        if getattr(args, flag_dest, False):
            existing = getattr(args, target_attr, None)
            if existing and existing != value:
                return f"Cannot combine --{flag_dest} with --{target_attr} {existing} (they conflict)."
            setattr(args, target_attr, value)
    return None


def main() -> None:
    parser = build_parser()
    known  = _all_commands(parser)

    if len(sys.argv) >= 2:
        candidate = sys.argv[1]
        if not candidate.startswith("-") and candidate not in known:
            suggestion = did_you_mean(candidate, known)
            print(f"  Unknown command: '{candidate}'")
            if suggestion:
                print(f"  Did you mean:    alfred {suggestion}")
            else:
                print("  Run: alfred --help  to see all commands.")
            sys.exit(1)

    try:
        args = parser.parse_args()
    except SystemExit as e:
        if e.code == 0:
            raise  # --help / --version: propagate clean exit
        if len(sys.argv) >= 2 and sys.argv[1] in known:
            print(_missing_id_hint(sys.argv[1]))
        sys.exit(1)

    alias_error = _resolve_filter_aliases(args)
    if alias_error:
        print(f"  {alias_error}")
        sys.exit(1)

    if getattr(args, "area", None):
        try:
            args.area = validate_area(args.area)
        except ValueError as e:
            print(f"  {e}")
            sys.exit(1)

    # ── system ────────────────────────────────────────────────────────────────
    if args.command == "init-db":
        init_db(); print("Alfred database initialized."); return

    if args.command == "repair-areas":
        fixed = repair_bad_area_values()
        print(f"Repaired {fixed} record(s)." if fixed else "No corrupted area values found.")
        return

    if args.command == "repair":
        cmd_repair(args)
        return

    if args.command == "area-list":
        print("=== Standard Areas ===")
        for area in sorted(VALID_AREAS):
            print(f"  {area}")
        return

    # ── vault export (flat) ───────────────────────────────────────────────────
    if args.command == "vault-export":
        cmd_vault_export(dry_run=getattr(args, "dry_run", False)); return
    if args.command == "vault-config-show":
        cmd_vault_config_show(); return
    if args.command == "vault-config-set":
        cmd_vault_config_set(args.path); return
    if args.command == "vault-seed":
        cmd_vault_seed(
            dry_run=getattr(args, "dry_run", False),
            config_path=getattr(args, "config_path", None),
        ); return

    # ── vault (Batcave surface group) ─────────────────────────────────────────
    if args.command == "vault":
        vsub = getattr(args, "vault_subcommand", None)
        if not vsub:
            parser.parse_args(["vault", "--help"])
            return
        _VAULT_DISPATCH = {
            "open":   cmd_vault_open,
            "close":  cmd_vault_close,
            "status": cmd_vault_status,
            "health": cmd_vault_health,
        }
        vfn = _VAULT_DISPATCH.get(vsub)
        if vfn:
            vfn()
        else:
            print(f"  Unknown vault subcommand: '{vsub}'")
            print("  Subcommands: open | close | status | health")
            sys.exit(1)
        return

    if args.command == "batcave":
        bcsub = getattr(args, "batcave_subcommand", None)
        if not bcsub:
            parser.parse_args(["batcave", "--help"])
            return
        if bcsub == "setup-pin":
            import getpass as _gp
            pin = getattr(args, "pin", None) or _gp.getpass("  Operator fallback PIN: ")
            if not pin.strip():
                print("  Error: PIN cannot be empty."); sys.exit(1)
            set_operator_pin(pin.strip())
            print("  Operator fallback PIN set.")
        elif bcsub == "set-session-pin":
            import getpass as _gp2
            pin = getattr(args, "pin", None) or _gp2.getpass("  Session PIN: ")
            if not pin.strip():
                print("  Error: PIN cannot be empty."); sys.exit(1)
            set_session_pin(pin.strip())
            print("  Session PIN set. Training mode cleared.")
        elif bcsub == "clear-pin":
            clear_all_pins()
            print("  All PINs cleared.")
        elif bcsub == "training-mode":
            action = getattr(args, "action", None)
            if action == "enable":
                enable_training_mode()
                print("  Training mode enabled. Session PIN cleared.")
            elif action == "disable":
                disable_training_mode()
                print("  Training mode disabled.")
        elif bcsub == "status":
            import json as _json
            status = get_auth_status()
            print("  ── Batcave Auth Status ──")
            for k, v in status.items():
                print(f"  {k:<28} {v}")
        else:
            print(f"  Unknown batcave subcommand: '{bcsub}'")
            print("  Subcommands: setup-pin | set-session-pin | clear-pin | training-mode | status")
            sys.exit(1)
        return

    # ── agents (no DB connection needed) ─────────────────────────────────────
    if args.command == "agent-list":
        list_agents(); return
    if args.command == "agent-show":
        show_agent(args.name); return

    if args.command == "hq":
        from .hq import cmd_hq
        cmd_hq(); return

    if args.command == "perf":
        cmd_perf(args); return

    # ── Ronin — cybersecurity runtime ─────────────────────────────────────────
    if args.command == "ronin":
        sub = getattr(args, "ronin_subcommand", None)
        if not sub:
            parser.parse_args(["ronin", "--help"])
            return
        if sub == "monitor":
            _MONITOR_DISPATCH = {
                "status":    cmd_ronin_monitor_status,
                "start":     cmd_ronin_monitor_start,
                "stop":      cmd_ronin_monitor_stop,
                "restart":   cmd_ronin_monitor_restart,
                "dashboard": cmd_ronin_monitor_dashboard,
            }
            mon_action = getattr(args, "monitor_action", None) or "status"
            mon_fn = _MONITOR_DISPATCH.get(mon_action)
            if mon_fn:
                mon_fn()
            else:
                print(f"  Unknown monitor action: '{mon_action}'")
                print("  Actions: status | start | stop | restart | dashboard")
                sys.exit(1)
            return

        if sub == "vault":
            _RONIN_VAULT_DISPATCH = {
                "shadow":   cmd_ronin_vault_shadow,
                "unshadow": cmd_ronin_vault_unshadow,
                "freeze":   cmd_ronin_vault_freeze,
                "unfreeze": cmd_ronin_vault_unfreeze,
                "status":   cmd_ronin_vault_status,
            }
            vault_action = getattr(args, "ronin_vault_action", None)
            if not vault_action:
                parser.parse_args(["ronin", "vault", "--help"])
                return
            vfn = _RONIN_VAULT_DISPATCH.get(vault_action)
            if vfn:
                vfn()
            else:
                print(f"  Unknown ronin vault action: '{vault_action}'")
                print("  Actions: shadow | unshadow | freeze | unfreeze | status")
                sys.exit(1)
            return

        _RONIN_DISPATCH = {
            "scan":             lambda a: cmd_ronin_scan(a.target, a.all_agents),
            "approve":          lambda a: cmd_ronin_approve(a.target, getattr(a, "reason", "") or ""),
            "quarantine":       lambda a: cmd_ronin_quarantine(a.target, getattr(a, "reason", "") or ""),
            "status":           lambda a: cmd_ronin_status(),
            "lockdown":         lambda a: cmd_ronin_lockdown(),
            "safe-mode":        lambda a: cmd_ronin_safe_mode(),
            "resume":           lambda a: cmd_ronin_resume(),
            "rebuild-baseline": lambda a: cmd_ronin_rebuild_baseline(),
            "timeline":         lambda a: cmd_ronin_timeline(a.agent_id, a.limit),
            "incidents":        lambda a: cmd_ronin_incidents(a.limit),
            "incident":         lambda a: cmd_ronin_incident_show(a.incident_id),
            "logs":             lambda a: cmd_ronin_logs(a.lines),
        }
        handler = _RONIN_DISPATCH.get(sub)
        if handler:
            handler(args)
        else:
            print(f"  Unknown ronin subcommand: '{sub}'")
            print("  Run: alfred ronin --help  to see all subcommands.")
            sys.exit(1)
        return

    # ── Maya operations ───────────────────────────────────────────────────────
    _MAYA_OPS = {
        "maya-target":    lambda a: cmd_maya_target(),
        "maya-set":       lambda a: cmd_maya_set(a.key, " ".join(a.value)),
        "maya-run":       lambda a: cmd_maya_run(),
        "maya-calls":     lambda a: cmd_maya_calls(open_only=a.open, website_only=a.website, top=a.top, by_reviews=a.reviews),
        "maya-called":    lambda a: cmd_maya_called(a.n),
        "maya-rotate":    lambda a: cmd_maya_rotate(),
        "maya-db":        lambda a: cmd_maya_db(),
        "maya-clean":     lambda a: cmd_maya_clean(),
        "maya-reset-day": lambda a: cmd_maya_reset_day(),
        "maya-analyze":   lambda a: cmd_maya_analyze(),
    }
    if args.command in _MAYA_OPS:
        _MAYA_OPS[args.command](args); return

    # ── Elena ─────────────────────────────────────────────────────────────────
    if args.command == "elena-health":
        cmd_elena_health(); return
    if args.command == "elena-logs":
        cmd_elena_logs(args.lines); return
    if args.command == "elena-connect":
        cmd_elena_connect(args); return

    if args.command == "telegram-intake-run":
        cmd_telegram_intake_run(args); return

    if args.command == "telegram":
        sub = getattr(args, "telegram_subcommand", None)
        if not sub:
            parser.parse_args(["telegram", "--help"])
            return
        _TELEGRAM_DISPATCH = {
            "setup": cmd_telegram_setup,
            "check": cmd_telegram_check,
            "run":   cmd_telegram_run,
        }
        handler = _TELEGRAM_DISPATCH.get(sub)
        if handler:
            handler(args)
        else:
            print(f"  Unknown telegram subcommand: '{sub}'")
            print("  Run: alfred telegram --help  to see all subcommands.")
            sys.exit(1)
        return

    # ── YouTube ───────────────────────────────────────────────────────────────
    if args.command == "youtube-upload":
        if not _YOUTUBE_AVAILABLE:
            print("YouTube commands require Google auth libraries.\n  pip install google-api-python-client google-auth-oauthlib google-auth-httplib2")
            return
        cmd_youtube_upload(args); return

    # ── Websites + Publish ────────────────────────────────────────────────────
    _WEBSITE_CMDS = {
        "website-init":          lambda a: cmd_website_init(a),
        "website-build":         lambda a: cmd_website_build(a),
        "website-preview":       lambda a: cmd_website_preview(a),
        "website-video-publish": lambda a: cmd_website_video_publish(a),
        "website-list":          lambda a: cmd_website_list(a),
        "video-publish-all":     lambda a: cmd_video_publish_all(a),
    }
    if args.command in _WEBSITE_CMDS:
        if not _WEBSITES_AVAILABLE:
            print("Website commands require jinja2.\n  pip install jinja2")
            return
        _WEBSITE_CMDS[args.command](args); return

    # ── Shopify ───────────────────────────────────────────────────────────────
    _SHOPIFY_CMDS = {
        "shopify-connect":      lambda a: cmd_shopify_connect(a),
        "shopify-status":       lambda a: cmd_shopify_status(a),
        "shopify-seed-store":   lambda a: cmd_shopify_seed_store(a),
        "shopify-launch-store": lambda a: cmd_shopify_launch_store(a),
    }
    if args.command in _SHOPIFY_CMDS:
        if not _SHOPIFY_AVAILABLE:
            print("Shopify commands require 'requests'.\n  pip install requests")
            return
        _SHOPIFY_CMDS[args.command](args); return

    # ── Notion (no DB connection needed) ─────────────────────────────────────
    if args.command in ("notion-create", "notion-update", "notion-list",
                        "notion-publish", "notion-publish-due",
                        "notion-platform-add", "notion-doctor",
                        "notion-create-from-preset"):
        if not _NOTION_AVAILABLE:
            print("Notion commands require 'requests'. Run: pip install requests")
            return
        {
            "notion-create":              cmd_content_create,
            "notion-update":              cmd_content_update,
            "notion-list":                cmd_content_list,
            "notion-publish":             cmd_content_publish,
            "notion-publish-due":         cmd_publish_due,
            "notion-platform-add":        cmd_content_platform_add,
            "notion-doctor":              cmd_content_doctor,
            "notion-create-from-preset":  cmd_content_create_from_preset,
        }[args.command](args)
        return

    if args.command == "notion-platforms":
        from .notion.platforms import PLATFORMS, describe_platform
        print("=== Platform Profiles ===\n")
        for slug in PLATFORMS:
            describe_platform(slug)
            print()
        return

    # ── Briefings (no DB connection needed) ──────────────────────────────────
    _BRIEFING_COMMANDS = {
        "briefing-fetch":          cmd_briefing_fetch,
        "briefing-rank":           cmd_briefing_rank,
        "briefing-render":         cmd_briefing_render,
        "briefing-send":           cmd_briefing_send,
        "briefing-run":            cmd_briefing_run,
        "briefing-config-show":    cmd_briefing_config_show,
        "briefing-config-update":  cmd_briefing_config_update,
        "briefing-track-show":     cmd_briefing_track_show,
        "briefing-track-done":     cmd_briefing_track_done,
        "briefing-track-enable":   cmd_briefing_track_enable,
        "briefing-track-disable":  cmd_briefing_track_disable,
        "briefing-book-set":       cmd_briefing_book_set,
        "briefing-book-show":      cmd_briefing_book_show,
    }
    if args.command in _BRIEFING_COMMANDS:
        if not _BRIEFINGS_AVAILABLE:
            print("Briefing commands require the briefings subpackage.")
            return
        _BRIEFING_COMMANDS[args.command](args)
        return

    # ── SQLite commands (need DB connection) ──────────────────────────────────
    conn = get_connection()
    try:
        if   args.command == "project-add":    add_project(conn)
        elif args.command in ("project-list", "project"): list_projects(conn, status=getattr(args,"status",None), area=getattr(args,"area",None), tag=getattr(args,"tag",None))
        elif args.command == "project-show":   show_project(conn, args.project_id)
        elif args.command == "project-update": update_project(conn, args.project_id)
        elif args.command == "project-done":   done_project(conn, args.project_id)
        elif args.command == "project-delete": delete_project(conn, args.project_id)

        elif args.command == "content-add":    add_content_task(conn)
        elif args.command in ("content-list", "content"): list_content_tasks(conn, status=getattr(args,"status",None), area=getattr(args,"area",None), tag=getattr(args,"tag",None))
        elif args.command == "content-show":   show_content_task(conn, args.task_id)
        elif args.command == "content-today":  content_today(conn)
        elif args.command == "content-update": update_content_task(conn, args.task_id)
        elif args.command == "content-delete": delete_content_task(conn, args.task_id)

        elif args.command == "task-add":    add_task(conn)
        elif args.command in ("task-list", "task"): list_tasks(conn, area=getattr(args,"area",None), tag=getattr(args,"tag",None), all_tasks=getattr(args,"all_tasks",False))
        elif args.command in ("task-board", "task-active"): board_tasks(conn, area=getattr(args,"area",None), tag=getattr(args,"tag",None))
        elif args.command == "task-show":   show_task(conn, args.task_id)
        elif args.command == "task-update": update_task(conn, args.task_id)
        elif args.command == "task-done":   done_task(conn, args.task_id)
        elif args.command == "task-delete": delete_task(conn, args.task_id)

        elif args.command == "learning-path-add":    add_learning_path(conn)
        elif args.command == "learning-path-list":   list_learning_paths(conn)
        elif args.command == "learning-path-show":   show_learning_path(conn, args.path_id)
        elif args.command == "learning-path-update": update_learning_path(conn, args.path_id)
        elif args.command == "learning-path-delete": delete_learning_path(conn, args.path_id)

        elif args.command == "learning-add":    add_learning_item(conn)
        elif args.command == "learning-list":   list_learning_items(conn, status=getattr(args,"status",None))
        elif args.command == "learning-show":   show_learning_item(conn, args.item_id)
        elif args.command == "learning-today":  learning_today(conn)
        elif args.command == "learning-update": update_learning_item(conn, args.item_id)
        elif args.command == "learning-start":  start_learning_item(conn, args.item_id)
        elif args.command == "learning-done":   done_learning_item(conn, args.item_id)
        elif args.command == "learning-delete": delete_learning_item(conn, args.item_id)

        elif args.command == "memory-link":   add_memory_link(conn)
        elif args.command == "memory-list":   list_memory_links(conn, source=getattr(args,"source",None), area=getattr(args,"area",None), tag=getattr(args,"tag",None))
        elif args.command == "memory-show":   show_memory_link(conn, args.link_id)
        elif args.command == "memory-update": update_memory_link(conn, args.link_id)
        elif args.command == "memory-delete": delete_memory_link(conn, args.link_id)

        elif args.command == "prompt-log":    log_prompt(conn)
        elif args.command == "prompt-list":   list_prompts(conn, area=getattr(args,"area",None), tag=getattr(args,"tag",None), limit=getattr(args,"limit",20))
        elif args.command == "prompt-show":   show_prompt(conn, args.prompt_id)
        elif args.command == "prompt-update": update_prompt(conn, args.prompt_id)
        elif args.command == "prompt-delete": delete_prompt(conn, args.prompt_id)

        elif args.command == "coaching-run":      cmd_coaching_run(conn, args)
        elif args.command == "coaching-list":     cmd_coaching_list(conn, args)
        elif args.command == "coaching-show":     cmd_coaching_show(conn, args)
        elif args.command == "coaching-taskify":  cmd_coaching_taskify(conn, args)

        elif args.command == "client-list": list_clients(conn)
        elif args.command == "client-show": show_client(conn, args.client_id)
        elif args.command == "notion-client-sync": cmd_notion_client_sync(conn)
        elif args.command == "task-deliver": cmd_task_deliver(conn, args)

    finally:
        conn.close()


if __name__ == "__main__":
    main()
