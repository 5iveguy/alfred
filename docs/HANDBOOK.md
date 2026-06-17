# Alfred v1 — Operations Handbook

> Version: 1.2 — 2026-05-27  
> Personal CLI orchestration system. Projects, tasks, content, learning, prompts,
> agent visibility, lead ops, briefings, websites, and Shopify — all from one entry point.
>
> Entry point: `alfred <command>`  
> Database: `data/alfred.db` (SQLite, soft-delete everywhere)

---

## Table of Contents

1. [System Model](#system-model)
2. [File Tree](#file-tree)
3. [Module Map](#module-map)
4. [Database Tables](#database-tables)
5. [Area & Tag System](#area--tag-system)
6. [Priority, Pinning & Urgency Scoring](#priority-pinning--urgency-scoring)
7. [Delegation System](#delegation-system)
8. [Record Fingerprints & DB Hash](#record-fingerprints--db-hash)
9. [Command Reference](#command-reference)
10. [HQ — Command Center](#hq--command-center)
11. [Agent Ecosystem](#agent-ecosystem)
12. [Briefing Pipeline](#briefing-pipeline)
13. [Maya — Lead Operations](#maya--lead-operations)
14. [Elena — SMS Booking Visibility](#elena--sms-booking-visibility)
15. [Ronin — Security Runtime](#ronin--security-runtime)
16. [Notion / Content Pipeline](#notion--content-pipeline)
17. [YouTube & Websites](#youtube--websites)
18. [Shopify](#shopify)
19. [Config Files](#config-files)
20. [Optional Dependencies](#optional-dependencies)
21. [Daily Workflows](#daily-workflows)
22. [Extending Alfred](#extending-alfred)

---

## System Model

Alfred uses a four-layer model. Each layer has a distinct role:

| Layer | Command surface | Role |
|-------|----------------|------|
| **Projects** | `alfred project-list` | Overview — initiatives, ownership, stage |
| **Tasks** | `alfred task-list` / `alfred task-board` | Execution — what's actively being worked |
| **Tags** | applied to any record | Differentiation — client, platform, type, state |
| **Content** | `alfred content-*` | Content artifact layer — publishing pipeline items only |

**Rules that follow from this model:**

- If work is active and requires action, it should be a **task** and surface in `task-board`
- Projects reflect stage/progress based on their linked tasks (progress shown as `open/total`)
- Content records are publishing artifacts (idea → scripted → filmed → published) — they are **not** a second project system
- Content items link to projects through tags and metadata rather than a separate project hierarchy
- Tags are the differentiation layer: client identity, platform, type, tier — use tags, not additional areas or sub-systems
- Actionable security upgrades should live in normal tasks under `area=ronin`

**Core command model:**

```bash
alfred hq            # morning opener — all agents + posture in one view
alfred project-list  # overview layer — projects with task progress
alfred task-list     # execution layer — linear task list, stable columns
alfred task-board    # execution layer — grouped board (OPEN / IN PROGRESS / WAITING / BLOCKED)
alfred task-active   # alias for task-board
```

---

## File Tree

```
alfred-v1/
│
├── pyproject.toml                  # Package metadata, deps, console scripts
│
├── src/alfred/
│   ├── cli.py                      # ALL commands registered here — single entry point
│   ├── db.py                       # Schema, get_connection(), init_db(), db_hash()
│   ├── helpers.py                  # ask(), VALID_AREAS, urgency_score(), record_hash()
│   ├── hq.py                       # cmd_hq() — command center dashboard (read-only)
│   │
│   ├── projects.py                 # project-* commands (SQLite)
│   ├── tasks.py                    # task-* commands (SQLite)
│   ├── content.py                  # content-* commands (SQLite); content-project-* deleted
│   ├── learning.py                 # learning-path-* + learning-* commands (SQLite)
│   ├── memory.py                   # memory-link/list/show/update/delete (SQLite)
│   ├── prompts.py                  # prompt-log/list/show/update/delete (SQLite)
│   ├── agents.py                   # agent-list/show — reads agents.yaml, no DB
│   │
│   ├── maya_ops.py                 # maya-* commands — reads/writes Maya's JSON directly
│   ├── elena_ops.py                # elena-health/logs — read-only, no DB writes
│   ├── ronin_runtime.py            # alfred ronin scan/approve/status/lockdown/… — cybersecurity runtime
│   ├── perf.py                     # perf — times key commands, shows DB hash
│   │
│   ├── briefings/                  # Daily briefing pipeline (optional: feedparser, anthropic)
│   │   ├── commands.py             # CLI handlers → service calls
│   │   ├── service.py              # Orchestrates fetch→rank→render→send
│   │   ├── fetcher.py              # Pulls RSS + YouTube sources
│   │   ├── ranker.py               # Scores and filters signals
│   │   ├── renderer.py             # Markdown rendering + Claude synthesis
│   │   ├── tracks.py               # Track state machine (enabled/done/progress)
│   │   ├── sources.py              # Source registry loader
│   │   ├── bible_plan.py           # 365-day reading plan logic
│   │   ├── lessons.py              # Command/networking lessons content
│   │   ├── telegram.py             # Send briefing to Telegram
│   │   └── config.py               # Loads data/config/briefing.yaml
│   │
│   ├── notion/                     # Notion content pipeline (optional: requests)
│   │   ├── commands.py             # notion-* CLI handlers
│   │   ├── entrypoints.py          # Standalone console scripts (content-create etc.)
│   │   ├── service.py              # Business logic — create/update/publish
│   │   ├── client.py               # Raw Notion API calls
│   │   ├── resolver.py             # Resolve identifier → page ID
│   │   ├── schema.py               # Notion field map (33 registered fields)
│   │   ├── platforms.py            # Platform profiles (YouTube, TikTok, IG Reel…)
│   │   ├── preset_service.py       # Hermes preset creation
│   │   └── output.py               # Terminal formatting
│   │
│   ├── youtube/                    # YouTube upload (optional: google-api-python-client)
│   │   ├── client.py               # OAuth + upload logic
│   │   └── commands.py             # cmd_youtube_upload
│   │
│   ├── websites/                   # Static site builder (optional: jinja2)
│   │   ├── builder.py              # HTML generation from templates
│   │   ├── commands.py             # website-* CLI handlers
│   │   ├── registry.py             # Site registry (OWNER_TYPES, STATUSES, SITE_KINDS)
│   │   ├── store.py                # Read/write data/websites/registry.json
│   │   └── preview.py              # Local HTTP preview server
│   │
│   ├── publish/
│   │   └── commands.py             # video-publish-all: YouTube → website → Notion
│   │
│   ├── shopify/                    # Shopify store ops (optional: requests)
│   │   ├── client.py               # Shopify Admin API calls
│   │   └── commands.py             # shopify-* CLI handlers
│   │
│   └── helpbot/                    # Multi-channel help bot (Discord, Telegram, WhatsApp)
│       ├── router.py               # Dispatch inbound messages
│       ├── service.py              # Bot service loop
│       ├── knowledge.py            # Knowledge base loader
│       └── channels/               # Per-channel adapters
│
├── data/
│   ├── alfred.db                   # Primary SQLite database (authoritative)
│   ├── config/
│   │   ├── agents.yaml             # Agent registry: name, path, type, services
│   │   ├── briefing.yaml           # Briefing model, caps, tracks (enable/disable here)
│   │   ├── briefing_state.json     # Runtime track state — auto-managed
│   │   ├── bible_reading.json      # Bible plan current day/passage state
│   │   └── hermes.yaml             # Notion content pipeline presets and defaults
│   ├── sources/
│   │   ├── web_sources.yaml        # RSS/web feeds for briefings
│   │   └── youtube_channels.yaml   # YouTube channels for briefing fetcher
│   ├── briefings/
│   │   └── daily/YYYY-MM-DD/
│   │       ├── briefing.md         # Rendered output
│   │       ├── ranked.json         # Scored signal list
│   │       └── sources.json        # Raw fetched items
│   ├── imports/notes/inbox/        # Staging area for imported raw notes
│   └── websites/
│       ├── registry.json           # Website project registry
│       └── templates/              # Jinja2 HTML templates per project
│
├── artifacts/
│   └── websites/                   # Built static site output (HTML, assets)
│
└── docs/
    ├── HANDBOOK.md                 # This file
    ├── schema.md                   # DB schema reference
    ├── workflows.md                # Workflow guide
    └── debugging/                  # Debug notes per subsystem
```

---

## Module Map

| Module | What it owns | Storage |
|--------|-------------|---------|
| `projects.py` | Project records | SQLite `projects` |
| `tasks.py` | Tasks (linked to projects) | SQLite `tasks` |
| `content.py` | Content pipeline items (`content-*` commands); `content-project-*` deleted — use `project-*` for initiatives | SQLite `content_tasks` |
| `learning.py` | Learning paths + items | SQLite `learning_paths`, `learning_items` |
| `memory.py` | Reference links (Notion, Obsidian, web) | SQLite `memory_links` |
| `prompts.py` | Prompt run log | SQLite `prompt_runs` |
| `agents.py` | Agent registry viewer | `data/config/agents.yaml` |
| `hq.py` | Command center dashboard | Read-only: all agents + Alfred DB |
| `maya_ops.py` | Lead engine control | Maya's `data/leads.json`, `config/business.json` |
| `elena_ops.py` | SMS booking agent visibility | `elena_agent1.0/elena_leads.json` (read-only) |
| `ronin_runtime.py` | Ronin cybersecurity runtime | Ronin DB + systemd + CLI |
| `briefings/` | Daily intelligence briefing pipeline | `data/briefings/daily/` |
| `notion/` | Content pipeline via Notion API | Notion database |
| `youtube/` | Video upload + metadata | YouTube Data API |
| `websites/` | Static site builder | `data/websites/`, `artifacts/` |
| `publish/` | Full video publish orchestration | Combines YouTube + website + Notion |
| `shopify/` | Store products/pages | Shopify Admin API |

---

## Database Tables

All tables use **soft delete** (`is_deleted = 0`). Nothing is ever physically removed.

```
projects         — name, area, tags, status, priority, pinned, scheduled, description, notes
tasks            — project_id, title, area, tags, status, priority, pinned,
                   scheduled, due_date (canonical: deadline), done_at, notes
content_tasks    — title, type, status, priority,
                   scheduled, due_date (canonical: deadline), published_date, notes
learning_paths   — name, description, status, priority, pinned
learning_items   — path_id, topic, resource_url, status, priority, notes, completed_at
ronin_upgrades   — area, tags, title, priority, pinned, status, next_action, notes
memory_links     — label, url_or_path, source, area, tags, priority, pinned, notes
prompt_runs      — label, area, tags, prompt_text, output_notes, tool, priority, pinned

content_projects — [legacy data only] table retained for existing linked records;
                   no active CLI commands; use projects table for new initiatives
```

**Canonical workflow vocabulary:**

| Term | Meaning | Display label |
|------|---------|---------------|
| `status` | current execution state | Status |
| `deadline` | must-finish-by date | Deadline |
| `scheduled` | planned execution window | Scheduled |

DB column `due_date` stores the `deadline` value. User-facing prompts and show output use "Deadline".
DB column `scheduled` stores the `scheduled` value (available on `tasks`, `projects`, `content_tasks`).

**Status values:**

| Table | Valid statuses |
|-------|---------------|
| projects | active / paused / done / archived |
| tasks | open / done |
| content_tasks | idea / scripted / filmed / edited / scheduled / published |
| learning_items | todo / in-progress / done |
| ronin_upgrades | idea / planned / in-progress / done |

Run `alfred init-db` once on a fresh install. Safe to re-run — idempotent. Prints SHA256 of the DB file on completion.  
Run `alfred repair-areas` if area fields contain multiple space-separated slugs.

**Two separate content status systems — no automatic sync:**

Alfred has two independent status systems for content. They serve different purposes and do not sync automatically:

| System | Table/surface | Status values | Managed by |
|--------|--------------|--------------|------------|
| SQLite content pipeline | `content_tasks` | `idea / scripted / filmed / edited / scheduled / published` | `alfred content-*` commands |
| Notion content pipeline | Notion DB (via `content_tasks` Status field) | `Idea / Ready for Revision / Scripted / In Production / Published` | `alfred notion-*` commands, Hermes |

If you update status in SQLite via `alfred content-update`, it does **not** update Notion, and vice versa. These are parallel tracking surfaces — use the one appropriate to your current workflow. Use `alfred notion-*` for the Hermes-integrated production pipeline; use `alfred content-*` for local SQLite artifact tracking.

---

## Area & Tag System

Every record has two classification fields:

- **area** — single primary slug for navigation and filtering. One word only.
- **tags** — comma-separated secondary labels for search and cross-cutting concerns.

Valid primary areas:

```
alfred    basketball    content    instagram    learning
music-video    ops    ronin    tiktok    vlog
```

Use `alfred area-list` to print this at any time.

**Platform guidance:**
- Use `tiktok` or `instagram` as the primary area when work is platform-specific
- Use `content` as the primary area for general cross-platform work
- Use tags and/or the dedicated content `platform` field for additional platform context

**In practice:**
```bash
# Correct — single slug in area, extra context in tags
area: ops
tags: content, marketing

# Platform-specific work
area: tiktok
tags: short-form, creator

# Filter by area in list commands
alfred project-list --area ops
alfred task-list --area tiktok --tag creator
```

Non-standard areas are accepted with a warning. Run `alfred repair-areas` to fix any records where area accidentally holds multiple slugs.

**Note on `alfred` area vs `alfred` tag:** The area slug `alfred` and the delegation tag `alfred` are separate concepts. See [Delegation System](#delegation-system) below.

### Client Tag Taxonomy

Use **tags, not areas**, for client identity, tier, or celebrity classification. Areas describe the type of work; tags describe who it's for.

**Status / tier tags**

| Tag | Use for |
|-----|---------|
| `vip` | top-tier client, highest priority |
| `celebrity` | public figure / celebrity |
| `high-priority-client` | important client requiring fast turnaround |
| `important-client` | notable client worth flagging |

**Client type tags**

`rapper` · `streamer` · `athlete` · `creator` · `podcaster` · `artist` · `brand` · `business-owner` · `influencer`

**Client identity pattern** — `client:<name-slug>`

```bash
# Celebrity client — rap project
area: ops
tags: celebrity, rapper, vip, client:drake

# Streamer — Instagram deliverable
area: instagram
tags: important-client, streamer, client:adin-ross

# Athlete — general content
area: content
tags: athlete, celebrity, client:lebron-james

# Filter all drake work
alfred task-list --tag client:drake
alfred project-list --tag client:drake
```

Keep client slugs lowercase and hyphenated. One `client:` tag per record — use tier and type tags alongside it for filtering.

---

## Priority, Pinning & Urgency Scoring

Every table supports `priority` and `pinned`.

**Priority levels** (sorted critical → low):
```
critical   high   medium   low
```

**Pinned** — boolean. Pinned records float to the top of every list view, above priority order.

**Urgency score** — used for internal sort order. Score is 1–19:

| Component | Points |
|-----------|--------|
| critical priority base | 10 |
| high priority base | 7 |
| medium priority base | 4 |
| low priority base | 1 |
| pinned | +3 |
| due date: overdue | +6 |
| due date: today | +4 |
| due date: upcoming | +2 |

A critical + pinned + overdue task scores **19** (maximum). Rows sort by pinned → urgency score → due date. Higher score = act first.

---

## Delegation System

The tag `alfred` is a reserved **delegation marker**. Adding it to any record means Alfred owns that item autonomously.

**In list views:** the `alfred` tag is stripped from the displayed tag string and replaced with the `⚙` prefix symbol.

**In show/detail views:** `format_tags()` returns all tags including `alfred`, so the full picture is always visible.

**Practical meaning:** tag a task, project, or upgrade with `alfred` when you want to signal that it's scheduled, automated, or delegated to the system rather than requiring your manual attention.

```bash
# Tagging during creation
alfred task-add
> Tags: alfred, ops, learning     # ← alfred tag added here

# In task-list this renders as (⚙ in second marker slot, alfred stripped from tags):
#   [OPEN]          📌⚙  [12]   My delegated task      area=ops          pri=medium    tags=ops, learning

# In task-show this renders as:
#   Tags : alfred, ops, learning   # full display
```

Implementation: `DELEGATION_TAG = "alfred"` in `helpers.py`. `format_tags_display()` returns `(is_delegated: bool, display_str: str)` — all list modules use this pattern.

---

## Record Fingerprints & DB Hash

Alfred builds SHA256 into the interface to reinforce security habits at the terminal level.

**Record fingerprints** — every `show` command prints a truncated SHA256 of key identity + state fields:

| Entity | Fingerprint fields |
|---|---|
| project | id, name, updated_at, notes |
| task | id, title, **status**, created_at, notes |
| content task | id, title, **status**, created_at, notes |
| learning item | id, topic, **status**, created_at, notes |
| learning path | id, name, created_at |
| memory link | id, label, created_at, notes |
| prompt | id, label, created_at, prompt_text |

```
Fingerprint : a3f9c12b847e1d20f6ab…8bc14e97
```

Status is included in task, content-task, and learning-item fingerprints so that state transitions (open → done, idea → published, todo → done) are always captured. If a record's fingerprint changes unexpectedly, something touched it outside of Alfred.

**DB file hash** — printed by `alfred init-db` and `alfred perf`:

```
db  7e926930d7323085…80bb8147  /home/admin/alfred-v1/data/alfred.db
```

Also shown in the `alfred hq` dashboard footer and in `alfred ronin status`. Bookmark or log the hash after major changes to establish a baseline.

Implementation: `record_hash(fields: dict)` and `db_hash()` in `helpers.py` / `db.py`.

---

## Command Reference

### System

```bash
alfred hq                # command center / morning opener — all agents + GOTHAM STATE
alfred init-db           # initialize / migrate database — prints SHA256 on completion
alfred area-list         # print valid area slugs
alfred repair-areas      # fix corrupted multi-word area values
alfred perf              # benchmark key commands and report grades — shows DB hash
```

### Projects

```bash
alfred project-add
alfred project-list [--area ops] [--tag content] [--status active|paused|done|archived]
alfred project         # alias for project-list — same flags
alfred project-show   <id>      # includes scheduled, SHA256 fingerprint
alfred project-update <id>      # fields: name, area, tags, priority, status, scheduled
alfred project-done   <id>
alfred project-delete <id>
```

### Tasks

```bash
alfred task-add
alfred task-list   [--area ops] [--tag X] [--all]   # linear list — stable columns, state label
alfred task        [--area ops] [--tag X] [--all]   # alias for task-list
alfred task-board  [--area ops] [--tag X]            # grouped board: OPEN / IN PROGRESS / WAITING / BLOCKED
alfred task-active [--area ops] [--tag X]            # alias for task-board
alfred task-show   <id>                              # full detail — status, scheduled, deadline, fingerprint
alfred task-update <id>                              # fields: title, area, tags, priority, status, scheduled, deadline
alfred task-done   <id>
alfred task-delete <id>
```

**Display-state tags** (presentation layer, no schema change):

| Tag on task | Display state | Board bucket |
|-------------|--------------|-------------|
| `blocked` | BLOCKED | BLOCKED |
| `delegated` | DELEGATED | WAITING |
| `waiting` | WAITING | WAITING |
| `in-progress` | IN PROGRESS | IN PROGRESS |
| _(none of above)_ | OPEN | OPEN |

`delegated` tasks show as `DELEGATED` in `task-list` but group under WAITING on `task-board`. The `⚙` marker also appears on any task tagged `alfred`.

### Content (SQLite — publishing artifact layer)

Content records track the publishing pipeline (idea → scripted → filmed → published).
Use the main `project-*` commands for initiative-level containers.
Link content items to projects via tags rather than a separate project hierarchy.

```bash
# Content pipeline items / episodes
alfred content-add
alfred content-list [--area X] [--status X]
alfred content         # alias for content-list — same flags
alfred content-show   <id>      # includes scheduled, deadline
alfred content-update <id>      # fields: title, type, status, priority, scheduled, deadline
alfred content-delete <id>
```

`content-today` is kept for backward compatibility (`[legacy]` in help) but not part of the primary workflow.
`content-project-*` has been deleted from the codebase. The `content_projects` DB table is retained for existing data only.

### Learning

```bash
# Learning paths (containers)
alfred learning-path-add
alfred learning-path-list
alfred learning-path-show   <id>
alfred learning-path-update <id>
alfred learning-path-delete <id>

# Learning items
alfred learning-add
alfred learning-today                        # show active items
alfred learning-list [--status todo|in-progress|done]
alfred learning-show   <id>
alfred learning-update <id>
alfred learning-start  <id>                  # mark in-progress
alfred learning-done   <id>
alfred learning-delete <id>
```

### Memory Links

```bash
alfred memory-link                            # save a Notion / Obsidian / web reference
alfred memory-list [--source X] [--area X] [--tag X]
alfred memory-show   <id>
alfred memory-update <id>
alfred memory-delete <id>
```

### Prompt Log

```bash
alfred prompt-log                             # log a prompt run
alfred prompt-list [--area X] [--tag X] [--limit 20]
alfred prompt-show   <id>
alfred prompt-update <id>
alfred prompt-delete <id>
```

### Filter flags (project-list, content-list, task-list, task-board, task-active, memory-list, prompt-list)

- `--area` is validated against the standard area list (`alfred area-list`). An unknown area exits with an error and a did-you-mean suggestion instead of silently returning an empty list.
- `--tag` stays free-form (substring match) — no validation.
- `--ops` is a shortcut for `--area ops`; `--youtube` is a shortcut for `--tag youtube`. Combining a shortcut with a conflicting explicit `--area`/`--tag` value is an error.

### Agents

```bash
alfred agent-list              # list agents from agents.yaml (includes last scan date and trust level per agent)
alfred agent-show <name>       # detail view: type, path, services, Ronin scan history
```

`agent-show` pulls Ronin scan_history records for the agent's path and reports scan count, last scan timestamp, action, and trust level — giving real scan visibility without faking data.

### Ronin — Cybersecurity Runtime

Ronin = Personal Integrity & Operational Monitoring System. The Operator decides. Ronin enforces.

```bash
alfred ronin scan [target] [--all-agents]  # scan path or agent (e.g. alfred, maya, /some/path)
alfred ronin approve <target>              # approve a path in the Ronin baseline
alfred ronin status                        # posture dashboard: services, incidents, scans, baseline hash, GOTHAM verdict
alfred ronin lockdown                      # engage lockdown mode
alfred ronin safe-mode                     # engage safe mode
alfred ronin resume                        # resume normal operations
alfred ronin rebuild-baseline              # rebuild the integrity baseline
alfred ronin timeline [agent_id] [--limit 20]
alfred ronin incidents [--limit 20]
alfred ronin incident <incident_id>
alfred ronin logs [--lines 50]
```

### Maya Operations

```bash
alfred maya-target
alfred maya-set <key> <value>                 # key: industry|state|city|zip|limit
alfred maya-run
alfred maya-calls [--open] [--website] [--top] [--reviews]
alfred maya-called <IDX>
alfred maya-rotate
alfred maya-db
alfred maya-clean
alfred maya-reset-day
alfred maya-analyze
```

### Elena

```bash
alfred elena-health
alfred elena-logs [--lines 50]
```

### Briefing Pipeline

```bash
alfred briefing-run [--send]
alfred briefing-fetch [--verbose]
alfred briefing-rank [--verbose] [--top-n 30]
alfred briefing-render [--verbose]
alfred briefing-send [--verbose]
alfred briefing-config-show
alfred briefing-config-update
alfred briefing-track-show
alfred briefing-track-enable  <track>
alfred briefing-track-disable <track>
alfred briefing-track-done    <track>
alfred briefing-book-set  "Title" "Author"
alfred briefing-book-show
```

### Notion Pipeline

```bash
alfred notion-create [title] [--series X] [--priority X] [--platform X] [--slug X] [--dry-run] [--open]
alfred notion-update <identifier> [--title X] [--series X] [--priority X] [--slug X]
alfred notion-list [--search X] [--high-priority] [--ready-to-script] [--published-this-week] [--limit 50]
alfred notion-publish <identifier> [--url X] [--platform X] [--date X]
alfred notion-platform-add <identifier> --platform <platform>    # [v1 — plan only, no Notion write]
alfred notion-doctor [--verbose]
alfred notion-platforms
alfred notion-create-from-preset --preset <name> [--title X] [--priority X]
```

### YouTube, Websites, Publish

```bash
alfred youtube-upload <file> --title "X" [--description X] [--tags X] [--privacy public] [--thumbnail X] [--notion-id X]

alfred website-list
alfred website-init <slug> [--title X] [--owner-type internal] [--site-kind content] [--pinned]
alfred website-build <slug>
alfred website-preview <slug> [--port 8000]
alfred website-video-publish --project <slug> --title "X" --youtube-id <id>

alfred video-publish-all <file> --title "X" --project <slug> [--notion-id X]
```

### Shopify

```bash
alfred shopify-connect [--shop-domain X] [--access-token X]
alfred shopify-status
alfred shopify-seed-store [--force]
alfred shopify-launch-store
```

---

## HQ — Command Center

`alfred hq` is the **morning opener** — a read-only dashboard aggregating live status from every layer of the stack. Run it first, before opening tasks or checking anything else.

```
==================================================
  ALFRED HQ  //  2026-05-27
==================================================

  [RONIN]    ✓ monitor:5002   incidents:58    latest: MEDIUM
  [ALFRED]   tasks:16   open   critical:1    high:3    overdue:0
             !! CRITICAL  [3] ADD claudebot animation
  [MAYA]     leads:25    uncalled:25    target: plumber / Los Angeles
  [ELENA]    leads:3     port:closed   booked:1
  [BRIEFING] last run: 2026-05-26    bible: not started

  db  047aacd9251ed61a…4584a4a8  /home/admin/alfred-v1/data/alfred.db

  GOTHAM STATE: RED — critical tasks require attention
==================================================
```

`today:N` appears on the `[ALFRED]` line only when due-today tasks exist (> 0).

**GOTHAM STATE ladder:**

| State | Condition |
|-------|-----------|
| `RED` | Ronin offline, or any critical task open |
| `ELEVATED` | Any overdue items, or ≥3 high-priority tasks open |
| `WATCH` | Any high-priority tasks open (no immediate risk) |
| `CLEAR` | Operations stable |

**Architecture reflected in the state:**
- **Ronin** = security layer, top floor, always watching. Offline → immediately RED.
- **Alfred** = command layer, orchestrates all operations below. Critical/overdue escalate the state.
- **Maya** = lead engine, generates outbound opportunities.
- **Elena** = booking layer, converts inbound SMS leads.

`hq.py` reads data directly (JSON files, Ronin SQLite, Alfred SQLite, subprocess). It never modifies any data.

---

## Agent Ecosystem

Configured in `data/config/agents.yaml`.

| Agent | Type | Path | Purpose |
|-------|------|------|---------|
| alfred | cli | `/home/admin/alfred-v1` | This system |
| maya | lead-engine | `/home/admin/agents/maya_agent1.0` | Lead scraper + call ops |
| elena | booking | `/home/admin/agents/elena_agent1.0` | SMS booking automation |
| ava | assistant | `/home/admin/agents/ava_agent1.0` | General assistant |
| ronin | security | `/home/admin/ronin` | Security monitor + scanner |

Alfred wraps Maya, Elena, and Ronin with read/control commands rather than calling their internals directly. Never open raw sqlite3 connections to agent DBs outside of the designated `*_ops.py` / `*_runtime.py` modules.

---

## Briefing Pipeline

Alfred generates a daily intelligence briefing from RSS feeds, YouTube channels, and Claude synthesis.

**Requires:** `pip install alfred[briefings]` (feedparser + anthropic)

### Full pipeline run

```bash
alfred briefing-run                  # fetch → rank → render (no send)
alfred briefing-run --send           # fetch → rank → render → Telegram
```

### Step by step

```bash
alfred briefing-fetch                # pull all sources → data/briefings/daily/YYYY-MM-DD/sources.json
alfred briefing-rank                 # score + filter → ranked.json
alfred briefing-render               # Claude synthesis → briefing.md
alfred briefing-send                 # push to Telegram
```

### Tracks

```bash
alfred briefing-track-show           # all tracks and their on/off state + progress
alfred briefing-track-enable  bible  # turn on a track
alfred briefing-track-disable plex   # turn off a track
alfred briefing-track-done    market # mark done for today
```

| Track | Default | Notes |
|-------|---------|-------|
| lesson | on | LLM-generated study section |
| practice | on | Exercises |
| food_for_thought | on | Reflection prompt |
| bible | on | 365-day reading plan |
| scripture | on | Memory verse |
| watch_later | on | Up to 2 videos |
| book_of_month | on | Current reading |
| civics | on | Civics item |
| world_affairs | on | Global news |
| market | on | Market signals |
| command_lesson | on | Linux/networking lesson |
| quiz | on | Knowledge check |
| apocrypha | off | Apocrypha reading (future) |
| plex | off | Media/shows (future) |

### Book of the month

```bash
alfred briefing-book-set "Book Title" "Author Name"
alfred briefing-book-show
```

### Config

```bash
alfred briefing-config-show          # model, caps, all track states
alfred briefing-config-update        # change model or paragraph cap interactively
```

Model default: `claude-sonnet-4-6` (set in `data/config/briefing.yaml`).

### Output location

```
data/briefings/daily/YYYY-MM-DD/
    briefing.md     ← the rendered briefing
    ranked.json     ← top N scored signals
    sources.json    ← all raw fetched items
```

### Adding sources

Edit `data/sources/web_sources.yaml`:
```yaml
- name: My Feed
  url:  https://example.com/feed.xml
  type: rss
  tags: [ai, security]
  enabled: true
```

Edit `data/sources/youtube_channels.yaml` for YouTube channels.

---

## Maya — Lead Operations

Maya is the lead scraper. Alfred wraps it without importing its internals.

> **⚠ Known behavior — state and zip are stripped on every scraper run:**  
> Maya's native `load_business()` normalizes `business.json` to `{industry, city, limit}` on every call. This means `state` and `zip` values written by `alfred maya-set` are silently removed whenever `alfred maya-run` executes.  
> **Workaround:** Re-run `alfred maya-set state X` and `alfred maya-set zip X` after each `maya-run` if you need them for the next scrape target.

### Target configuration

```bash
alfred maya-target                        # show current industry / city / limit
alfred maya-set industry plumber
alfred maya-set city "Los Angeles"
alfred maya-set state CA
alfred maya-set zip 90210
alfred maya-set limit 50
```

### Running the scraper

```bash
alfred maya-run                           # trigger Maya's CLI scraper (runs up to 300s)
```

### Working the call list

```bash
alfred maya-calls                         # full list
alfred maya-calls --open                  # uncalled only
alfred maya-calls --website               # has website
alfred maya-calls --top                   # top 10 by score
alfred maya-calls --reviews               # sort by review count desc

alfred maya-called <IDX>                  # mark lead at full-list IDX as called
alfred maya-rotate                        # re-sort: uncalled by score first, called last
alfred maya-reset-day                     # clear all called flags (keep all leads)
```

### Maintenance

```bash
alfred maya-clean                         # remove nameless + duplicate-phone leads
alfred maya-db                            # storage overview — file paths and sizes
alfred maya-analyze                       # score distribution, ratings, cities, high-priority list
```

**Lead scoring formula:**
```
score = (website ? +5 : 0) + (rating × 2) + min(reviews / 10, 10.0)
```

---

## Elena — SMS Booking Visibility

Elena is a Flask-based SMS booking agent. Alfred provides read-only visibility. Never modifies Elena or its data.

```bash
alfred elena-health                       # check server.py, leads file, port 3000
alfred elena-logs [--lines 50]            # journalctl or recent lead activity fallback
```

Elena lead states:
```
COLLECTING_DETAILS → COLLECTING_CITY → CONFIRMING_JOB →
WAITING_FOR_PHOTOS → COLLECTING_ADDRESS → OWNER_CONFIRM → BOOKED / REENGAGED
```

---

## Ronin — Cybersecurity Runtime

Ronin = **Personal Integrity & Operational Monitoring System**.  
Protects workflow continuity, source integrity, operator awareness, and trusted execution environments.  
**The Operator decides. Ronin enforces. Ronin interprets. Ronin does not guess intent — it verifies trust mathematically.**

`alfred ronin` is the canonical interface. All subcommands route through `/usr/local/bin/ronin` or read the Ronin DB directly.

```bash
alfred ronin scan alfred                   # scan alfred root (agent alias)
alfred ronin scan maya                     # scan maya root
alfred ronin scan /some/path              # scan arbitrary path
alfred ronin scan --all-agents            # scan all agents from agents.yaml

alfred ronin approve <target>             # approve a path in the baseline

alfred ronin status                        # posture dashboard (see below)
alfred ronin lockdown                      # engage lockdown mode
alfred ronin safe-mode                     # engage safe mode
alfred ronin resume                        # resume normal operations

alfred ronin rebuild-baseline             # rebuild the integrity baseline

alfred ronin timeline [agent_id] [--limit 20]
alfred ronin incidents [--limit 20]        # list with severity breakdown header
alfred ronin incident <incident_id>
alfred ronin logs [--lines 50]
```

**`alfred ronin status` — posture dashboard:**

```
════════════════════════════════════════════════════════
  RONIN STATUS  //  Personal Integrity & Monitoring
════════════════════════════════════════════════════════

  Runtime paths
    ✓ Root      : /home/admin/ronin
    ✓ CLI       : /usr/local/bin/ronin
    ✓ DB        : /home/admin/ronin/db/ronin_history.db
    ✓ Baseline  : /home/admin/ronin/security/ronin_baseline.json
    Baseline entries  : 142
    Baseline SHA256   : 7e926930d7323085…80bb8147

  Alfred DB
    ✓ /home/admin/alfred-v1/data/alfred.db
    SHA256  : a3f9c12b847e1d…8bc14e97

  Services
    ✓ ronin.service              [monitor]  port=5002  active
    ✗ ronin-web.service          [web    ]  port=5003  inactive

  Incidents
    Total      : 58
    Open high  : 34
    Open med   : 24
    Open total : 58
    Latest     : 2026-03-30T22:11  [MEDIUM]  file.scan | /tmp/ronin_uploads/freeze.py

  Events
    Total scans  : 43025
    DB events    : 65
    Last scan    : 2026-03-30T15:11:29
    Path         : /tmp/ronin_uploads/freeze.py
    Action       : ALLOW  trust=75  [MEDIUM]

  ────────────────────────────────────────────────────
  POSTURE: RED — 34 high-severity incidents open
  ────────────────────────────────────────────────────
```

**POSTURE ladder:**

| State | Condition |
|---|---|
| `RED` | Ronin monitor offline OR high-severity open incidents |
| `ELEVATED` | Medium-severity open incidents (no high) |
| `WATCH` | Last scan trust level below HIGH/TRUSTED |
| `CLEAR` | Service up, no open incidents, last scan trusted |

Ronin services:
- `ronin.service` — monitor daemon (port 5002)
- `ronin-web.service` — web dashboard (port 5003)
- CLI at `/usr/local/bin/ronin`
- DB at `/home/admin/ronin/db/ronin_history.db`
- Baseline at `/home/admin/ronin/security/ronin_baseline.json`

Actionable security upgrades go in tasks under `area=ronin`.

---

## Notion / Content Pipeline

Manages the content pipeline through the Notion API.  
**Requires:** `pip install requests`  
**Env vars needed:** `NOTION_TOKEN`, `NOTION_DATA_SOURCE_ID` (or `NOTION_DATABASE_ID` as fallback)

Notion schema has **33 registered fields** in `notion/schema.py`. Core fields are live on create; production pipeline fields (Script, Animaker Scenes, Edit Plan, Shorts Variants) require the matching columns to be added in Notion first — run `alfred notion-doctor` to verify.

**Notes**

- **Title** is the canonical idea field. Every Notion content row requires a Title.
- **Series / Format** and **Priority** are Notion `select` properties. Values passed from
  the CLI (e.g. `"Hot Take"`, `"Review"`, `"Short Form"`, `"High"`, `"Medium"`, `"Low"`)
  must match the option names in your Notion database exactly. Run `alfred notion-doctor`
  to confirm field types and production readiness.
- **`--idea-name`** is accepted as a deprecated alias for `--title`. If `--title` is absent
  and `--idea-name` is provided, Alfred maps it to Title and prints a warning. If both are
  provided, `--title` wins and `--idea-name` is ignored. Prefer `--title`; `--idea-name`
  will be removed in a future release.

### Content pipeline workflow

```
Idea → Ready for Revision → Scripted → In Production → Published
 ↑            ↑                ↑              ↑
 Alfred    Hermes enrich    Claude gen    Animaker/Canva/Vizard
 creates   + status bump    + script      execute from field values
```

- **Idea**: Created by `alfred notion-create-from-preset`. Status = Idea.
- **Ready for Revision**: Hermes enriches (audience, duration, angle). Human reviews.
- **Scripted**: Claude generates script, Animaker scene plan, Edit Plan, Shorts variants.
- **In Production**: Content is being produced in Animaker, Canva, or Vizard.
- **Published**: Live. `alfred notion-publish` writes publish URL and date.

### Via `alfred` CLI (notion-* namespace)

```bash
alfred notion-create [title] [--series X] [--priority X] [--platform X] [--slug X] [--dry-run] [--open]
alfred notion-update <identifier> [--title X] [--series X] [--priority X] [--slug X]
alfred notion-list [--search X] [--high-priority] [--ready-to-script] [--published-this-week] [--limit 50]
alfred notion-publish <identifier> [--url X] [--platform X] [--date X]
alfred notion-platform-add <identifier> --platform <platform>    # [v1 — plan only, no Notion write]
alfred notion-doctor [--verbose]
alfred notion-platforms
alfred notion-create-from-preset --preset <name> [--title X] [--priority X]
```

**Filter flags for `notion-list`:**
- `--high-priority` — Priority = High
- `--ready-to-script` — Status = Ready for Revision (enriched by Hermes, awaiting script)
- `--published-this-week` — Publish Date in the last 7 days

**`notion-publish` field write dependency:**  
`--url`, `--platform`, and `--date` write to Notion only if the matching columns (`Publish URL`, `Platform(s)`, `Publish Date`) exist in your database. Run `alfred notion-doctor` to verify before relying on these in production.

**`notion-platform-add` — v1 limitation:**  
Prints a platform adaptation plan but does not write to Notion. To enable writes, add a Platform Executions sub-database in Notion and update `content_platform_add()` in `notion/service.py`.

### Via standalone console scripts

```bash
content-create [title]
content-update <identifier>
content-list
content-publish <identifier>
content-platform-add <identifier>          # [v1 — plan only, no Notion write]
content-doctor
```

### Presets (from `data/config/hermes.yaml`)

| Preset | Type | Series | Priority |
|--------|------|--------|----------|
| basketball | YouTube Long | Hot Take | High |
| movies | YouTube Long | Review | Medium |
| tv | YouTube Long | Recap | Medium |
| podcasts | Podcast Episode | Discussion | Medium |
| short-form | TikTok / IG Reel | Short Form | Medium |

```bash
alfred notion-create-from-preset --preset basketball --title "LeBron's Legacy"
alfred notion-create-from-preset --preset movies --title "Dune 3 Review" --priority High
alfred notion-create-from-preset --preset short-form --title "Quick take on X" --platform TikTok
```

### Production pipeline fields (add to Notion to unlock)

These fields are registered in `schema.py` and Hermes/Claude write to them. Add each as a **Text** (`rich_text`) column in Notion, then confirm with `alfred notion-doctor`.

| Notion column | Alfred key | Written by | Use |
|---------------|-----------|------------|-----|
| Preset | preset | (future) | tracks which preset was used |
| Target Audience | target_audience | Hermes | enrichment target |
| Duration Target | duration_target | Hermes | e.g. "8-12 min" |
| Script | script | Claude | full production script |
| Animaker Scenes | animaker_scenes | Claude | scene breakdown for Animaker |
| Edit Plan | edit_plan | Claude | Canva/layout edit notes |
| Shorts Variants | shorts_variants | Claude | short-form hook/angle variants |

### Hermes orchestration config

Hermes reads `data/config/hermes.yaml` → `hermes:` block for its workflow automation:

```yaml
hermes:
  workflow:
    pickup_status:    "Idea"              # Hermes picks up rows here
    enrich_to_status: "Ready for Revision"
    generate_to_status: "Scripted"
    production_status: "In Production"
    done_status:      "Published"         # terminal state
  enrichment_fields: [target_audience, duration_target, notes, pillar_theme]
  generation_fields: [script, animaker_scenes, edit_plan, shorts_variants]
```

To enable `target_audience` / `duration_target` writes on `notion-create-from-preset`:
1. Add "Target Audience" and "Duration Target" columns in Notion (type: Text)
2. Run `alfred notion-doctor` to confirm columns exist
3. Uncomment the `target_audience` / `duration_target_min` lines in the preset config in `hermes.yaml`

---

## YouTube & Websites

**Requires:** `pip install alfred[youtube]` and `pip install alfred[websites]`

### YouTube

```bash
alfred youtube-upload video.mp4 \
  --title "My Video" \
  --description "..." \
  --tags "tag1,tag2" \
  --privacy public \
  --thumbnail thumb.jpg \
  --notion-id <slug_or_page_id>
```

### Websites

```bash
alfred website-list
alfred website-init my-site --title "My Site" --owner-type internal --site-kind content
alfred website-build my-site                   # → artifacts/websites/my-site/
alfred website-preview my-site [--port 8000]
alfred website-video-publish \
  --project my-site \
  --title "Episode 1" \
  --youtube-id abc123xyz
```

### Full video publish pipeline

```bash
alfred video-publish-all video.mp4 \
  --title "Episode Title" \
  --project my-site \
  --description "..." \
  --notion-id <identifier>
```

Runs: YouTube upload → website rebuild → Notion write-back.

---

## Shopify

**Requires:** `pip install requests`  
Store credentials saved to project config.

```bash
alfred shopify-connect --shop-domain your-store.myshopify.com --access-token shpat_...
alfred shopify-status
alfred shopify-seed-store [--force]            # write data/shopify/seed.json scaffold (--force to overwrite)
alfred shopify-launch-store                    # push seed.json products + pages to store
```

---

## Config Files

| File | Purpose | Edit how |
|------|---------|----------|
| `data/config/agents.yaml` | Agent registry (name, path, type, services) | Edit directly |
| `data/config/briefing.yaml` | Briefing model, caps, tracks | `alfred briefing-config-update` or edit directly |
| `data/config/briefing_state.json` | Runtime track state (done today, progress) | Auto-managed by Alfred |
| `data/config/bible_reading.json` | Bible plan day/passage state | Auto-managed by Alfred |
| `data/config/hermes.yaml` | Notion content presets | Edit directly |
| `data/sources/web_sources.yaml` | RSS/web feeds for briefing fetcher | Edit directly |
| `data/sources/youtube_channels.yaml` | YouTube channels for briefing fetcher | Edit directly |
| `data/websites/registry.json` | Website project registry | Managed by `website-*` commands |

---

## Optional Dependencies

Alfred core works without any optional deps. Subpackages require extras:

```bash
# Core only (always available)
pip install -e .

# Briefings (feedparser + anthropic)
pip install -e ".[briefings]"

# YouTube uploads
pip install -e ".[youtube]"

# Static site builder
pip install -e ".[websites]"

# Development / testing
pip install -e ".[dev]"
```

Commands from unavailable subpackages print an install hint and exit cleanly — they never crash.

---

## Daily Workflows

### Morning opener

```bash
alfred hq                               # command center — all agents + GOTHAM STATE
alfred briefing-run --send              # full briefing pipeline → Telegram
```

### Work session

```bash
alfred project-list                     # overview layer — projects with task progress
alfred task-board                       # execution layer — grouped by state
alfred task-list                        # linear list if you prefer flat view
alfred learning-today                   # active learning items
```

### Deep-dive on a project

```bash
alfred project-show <id>                # full detail + fingerprint
alfred task-list --area ops             # tasks filtered to that area
alfred task-board --tag client:drake    # board filtered to a client
```

### Security posture check (Ronin)

```bash
alfred hq                               # GOTHAM STATE + Ronin incident count + last scan date
alfred ronin status                     # full posture dashboard: services, incidents, scans, baseline hash, Alfred DB SHA256, POSTURE verdict
alfred ronin incidents                  # incident list with severity breakdown (open HIGH / open MED / open total)
alfred ronin scan alfred                # scan this repo
alfred ronin scan --all-agents          # scan entire agent fleet
alfred agent-show ronin                 # show Ronin agent detail with Ronin scan history
```

### Lead session (Maya)

```bash
alfred maya-target                      # confirm industry/city/limit
alfred maya-run                         # scrape if needed
alfred maya-calls --open --top          # prioritized call list
alfred maya-called 3                    # mark lead 3 as called
alfred maya-rotate                      # re-sort after calls
```

### Verifying DB integrity

```bash
alfred hq                               # shows DB SHA256 in footer
alfred perf                             # times key commands; DB SHA256 in footer
# Compare the hash against your last known good baseline
```

### Log a prompt run

```bash
alfred prompt-log                       # interactive: label, area, tags, prompt text, output notes
alfred prompt-list                      # recent runs, pinned first
```

### Save a reference

```bash
alfred memory-link                      # interactive: label, url/path, source, area, tags
alfred memory-list --area ops           # find saved links by area
```

---

## Extending Alfred

### Adding a new command

1. Add the argparse subparser in `cli.py` → `build_parser()`
2. Add the dispatch case in `cli.py` → `main()`
3. If it needs the DB, place it in the `try/finally` block with `conn = get_connection()`
4. If it's read-only and needs no DB (like `hq`), dispatch it before the DB section
5. Add new tables to `db.py` → `init_db()` and run `alfred init-db`

### Adding a new area

Edit `VALID_AREAS` in `src/alfred/helpers.py`. Every module imports from there — single source of truth.

### Adding a new list view with delegation + markers

Use the pattern from any list module:

```python
from .helpers import format_tags_display, PRIORITY_ORDER

rows = sorted(rows, key=lambda r: (
    0 if r["pinned"] else 1,
    PRIORITY_ORDER.get(r["priority"] or "medium", 2),
))
for row in rows:
    delegated, tags_disp = format_tags_display(row["tags"])
    # Marker slots: pinned first, delegated second (deterministic order)
    pin_mark  = "📌" if row["pinned"] else "  "
    dlg_mark  = "⚙" if delegated else " "
    id_col    = f"[{row['id']}]".ljust(5)
    title_col = _trunc(row["title"], 22).ljust(22)
    area_col  = f"area={row['area'] or '—'}".ljust(16)
    tags_str  = f"  tags={tags_disp}" if tags_disp else ""
    print(f"  {pin_mark}{dlg_mark}  {id_col}  {title_col}  {area_col}{tags_str}")
```

### Adding a briefing source

Edit `data/sources/web_sources.yaml` (RSS) or `data/sources/youtube_channels.yaml` (YouTube). No code changes needed.

### Adding a Notion preset

Edit `data/config/hermes.yaml` under `content.presets`. Available immediately via `alfred notion-create-from-preset --preset <name>`.

---

*Alfred v1 — maintained by Hubert Johnson*
