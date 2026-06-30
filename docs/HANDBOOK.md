# Alfred v1 — Operations Handbook

> Version: 1.2 — 2026-05-28  
> Personal CLI orchestration system with a parallel cybersecurity integrity layer (Ronin).  
> Projects, tasks, content, learning, prompts, agent visibility, lead ops, briefings,
> websites, and Shopify — all from one entry point.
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
14. [Elena — SMS Booking and Future Conversion Layer](#elena--sms-booking-and-future-conversion-layer)
15. [Connector Layer](#connector-layer)
16. [Ronin — Security Runtime](#ronin--security-runtime)
17. [Notion / Content Pipeline](#notion--content-pipeline)
18. [Telegram Client Intake](#telegram-client-intake)
19. [YouTube & Websites](#youtube--websites)
20. [Shopify](#shopify)
21. [Config Files](#config-files)
22. [Optional Dependencies](#optional-dependencies)
23. [Daily Workflows](#daily-workflows)
24. [Extending Alfred](#extending-alfred)
25. [Unity (design vs persuasion)](#unity-design-vs-persuasion)

---

## System Model

Alfred is a two-part system: a **workflow orchestration shell** and a **parallel cybersecurity integrity layer**.

### Workflow orchestration (four layers)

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

### Service Lanes (GetAssista)

GetAssista's public service model is five standalone lanes, sold separately
or paired when it makes sense for the client:

- **Website Development** — standalone build lane
- **App Development** — standalone build lane
- **Website + App Security Posture** — standalone Ronin-facing lane
- **Device / Asset Watch** — standalone Ronin-facing lane
- **Media / Paid Ads** — standalone lane

Build lanes are never sold as dependent on a Ronin-facing lane, and
Ronin-facing lanes are never sold as dependent on a build — pairing is
optional, not a package requirement.

### Ronin — parallel security subsystem

Ronin runs alongside Alfred as a separate integrity and monitoring system. It is not part of the workflow layers above.

| Concern | What it means |
|---------|--------------|
| **Integrity monitoring** | Ronin daemon watches agent paths for filesystem changes, hash drift, and policy violations |
| **Incident tracking** | Incidents, events, and trust scores are stored in a separate Ronin DB (`/home/admin/ronin/db/ronin_history.db`) |
| **Forensic scan records** | Manual `alfred ronin scan` invocations write a `source='cli'` record into Ronin's `scan_history` table, distinct from daemon-recorded `source='monitor'` entries |
| **Posture verdict** | `alfred ronin status` derives a POSTURE (RED / ELEVATED / WATCH / CLEAR) from service health, open incidents, and last scan trust level |
| **HQ visibility** | `alfred hq` surfaces Ronin incident count, last scan date, and trust level in the GOTHAM STATE dashboard |
| **Read-only from Alfred** | Alfred never modifies Ronin's service state, restart services, or mutate the baseline — except writing forensic scan records |

Actionable Ronin work (upgrades, hardening tasks) belongs in standard Alfred tasks with `area=ronin`, not inside Ronin's own DB.

Ronin-facing client work — **Website + App Security Posture** and
**Device / Asset Watch** — is a market-facing offering even before full
automation exists. Website + App Security Posture covers website review,
web app review, posture assessment, hardening guidance, exposed-surface
review, and ongoing security guidance. Device / Asset Watch means ongoing
watch coverage for a specific device, asset, or exposed surface. Ronin is
the security/operator context behind both, not an umbrella that Website
Development or App Development sit under — those remain standalone build
lanes. Actionable work for either lane still lives in standard Alfred
tasks under `area=ronin`.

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
│   ├── vault.py                    # vault-export/seed + vault open/close/status/health
│   ├── maya_ops.py                 # maya-* commands — reads/writes Maya's JSON directly
│   ├── elena_ops.py                # elena-health/logs — read-only, no DB writes
│   ├── ronin_runtime.py            # alfred ronin scan/approve/status/lockdown/vault/… — cybersecurity runtime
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
│   │   └── preview.py              # Local HTTP preview server + Batcave connector API endpoints
│   │
│   ├── connectors/                 # Platform monitor connector layer (auth/config owned by Alfred)
│   │   ├── base.py                 # Shared config loader, status helpers, normalized summary contract
│   │   ├── meta_ads.py             # Meta Ads v1 connector (13 KPI keys; 6 alert keys)
│   │   ├── instagram.py            # Instagram scaffold (auth_required when disconnected)
│   │   ├── tiktok.py               # TikTok scaffold (auth_required when disconnected)
│   │   ├── website_monitor.py      # Website/store reachability monitor (Alfred artifact registry)
│   │   └── elena.py                # Elena read-only visibility connector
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
│   │   ├── hermes.yaml             # Notion content pipeline presets and defaults
│   │   ├── export.yaml             # Vault export root + Batcave/Maya/terminal/Ronin config
│   │   └── connectors.yaml         # Platform connector config — 5 providers: meta, instagram, tiktok, website, elena
│   ├── vault_state.json            # Batcave runtime state (PID, timestamps, shadow/freeze) — auto-managed
│   ├── vault-templates/            # Note templates seeded into vault export root by vault-seed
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
| `vault.py` | Vault export + Batcave surface (open/close/status/health) | `data/config/export.yaml`, `data/vault_state.json` |
| `maya_ops.py` | Lead engine control | Maya's `data/leads.json`, `config/business.json` |
| `elena_ops.py` | SMS booking agent visibility | `elena_agent1.0/elena_leads.json` (read-only) |
| `ronin_runtime.py` | Ronin cybersecurity runtime + Batcave vault protection + v2 awareness (`get_ronin_awareness()`) | Ronin DB + systemd + CLI + `data/vault_state.json` |
| `connectors/` | Platform monitor connector layer — normalized summary contract for Batcave compact modules | `data/config/connectors.yaml` |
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

clients              — client_id, telegram_chat_id, telegram_username, name,
                        business_name, email, status, service_tier, notes
telegram_poll_state  — singleton row; last_processed_update_id (Telegram poll restart-safety)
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

**Service-lane tags:** tag client work with one of `website-build`,
`app-build`, `security-posture`, `device-watch`, or `media-ads` to
distinguish which service lane it belongs to. Security/posture/watch work
(`security-posture`, `device-watch`) stays under `area=ronin` — do not
create a new primary area for these offers. The tag identifies the lane;
`area=ronin` keeps it inside the same actionable-task model as the rest of
Ronin's tracked work.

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

# In task-list this renders as (⚙ in second marker slot; list is scan-only,
# so area/priority/tags never appear in the row regardless of delegation):
#   [OPEN]          📌⚙  [12]   My delegated task

# In task-board (fuller per-row fields, unaffected by the list tightening):
#   📌⚙  [12]   My delegated task        area=ops          pri=medium    tags=ops, learning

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
alfred repair            # verify + repair Alfred-owned local state — see below
alfred perf              # benchmark key commands and report grades — shows DB hash
```

`alfred repair [--scope db|config|safety|all] [--dry-run] [--strict]` is
Alfred's safe local recovery surface — it does not replace `notion-doctor`
(live Notion connectivity) or `repair-areas` (still usable standalone; the
`db` scope calls the same `init_db()`/`repair_bad_area_values()` logic).
`--scope db` runs `PRAGMA integrity_check` first and hard-stops (reports
`BLOCKED`, fixes nothing) if it isn't exactly `"ok"` — corruption is never
auto-repaired. `--scope config` creates Alfred-owned local directories
(`data/`, `data/credentials/`, `data/config/`, `logs/`) if missing.
`--scope safety` is report-only and never mutates or contacts an external
system — it reports each integration (Notion, Telegram, Maya, Elena, Ronin)
as `configured` / `partial` / `absent` by component, and Dropbox as `n/a`
(no SDK — it's a stored URL field only). Default scope is `all`
(db + config + safety). `--dry-run` makes no writes in any scope.
`--strict` exits non-zero if any warning or blocker remains unresolved;
a blocker (failed integrity_check, unwritable db path) always exits
non-zero regardless of `--strict`.

`alfred hq` is the first command of the work session because it is
read-only situational awareness across Alfred, Ronin, Maya, Elena,
briefing state, and DB integrity signals. Run `alfred repair` when Alfred
itself feels off — for example after an interrupted migration, missing
local directories, suspicious local DB behavior, or when you want one safe
local recovery pass before deeper debugging. `alfred repair` verifies and
repairs Alfred-owned local state only, and reports external integration
readiness without contacting those systems; use `alfred notion-doctor`
separately when the problem appears specific to live Notion connectivity
or schema mapping.

### Projects

```bash
alfred project-add
alfred project-list [--area ops] [--tag content] [--status active|paused|done|archived]
                                 # strict scan surface: status, progress, pinned/delegated
                                 # markers, id, title only — no area/priority/tags/description
alfred project         # alias for project-list — same flags
alfred project-show   <id>      # canonical full detail — scheduled, priority, area, tags,
                                 # description, notes, SHA256 fingerprint
alfred project-update <id>      # fields: name, area, tags, priority, status, scheduled
alfred project-done   <id>
alfred project-delete <id>
```

`project-list`'s row shows a `[BLOCKED]` status override (red) when the project is tagged `blocked`, instead of the stored status — display-only, the stored status column is never changed by this. Pinned (`📌`) and delegated (`⚙`) remain the only marker glyphs; blocked is a status override, not a third marker.

### Tasks

```bash
alfred task-add
alfred task-list   [--area ops] [--tag X] [--all]   # strict scan surface: state, pinned/delegated
                                                     # markers, id, title, deadline flag only —
                                                     # no area/priority/tags/notes in the row
alfred task        [--area ops] [--tag X] [--all]   # alias for task-list
alfred task-board  [--area ops] [--tag X]            # grouped board: OPEN / IN PROGRESS / WAITING / BLOCKED
                                                      # (fuller row: area, priority, tags, notes snippet —
                                                      # board was not tightened, only task-list was)
alfred task-active [--area ops] [--tag X]            # alias for task-board
alfred task-show   <id>                              # canonical full detail — status, scheduled, deadline,
                                                      # priority, area, tags, notes, fingerprint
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

Projects support the same `blocked`-tag override on `project-list` (no board/grouping concept for projects, so only the status override applies): a project tagged `blocked` shows `[BLOCKED]` in place of its stored status (active/paused/done/archived), display-only — `project-show` and the stored column always reflect the real status.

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
alfred ronin approve <target> [--reason "..."]   # record intentional acceptance of a change or incident
alfred ronin quarantine <target> [--reason "..."] # flag as suspicious; preserve evidence
alfred ronin status                        # posture dashboard: services, incidents, scans, baseline hash, GOTHAM verdict
alfred ronin lockdown                      # engage lockdown mode
alfred ronin safe-mode                     # engage safe mode
alfred ronin resume                        # resume normal operations
alfred ronin rebuild-baseline              # rebuild the integrity baseline
alfred ronin monitor status                # daemon health: services, uptime, heartbeat, mode
alfred ronin monitor start                 # start ronin.service + ronin-watchdog.service
alfred ronin monitor stop                  # stop both services
alfred ronin monitor restart               # restart both services
alfred ronin monitor dashboard             # full monitoring dashboard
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
alfred elena-connect [--base-url] [--token]
```

### Telegram Client Intake

```bash
alfred client-list
alfred client-show GA-XXXXX
alfred telegram-intake-run [--max-iterations N] [--poll-interval S]
alfred notion-client-sync
alfred task-deliver <task_id> --dropbox-link <url> [--note "..."] [--force-redeliver]
```

### Telegram — agent-aware setup/check/run

A shared surface across every Telegram-facing agent (`intake`, `briefing`,
`alfred`, or `all`). `telegram-intake-run` above keeps working unchanged —
`telegram run --agent intake` is an additional, equivalent entry point into
the same runtime.

```bash
alfred telegram setup --agents <list|all> [--username <bot_username>] [--run-tests] [--dry-run]
alfred telegram check --agents <list|all> [--run-tests] [--fast]
alfred telegram run --agent <name>
```

- `setup` — prints each targeted agent's env-var status and BotFather
  `/setcommands` block; with `--username`, resolves the bot username into
  the website's Telegram deep links (`intake`/`alfred` only); `--dry-run`
  shows the planned change without writing; `--run-tests` runs the local
  test suite afterward.
- `check` — per-agent readiness (token/env presence, website deep-link
  placeholder resolution, optional test run) plus an overall pass/fail.
  `briefing`'s token/env is checked only if present — its absence is
  informational, not a failure. `--fast` skips file reads and tests.
- `run --agent <name>` — `intake` maps to the existing polling runtime;
  other agent names are accepted but report "not yet implemented" until a
  runtime is registered for them. `all` is not valid for `run` (one runtime
  at a time).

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
alfred notion-create [title] [--series X] [--priority X] [--platform X] [--slug X] [--status X]
                      [--content-type X] [--pillar-theme X] [--notes X] [--deadline X] [--source-link X]
                      [--teams X] [--players X] [--platforms X] [--target-audience X] [--duration-target X]
                      [--preset X] [--dry-run] [--open]
alfred notion-update <identifier> [--title X] [--series X] [--priority X] [--slug X] [...same fields as above]
alfred notion-list [--search X] [--high-priority] [--ready-to-script] [--published-this-week] [--limit 50]
alfred notion-publish <identifier> [--url X] [--platform X] [--date X]
alfred notion-platform-add <identifier> --platform <platform>    # [v1 — plan only, no Notion write]
alfred notion-doctor [--verbose]
alfred notion-platforms
alfred notion-create-from-preset [--preset <name>] [--title X] [--priority X]  # no flags = interactive wizard
```

`notion-create`/`notion-update` are interactive: any field not supplied as a
flag is prompted for one at a time (blank skips it). Select/status fields
(Series / Format, Priority, Status) show a single-pick numbered menu of the
options actually configured in your live Notion database; Content Type
(`multi_select`) shows the same kind of live menu but as a multi-pick —
comma-separated numbers or names selects more than one. If Notion has no
options configured for a given column yet, single-select fields fall back to
single-value free text and Content Type falls back to comma-separated free
text (still multiple values, just untethered from live options).
`notion-update` shows the record's current value(s) as the default for each
prompt — Enter keeps it.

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
  ALFRED HQ  //  2026-05-28
==================================================

  [RONIN]    ✓ monitor  ✓ watchdog   incidents:58    high:34  scan:2026-05-28 [MEDIUM]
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
`high:N` on the `[RONIN]` line appears only when high-severity open incidents exist.  
`scan:DATE [LEVEL]` appears only when `scan_history` has records — date is the last scan date (YYYY-MM-DD), level is the last trust level.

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

As HQ grows, it should only ever surface signals that change what the operator does next — more lines are not automatically better. HQ must remain strictly read-only: no writes, no side effects, no matter what new signal sources get added.

Planned additional signals follow the same rule:

- **Websites** — total sites, last publish date, count of stale sites (derived from `data/websites/registry.json`).
- **Elena** — leads count, port/chat status, booked count, and later a simple intake health indicator (e.g. stale leads needing follow-up).

If a metric does not change the operator's decisions today, it does not belong in `alfred hq`.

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

## Elena — SMS Booking and Future Conversion Layer

Elena is a Flask-based SMS booking agent and the future full-cycle conversion and CRM/operator layer for service + store.

In v1, Elena already runs as an independent agent at `/home/admin/agents/elena_agent1.0`, handling inbound SMS conversations for booking. Alfred is the canonical internal operator/control API client for Elena — it never writes to Elena's data directly (no file pokes, no DB pokes); Elena remains the sole owner and writer of her own state.

### Architecture boundary

| Role | Owner | Boundary |
|---|---|---|
| Operator/control API client | **Alfred** | Calls Elena's local control API (`elena_client.py`) for visibility. Never writes Elena's data directly. |
| Security / integrity monitor | **Ronin** | Continues file-integrity scanning and service/posture monitoring of Elena's path. Never becomes an application API client to Elena or anyone else — no HTTP/network code in `ronin_runtime.py`. |
| Booking engine, sole data owner | **Elena** | Owns her SMS webhook (`/sms`, Twilio) and her data file. Owns and generates her own API token (`.api_token`); Alfred only ever mirrors it. |
| Public intake surface | **Website / Getassista** | May call Elena directly for live intake. This is a documented rule only — that integration is not built as part of Alfred. |

Current Alfred surfaces:

```bash
alfred elena-health                       # server status, lead store, port 3000 reachability — API-first via
                                           # Elena's control API when configured, falls back to file/port/systemd checks
alfred elena-logs [--lines 50]            # recent lead activity — same API-first, file-fallback model
alfred elena-connect [--base-url] [--token]   # configure Alfred's credentials for Elena's control API
```

### Elena control API (read-only)

Elena exposes a minimal local HTTP control API for Alfred, bound to `127.0.0.1:3000` only (never network-exposed):

- `GET /api/health` — requires `X-Alfred-Token`; returns `{"status": "ok", "lead_count": N}`
- `GET /api/leads` — requires `X-Alfred-Token`; returns the same shape as `elena_leads.json`

Both routes are gated by a token Elena generates and owns in a local file (`.api_token` in her root) — Alfred never writes or generates this file. `alfred elena-connect` writes Alfred's matching copy to `data/credentials/elena.json` (mode `0600`) and validates it immediately against `/api/health`. No write endpoints exist; `/sms` and Elena's lead-write path are unchanged.

If `data/credentials/elena.json` is absent, or Elena's API is unreachable, times out, or returns an auth/HTTP error, `elena-health` and `elena-logs` transparently fall back to the existing file/port/systemd-based checks — no crash, no hang.

**Ronin scan coverage:** operators may include these paths in `alfred ronin scan` coverage as sensitive, since they now hold credentials/secrets:
- Elena's root / service path (already covered via `agents.yaml`)
- Elena's `.api_token`
- Alfred's `data/credentials/elena.json`

This does not require any code change to `ronin_runtime.py` — it's a scan-target choice, not new Ronin behavior.

Elena lead states (managed inside Elena, not by Alfred), in typical flow order:

- `COLLECTING_DETAILS`
- `COLLECTING_CITY`
- `CONFIRMING_JOB`
- `WAITING_FOR_PHOTOS`
- `COLLECTING_ADDRESS`
- `OWNER_CONFIRM`
- `BOOKED`
- `REENGAGED`

### Batcave visibility (connector-backed, read-only)

Batcave surfaces Elena monitoring via the `src/alfred/connectors/elena.py` connector, which calls the same `elena_ops.py` surfaces used by `alfred elena-health`. The compact module in the right rail shows:
- `lead_count`, `booked_count`
- `port_status` (open/closed), `service_status` (active/inactive/unknown)
- `recent_activity`, `last_log_at`

This is a read-only display surface only. No Elena mutation, no writes, no new capability beyond what `alfred elena-health` already provides. The connector is polled every 60 seconds by Batcave JS.

### Role in the system model

- **Today (v1):** Elena is the SMS booking layer. Alfred is the canonical internal operator/control API client for Elena — `elena-health` and `elena-logs` are API-first (via `elena_client.py`, once `alfred elena-connect` is configured) with a file/port/systemd fallback. `elena-connect` is the only command that writes anything, and it writes only Alfred's own credentials file — never Elena's data. Ronin stays security/integrity only and never gains application API-client behavior toward Elena.
- **Future:** Elena is the designated full-cycle conversion and CRM/operator layer for service + store. She will own:
  - Lead intake from first response through qualification and booking.
  - Follow-up and re-engagement workflows for existing leads and past customers.
  - Store-side customer lifecycle flows once Shopify is active (repeat buyers, VIP paths, and simple customer-facing portals or request hubs).
  - Traceable conversation and lifecycle history from "new" to "won", "lost", "re-engaged", or "repeat customer".

All future Elena integrations must keep the same boundary: Alfred orchestrates and observes; Elena owns her own internal state and data. New Alfred commands should remain read/control surfaces that call Elena's public interfaces instead of reaching into Elena's storage directly.

---

## Connector Layer

Alfred owns the connector/auth/config truth for all platform monitors. The connector layer is the Alfred-side bridge between external platform data and Batcave compact monitoring modules.

### Design principles

- Authentication and token refresh logic live in Alfred-side connector code and config. They never live only in Batcave front-end code.
- Each provider has its own connector module. There is no single opaque "social" blob.
- Every connector emits a normalized summary contract consumed by Batcave compact modules.
- Future platforms must follow the same pattern — add a block in `connectors.yaml` and a module in `src/alfred/connectors/`.

### `data/config/connectors.yaml`

Single source of truth for all 5 providers. Each block has:

```yaml
connectors:
  <provider_key>:
    enabled: true
    provider: "<provider_key>"
    label: "Human Label"
    auth_mode: "oauth"         # oauth | api_key | none
    auth_status: "disconnected" # disconnected | connected — edit this when credentials are ready
    refresh_enabled: true
    refresh_interval_seconds: 300
    account_id: ""
    profile_id: ""
    business_name: ""
    timezone: "America/Los_Angeles"
    default_date_preset: "today"
    detail_mode: "accordion"
    summary_position: "right-rail"
    alerts:
      enabled: true
```

To connect a platform: set `auth_status: "connected"` and populate `account_id` / `profile_id`. Do not store tokens in this file — credentials belong in `data/credentials/` (mode 0600).

### Normalized summary contract

Every connector returns:

```json
{
  "ok": true,
  "provider": "meta",
  "module": "meta",
  "label": "Meta Ads",
  "status": {
    "auth_status": "connected",
    "data_fresh": true,
    "last_updated_at": "2026-06-29T19:35:31+00:00",
    "refresh_enabled": true,
    "refresh_interval_seconds": 300,
    "source": "live"
  },
  "summary": {},
  "alerts": []
}
```

**Required `auth_status` values:** `connected` | `disconnected` | `auth_required` | `api_error` | `data_stale`

When `auth_status` is not `connected`, the connector returns `auth_required` and null summary values. It never emits fake metrics.

### Connector modules

| Module | Provider key | Summary keys | Alert keys |
|---|---|---|---|
| `meta_ads.py` | `meta` | `spend`, `impressions`, `reach`, `cpm`, `ctr`, `link_clicks`, `cpc`, `landing_page_views`, `leads`, `cost_per_lead`, `initiated_checkouts`, `purchases`, `roas` | `cpl_high`, `roas_low`, `ctr_low`, `spend_no_leads`, `data_stale`, `api_error` |
| `instagram.py` | `instagram` | `followers`, `posts`, `reels`, `engagement_rate`, `profile_visits`, `recent_post_count` | — (scaffold) |
| `tiktok.py` | `tiktok` | `followers`, `videos`, `views`, `engagement_rate`, `profile_views`, `recent_video_count` | — (scaffold) |
| `website_monitor.py` | `website` | `views`, `sessions`, `health`, `availability`, `response_status`, `site_count`, `last_updated_at` | `site_down`, `site_partial` |
| `elena.py` | `elena` | `lead_count`, `booked_count`, `port_status`, `service_status`, `recent_activity`, `last_log_at` | `port_closed`, `service_down` |

**Meta Ads default compact order:** `spend` → `leads` → `cost_per_lead` → `ctr` → `roas`

**Instagram and TikTok** are scaffolds: they return `auth_required` and null metrics until `auth_status` is set to `connected` in `connectors.yaml`. No fake data is emitted.

**Website monitor** uses Alfred's artifact registry (`artifacts/websites/*/build.json`) to discover site URLs, then performs TCP reachability checks. `views` and `sessions` are `null` until an analytics connector is added.

**Elena connector** calls `elena_ops.py` surfaces — same as `alfred elena-health`. It is strictly read-only. No Elena mutation, no new capability.

---

## Ronin — Cybersecurity Runtime

Ronin = **Personal Integrity & Operational Monitoring System**.  
Protects workflow continuity, source integrity, operator awareness, and trusted execution environments.  
**The Operator decides. Ronin enforces. Ronin interprets. Ronin does not guess intent — it verifies trust mathematically.**

`alfred ronin` is the canonical interface. All subcommands route through `/usr/local/bin/ronin` or read the Ronin DB directly.

```bash
alfred ronin scan alfred                   # scan alfred root (agent alias) — then shows scan history
alfred ronin scan maya                     # scan maya root
alfred ronin scan /some/path              # scan arbitrary path (resolved to absolute)
alfred ronin scan --all-agents            # scan all agents from agents.yaml

alfred ronin approve <target> [--reason "..."]    # record intentional acceptance of a change or incident
alfred ronin quarantine <target> [--reason "..."] # flag as suspicious; preserve evidence, contain logically

alfred ronin status                        # posture dashboard (see below)
alfred ronin lockdown                      # engage lockdown mode
alfred ronin safe-mode                     # engage safe mode
alfred ronin resume                        # resume normal operations

alfred ronin rebuild-baseline             # rebuild the integrity baseline

alfred ronin monitor status               # daemon health: services, uptime, heartbeat, mode
alfred ronin monitor start                # start ronin.service + ronin-watchdog.service
alfred ronin monitor stop                 # stop both services
alfred ronin monitor restart              # restart both services
alfred ronin monitor dashboard            # full monitoring dashboard snapshot

alfred ronin timeline [agent_id] [--limit 20]
alfred ronin incidents [--limit 20]        # list with severity breakdown header
alfred ronin incident <incident_id>
alfred ronin logs [--lines 50]
```

**`alfred ronin scan` — how it works:**

`alfred ronin scan <target>` resolves the target to an absolute path (agent alias → configured path, or raw path → `os.path.abspath`), then delegates to `/usr/local/bin/ronin scan`. After the CLI exits, Alfred:
1. Writes a forensic record to `scan_history` with `source='cli'` (and `file_hash` if scanning a single file).
2. Queries `scan_history` and shows the result block.

**Data model — `source` field:**

| source    | meaning                                          |
|-----------|--------------------------------------------------|
| `monitor` | Recorded by the Ronin daemon during live monitoring (default) |
| `cli`     | Written by Alfred after a manual `alfred ronin scan` invocation |

The `source` column is added via `ALTER TABLE ... ADD COLUMN` on first use — backward-compatible with existing Ronin DBs. Monitor records retain `source='monitor'` via the column default.

**Example output — watched agent path:**
```
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
  ⚔ RONIN SCAN  ronin → /home/admin/ronin
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

[... Ronin CLI output ...]

──────────────────────────────────────────────────────
  SCAN HISTORY  /home/admin/ronin
    Records   : 1956  (files scanned)
    Last scan : 2026-05-28T10:00:00 [cli]
    Result    : SCANNED  trust=—  [—]
```

**Example output — ad hoc file scan:**
```
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
  ⚔ RONIN SCAN  /home/admin/alfred-v1/docs/schema.md
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

  Note: '/home/admin/alfred-v1/docs/schema.md' is not a named agent — scanning as raw path.
  Agents: alfred, ava, elena, maya, ronin

[... Ronin CLI output ...]

──────────────────────────────────────────────────────
  SCAN HISTORY  /home/admin/alfred-v1/docs/schema.md
    Records   : 1  (records)
    Last scan : 2026-05-28T10:01:00 [cli]
    Result    : SCANNED  trust=—  [—]
```

Unknown targets (not in `agents.yaml`) are scanned as raw paths, still receive a forensic record, and the agent note appears below the tactical header.

**`alfred ronin monitor` — daemon lifecycle and health:**

Ronin runs as two systemd services: `ronin.service` (monitor) and `ronin-watchdog.service`. The `monitor` subcommand gives Alfred control and visibility into daemon state.

```bash
alfred ronin monitor status     # services, uptime, heartbeat freshness, operating mode
alfred ronin monitor start      # start ronin.service + ronin-watchdog.service
alfred ronin monitor stop       # stop both services
alfred ronin monitor restart    # restart both services
alfred ronin monitor dashboard  # full snapshot: services + DB activity + posture
```

`start`, `stop`, `restart` invoke `systemctl` as the current user. System services (installed in `/etc/systemd/system/`) require root or sudoers access. If permission is denied, Alfred prints the required `sudo systemctl ...` command.

**Daemon supervision model (v1):**

| Property | Value |
|----------|-------|
| Type | `simple` (foreground process, no sd_notify) |
| Restart policy | `Restart=on-failure` |
| Health check | `systemctl is-active` + heartbeat file (if enabled) |
| Watchdog | Not yet active — see `docs/debugging/ronin-daemon.md` |

**Heartbeat:** `core/heartbeat.py` writes a unix timestamp to `/tmp/ronin_heartbeat` on each call. The daemon does not currently call it (dormant in v1). Alfred reads the file if present and classifies freshness: `FRESH` (<2 min), `STALE` (2–5 min), `DEAD` (>5 min), `not enabled` (file absent). See `docs/debugging/ronin-daemon.md` to activate.

**IPC model:** Alfred reads Ronin state through three local channels only: direct SQLite DB reads, the heartbeat file, and `systemctl` subprocess calls. No network or UNIX socket IPC. All calls have 3–15 second timeouts; if the daemon is unavailable, Alfred shows degraded state clearly.

**Reference service unit:** `deploy/ronin-daemon.service` in this repo is a hardened production unit with `NoNewPrivileges`, `ProtectSystem=strict`, `ProtectHome=yes`, and `ReadWritePaths` for the daemon's required paths. Install docs in `docs/debugging/ronin-daemon.md`.

**`alfred ronin approve` — operator acceptance:**

`approve` means: *"This change is intentional. Accept the current state and record the decision."*

Use it when a scan flags a change that you reviewed and authorized — a deployment, a deliberate config update, a file you personally edited. It does not alter Ronin's live monitoring; it creates an audit record the operator trusts.

Target auto-detection:
- `inc_XXX` prefix → incident workflow: status updated to `resolved` in Ronin DB; operator_actions record written
- any other value → path workflow: path must exist; file SHA256 and last scan trust captured; Ronin CLI `approve` attempted (best-effort); operator record written

```bash
alfred ronin approve /home/admin/alfred-v1/src/alfred/cli.py --reason "added quarantine parser"
alfred ronin approve inc_001 --reason "investigated, false positive"
```

Output shows: target path, file hash, last trust level from scan history, baseline sync status, and action ID with timestamp.

**`alfred ronin quarantine` — operator containment:**

`quarantine` means: *"This is suspicious. Flag it, contain it logically, and preserve the evidence."*

Use it when a scan reveals something you cannot explain — an unexpected binary, a modified config you did not touch, a file with unusual content. The decision is recorded; the file is not physically moved.

> **v1 note:** Physical file isolation is not performed. Quarantine is a logical flag — the record is written and the operator decides what to do next. The output states this explicitly.

Target auto-detection:
- `inc_XXX` prefix → incident workflow: status updated to `quarantined` in Ronin DB; operator_actions record written
- any other value → path workflow: path must exist; warns if already quarantined; record written

```bash
alfred ronin quarantine /tmp/ronin_uploads/freeze.py --reason "unexpected binary, not from deploy"
alfred ronin quarantine inc_002 --reason "actively malicious — isolate"
```

**Operator decisions storage (`operator_actions` table):**

All approve and quarantine decisions are written to `data/alfred.db` → `operator_actions`. This table is the authoritative record; it is not overwritten by Ronin daemon activity.

| Column | Meaning |
|--------|---------|
| `action` | `approve` or `quarantine` |
| `target` | file path or incident ID |
| `target_type` | `path` or `incident` |
| `file_hash` | SHA256 of the file at decision time |
| `trust_level` | last Ronin scan trust level for this path |
| `incident_id` | populated when target is an incident |
| `reason` | operator-supplied explanation |
| `baseline_synced` | `1` if Ronin CLI `approve` succeeded; `0` otherwise |
| `created_at` | UTC timestamp |

Operator decisions are visible in:
- `alfred ronin status` → "Operator decisions" summary (approved / quarantined counts + last action)
- `alfred ronin scan <target>` → scan history block shows any existing decisions for the path
- `alfred ronin incident <id>` → "Operator decisions" block at the end of the incident detail

**`alfred ronin status` scan activity section** shows a Monitor / CLI breakdown:
```
  Scan activity
    Total scans  : 1957
    Monitor      : 1955
    CLI          : 2
    DB events    : 847
    Last scan    : 2026-05-28T10:01:00 [cli]
    File         : /home/admin/alfred-v1/docs/schema.md
    Result       : SCANNED  trust=—  [—]
```

**`alfred ronin status` — posture dashboard:**

```
════════════════════════════════════════════════════════
  RONIN STATUS  //  Integrity & Operational Monitoring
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
    ✓ ronin.service                  [monitor]   port=5002  active
    ✓ ronin-watchdog.service         [watchdog]  port=—     active
    ✗ ronin-web.service              [web]       port=5003  inactive

  Daemon health
    Monitor uptime  : 7d 3h 12m
    Heartbeat       : not enabled

  Incidents
    Total      : 58
    Open high  : 34
    Open med   : 24
    Open total : 58
    Latest     : 2026-03-30T22:11  [HIGH]  file.scan | /tmp/ronin_uploads/freeze.py

  Scan activity
    Total scans  : 43025
    Monitor      : 43023
    CLI          : 2
    DB events    : 65
    Last scan    : 2026-03-30T15:11:29 [monitor]
    File         : /tmp/ronin_uploads/freeze.py
    Result       : ALLOW  trust=75  [MEDIUM]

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
- `ronin-watchdog.service` — filesystem watchdog daemon
- `ronin-web.service` — web dashboard (port 5003)
- CLI at `/usr/local/bin/ronin`
- DB at `/home/admin/ronin/db/ronin_history.db`
- Baseline at `/home/admin/ronin/security/ronin_baseline.json`

Actionable security upgrades go in tasks under `area=ronin`.

**`get_ronin_awareness()` — Batcave v2 awareness surface:**

`ronin_runtime.py` exports `get_ronin_awareness()`, which returns a normalized awareness dict for Batcave and HQ surfaces. Served at `/api/ronin-awareness` by `preview.py`. The Batcave compact security module polls this every 15 seconds.

Fields returned:

| Field | Meaning |
|---|---|
| `monitor_status` | `active` or `offline` — `ronin.service` systemctl state |
| `watchdog_status` | `active` or `offline` — `ronin-watchdog.service` state |
| `heartbeat_age_seconds` | Seconds since `/tmp/ronin_heartbeat` was written; `null` if not enabled |
| `last_scan_at` | ISO timestamp of the most recent `scan_history` record |
| `last_trust_level` | Trust level of the last scan |
| `incident_count` | Total incident count in Ronin DB |
| `high_severity_incident_count` | Open high-severity incidents |
| `quarantine_count` | Operator quarantine records in Alfred DB |
| `lockdown_state` | `true` if Ronin mode = lockdown |
| `safe_mode_state` | `true` if Ronin mode = safe-mode |
| `vault_freeze_state` | `true` if `data/vault_state.json` freeze flag is on |
| `watched_path_drift_count` | Reserved (always 0 in v1) |
| `posture_state` | `CLEAR` / `WATCH` / `ELEVATED` / `RED` — same ladder as `alfred ronin status` |
| `posture_reason` | Human-readable reason string |

This does not expose any new write authority. `get_ronin_awareness()` is a read-only aggregation function — it reads the same sources as `cmd_ronin_status()` but returns a JSON-serializable dict instead of rendering terminal output.

**Theme model — Gotham base vs Ronin tactical:**

Alfred uses a two-mode terminal theme system:

| Mode | Applied to | Visual identity |
|------|-----------|----------------|
| **Gotham base** | All Alfred surfaces: `hq`, `task-*`, `project-*`, `content-*`, `agent-*`, `ronin status` | Dark, vigilant, restrained — yellow/white/dim/red/cyan |
| **Ronin tactical** | `ronin scan`, `ronin incidents`, `ronin incident`, `ronin timeline` | Heavy red `━` bars, `⚔` blade mark in headers and on HIGH/CRITICAL rows |

Both modes respect `NO_COLOR` and non-TTY environments (colors and marks suppress cleanly to plain text). The Gotham base is the system identity; the tactical subtheme signals entry into a detail-level security screen.

---

## Notion / Content Pipeline

Manages the content pipeline through the Notion API.  
**Requires:** `pip install requests`  
**Env vars needed:** `NOTION_TOKEN`, `NOTION_DATABASE_ID` (or `NOTION_DATA_SOURCE_ID` as fallback)

Notion schema has **33 registered fields** in `notion/schema.py`. Core fields are live on create; production pipeline fields (Script, Animaker Scenes, Edit Plan, Shorts Variants) require the matching columns to be added in Notion first — run `alfred notion-doctor` to verify.

**Notes**

- **Title** is the canonical idea field. Every Notion content row requires a Title.
- **Series / Format** and **Priority** are Notion `select` properties. Values passed from
  the CLI (e.g. `"Hot Take"`, `"Review"`, `"Short Form"`, `"High"`, `"Medium"`, `"Low"`)
  must match the option names in your Notion database exactly. Run `alfred notion-doctor`
  to confirm field types and production readiness.
- **Content Type** is a Notion `multi_select` property — an episode can carry more than
  one type at once (e.g. `"Hot Take"` + `"YouTube Long"`), and Alfred/Hermes treat that
  plurality as first-class, not a string to join. Pass `--content-type "Hot Take,
  YouTube Long"` (comma-separated) on the CLI, or use the interactive multi-pick menu
  shown when the column has live options configured in Notion. Same option-name
  matching rule as Series / Format and Priority applies per value — each entry must
  match a configured option exactly; Alfred does not create new options on write.
  `alfred notion-doctor` reports if your database's Content Type column is still typed
  `select` instead of `multi_select`.
- **`--title`** is the canonical primary field for every Notion create command.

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
alfred notion-create [title] [--series X] [--priority X] [--platform X] [--slug X] [--status X]
                      [--content-type X] [--pillar-theme X] [--notes X] [--deadline X] [--source-link X]
                      [--teams X] [--players X] [--platforms X] [--target-audience X] [--duration-target X]
                      [--preset X] [--dry-run] [--open]
alfred notion-update <identifier> [--title X] [...same fields as notion-create except --platform]
alfred notion-list [--search X] [--high-priority] [--ready-to-script] [--published-this-week] [--limit 50]
alfred notion-publish <identifier> [--url X] [--platform X] [--date X]
alfred notion-platform-add <identifier> --platform <platform>    # [v1 — plan only, no Notion write]
alfred notion-doctor [--verbose]
alfred notion-platforms
alfred notion-create-from-preset [--preset <name>] [--title X] [--priority X]  # no flags = interactive wizard
```

**Interactive prompting:** `notion-create` and `notion-update` (and their
standalone `content-create`/`content-update` equivalents below) prompt
progressively for any field not passed as a flag — one field at a time,
blank to skip. Prompt labels match the real Notion column names (e.g.
"Series / Format", "Source Link"), not the internal field keys. Select and
status fields fetch their live configured options from Notion and show a
numbered menu; **Content Type** (`multi_select`) shows the same kind of
live-option menu but lets you pick more than one — enter comma-separated
numbers or names (e.g. `1,3`), blank keeps the current selection on update,
`-` clears it. Fields with no live options yet (zero options configured, or
a column that doesn't exist in your database) fall back to free text — for
Content Type that means comma-separated text split into multiple values —
and are silently dropped at write time if the column truly doesn't exist —
run `alfred notion-doctor` to see which optional columns are missing.
`notion-update` shows each field's current value as the prompt default;
Enter keeps it, `-` clears free-text fields. Explicit flags always skip
their own prompt and take precedence; `--content-type` stays a single
comma-separated string flag (e.g. `--content-type "Hot Take, YouTube Long"`)
rather than a repeatable flag, for backward compatibility.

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
content-create [title] [--series X] [--priority X] [--platform X] [--slug X] [--status X]
                [--content-type X] [--pillar-theme X] [--notes X] [--deadline X] [--source-link X]
                [--teams X] [--players X] [--platforms X] [--target-audience X] [--duration-target X]
                [--preset X] [--dry-run] [--open]
content-update <identifier> [...same fields as content-create except --platform]
content-list
content-publish <identifier>
content-platform-add <identifier>          # [v1 — plan only, no Notion write]
content-doctor
```

`content-create`/`content-update` are the same interactive handlers as
`alfred notion-create`/`alfred notion-update` above (two front doors, one
shared flag definition) — same progressive prompting, same live-option
menus, same flag set.

### Presets (from `data/config/hermes.yaml`)

| Preset | Content Type | Series / Format | Priority |
|--------|-------------|-----------------|----------|
| podcast-episode | Episode | Discussion | Medium |
| movie-review | Video | Review | Medium |
| tv-recap | Episode | Recap | Medium |
| hot-take | Video | Hot Take | High |
| music-video | Video | YouTube Longform | Medium |
| short-social | Short | YouTube Short | Medium |
| social-post | Post | Social Post | Medium |
| promo-asset | Promo | Promo Asset | Medium |
| story-episode | Episode | Story Episode | Medium |
| worldbuilding-note | Lore Page | Worldbuilding Note | Low |

Legacy aliases (`basketball`, `movies`, `tv`, `podcasts`, `short-form`) remain supported but prefer canonical names for new work.

```bash
alfred notion-create-from-preset --preset hot-take --title "LeBron's Legacy"
alfred notion-create-from-preset --preset movie-review --title "Dune 3 Review" --priority High
alfred notion-create-from-preset --preset short-social --title "Quick take on X" --platform TikTok
```

Running `alfred notion-create-from-preset` with no flags starts an interactive
wizard that prompts for preset, title, and the optional metadata fields
(Series / Format, Priority, Platform(s), Slug, Team(s), Player(s), Source
Link, Notes). It's identifier-free by design — there is no ID to pass either
way. Passing `--preset` or `--title` skips the wizard entirely and goes
straight to the flagged path above, so every documented flag combination
keeps working with zero prompts; fields you don't pass simply take the
preset's defaults, same as always.

**Series / Format and Priority are always choice-driven in the wizard, never
free text.** Per the option-name matching rule above, these prompts fetch the
live options actually configured on your Notion database and show a numbered
menu with the chosen preset's default pre-selected — press Enter to keep it.
If no live options are configured (or the column doesn't exist yet), the
wizard does **not** fall back to free text for these two fields; it leaves
them unset and lets `create_from_preset`'s own preset-default fallback apply
the preset's value, exactly as the flagged path already does. Every other
wizard field (Title, Notes, Slug, Team(s), Player(s), Source Link) stays free
text, since those are genuinely open Notion `rich_text` fields with no fixed
option set to match against.

Before writing, the wizard shows a compact confirmation screen — preset,
title, resolved series/priority (or the preset default that will apply), and
every other field you entered — and asks you to confirm. Answering no
cancels with no write and no dry-run preview. This confirmation only appears
in the no-flags wizard path; flagged/scripted invocations never block on a
prompt they didn't ask for.

All numbered-choice menus (Preset, Series / Format, Priority, and Content
Type's multi-pick) lay options out in 2-3 side-by-side columns when stdout
is a wide-enough real terminal, so a 16-preset list scans in a handful of
lines instead of a long scroll. Numbering always reads left-to-right then
wraps top-to-bottom, and never changes based on layout. Piped/redirected
output, narrow terminals, and labels too wide to fit two abreast all fall
back to the original one-per-line list automatically.

### Production pipeline fields (add to Notion to unlock)

These fields are registered in `schema.py`. Add each with the matching Notion
column type below, then confirm with `alfred notion-doctor` — it reports a
type mismatch (e.g. a `select` column the doctor expected as `select` but
that's actually configured as something else) rather than a silent failure.

| Notion column | Alfred key | Column type | Written by | Use |
|---------------|-----------|-------------|------------|-----|
| Preset | preset | **select** | `notion-create`/`notion-update` (interactive or `--preset`) | tracks which Hermes preset was used |
| Target Audience | target_audience | Text (`rich_text`) | Hermes | enrichment target |
| Duration Target | duration_target | Text (`rich_text`) | Hermes | e.g. "8-12 min" |
| Script | script | Text (`rich_text`) | Claude | full production script |
| Animaker Scenes | animaker_scenes | Text (`rich_text`) | Claude | scene breakdown for Animaker |
| Edit Plan | edit_plan | Text (`rich_text`) | Claude | Canva/layout edit notes |
| Shorts Variants | shorts_variants | Text (`rich_text`) | Claude | short-form hook/angle variants |

Preset is a `select`, not free text, for the same reason Series / Format and
Priority are: its prompt in `notion-create`/`notion-update` offers your
configured Hermes preset names (from `data/config/hermes.yaml`) as choices,
but Notion still enforces its own configured option set on write — create
matching options in Notion (e.g. `hot-take`, `movie-review`, ...) or the
write will fail. This "Preset" column is a separate, optional write-back
field recording which preset produced the row; it does not drive
`notion-create-from-preset`'s own preset-template logic, which always reads
`hermes.yaml` directly regardless of what (if anything) is configured in
Notion.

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

## Telegram Client Intake

A separate, public-facing Telegram bot for GetAssista client requests —
distinct trust boundary and credentials from the operator briefing bot above.
Full detail: `docs/debugging/telegram-client-pipeline.md`.

**Architecture boundary:**

| Role | Owner | Boundary |
|---|---|---|
| Identity authority | **SQLite** (`clients` table) | All `chat_id` ↔ `client_id` lookup/auth/routing. Never Notion, never on the bot's hot path. |
| Mirror only | **Notion Client DB** | Best-effort visibility copy via `notion/client_mirror.py`. No-ops cleanly if unconfigured; never blocks the bot. |
| Content state, mirror-only | **Notion content_pipeline DB** | The same DB Alfred's own content presets write to. Holds `Delivery Status`/`Dropbox Link`/`Client ID`/`Alfred Task ID` (`notion/delivery.py`). Never the identity/auth path. |
| Execution | **Alfred tasks** | Every request becomes (or updates, via dedup) a task tagged `client:<id>`, `telegram`, `request:<type>`, with `source_channel="telegram"`. `notion_content_page_id` correlates a "content" request's task to its Notion row. |

**Setup:** `export TELEGRAM_INTAKE_BOT_TOKEN=...` (separate from the briefing
bot's `TELEGRAM_BOT_TOKEN`), then `alfred telegram-intake-run`. Optional Notion
client mirror needs `NOTION_TOKEN` + `NOTION_CLIENT_DB_ID` — without them,
`alfred notion-client-sync` prints an explicit no-op message and exits cleanly.
Content-row correlation/delivery needs `NOTION_TOKEN` + `NOTION_DATABASE_ID`
(the existing content_pipeline DB) — without them, content requests still
create a task, just with no correlated Notion row, and `task-deliver` reports
it has nothing to deliver against.

`alfred telegram setup|check|run` (see Command Reference above) wraps this
same setup/readiness/run surface and extends it to other Telegram-facing
agents (`briefing`, `alfred`) without changing intake's bot flow.

**Boundary (Phase 1 + Phase 2, both live):** identity, polling
restart-safety, all five request-type flows, `/link` recovery, task dedup,
content-row correlation, `alfred task-deliver` (gated — no partial completion
on a failed Notion write), `notify_client`, and revision re-entry matched
against the client's own delivered work. **Phase 3 (not implemented, do not
assume live):** Dropbox API automation (the operator still pastes in a
manually-created link), automated `In Progress`/`Finished` transitions, and
any broader Hermes/website-intake automation.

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

**Batcave preview API endpoints** (`alfred website-preview batcave` / `alfred vault open`):

| Endpoint | Purpose |
|---|---|
| `GET /api/vault-state` | Batcave shadow/freeze state from `data/vault_state.json` |
| `GET /api/maya-summary` | Maya lead summary (total/called/uncalled + config context) |
| `GET /api/connectors/meta-ads` | Meta Ads normalized summary contract |
| `GET /api/connectors/instagram` | Instagram normalized summary contract |
| `GET /api/connectors/tiktok` | TikTok normalized summary contract |
| `GET /api/connectors/website` | Website/store reachability summary |
| `GET /api/connectors/elena` | Elena read-only visibility summary |
| `GET /api/ronin-awareness` | Ronin v2 awareness fields (posture, incidents, heartbeat, lock states) |
| `GET /api/auth/status` | Batcave PIN auth state (require_pin, locked, attempts_remaining, training_mode) |
| `GET /api/batcave/health` | Workspace health: launcher_ok, training_mode, pin states, sessions_active |
| `GET /api/terminals` | List live terminal sessions |
| `POST /api/terminals/create` | Create new PTY session; returns session_id and name |
| `POST /api/terminals/<id>/rename` | Rename a terminal tab |
| `POST /api/terminals/<id>/kill` | Kill a PTY session |
| `GET /api/capture/note-types` | All 30 note type routing entries from `batcave-note-routing.yaml` |
| `GET /api/capture/templates` | All capture templates from `batcave-capture-templates.yaml` |
| `GET /api/capture/drafts` | In-progress capture drafts from `data/batcave_drafts.json` |
| `POST /api/capture/notes/save` | Write a structured note to Obsidian or fallback path |
| `POST /api/capture/drafts` | Upsert a draft (note_type, raw_text, frontmatter_fields, sections) |
| `DELETE /api/capture/drafts/<id>` | Delete a draft |
| `GET /api/clients/categories` | Client categories, tiers, and types from `batcave-client-categories.yaml` |
| `GET /api/clients/lanes` | Industry lane definitions from `batcave-lanes.yaml` |
| `GET /api/portfolio/lanes` | Operator portfolio lanes from `batcave-lanes.yaml` |
| `GET /api/hq/summary` | Homepage DB summary: open_tasks, blocked_tasks, active_projects, content_backlog |
| `GET /api/lanes/<slug>/summary` | Per-lane DB counts filtered by alfred_area |
| `GET /api/lanes/<slug>/tasks` | Last 10 open tasks for a portfolio lane |

All connector endpoints read `data/config/connectors.yaml` via `src/alfred/connectors/base.py` on each request. Auth tokens and refresh logic never live in front-end code — `connectors.yaml` is the Alfred-side source of truth.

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

## Batcave Operator Workspace

Batcave is a locally-served SPA (Jinja2 → static HTML) that runs as the operator's interactive command surface. It is launched via `alfred vault open` and served by `src/alfred/websites/preview.py` on `localhost:8000` (or configured port).

### Launcher

`bin/batcave-alfred-terminal` is the PTY launcher script. It:
- Activates the venv and exports `ALFRED_REPO_ROOT` + `PATH`
- If called with `--shell`: execs an interactive bash session
- If called with args: execs `alfred <args>`
- Default (no args): execs interactive bash with venv on PATH

The launcher path is configured in `data/config/batcave.yaml` under `batcave.terminal.launcher`. If the file is missing or not executable, the terminal falls back to `/bin/bash --login`. The `GET /api/batcave/health` endpoint reports `launcher_ok: false` and a health banner appears in the UI.

### Config files (all in `data/config/`, gitignored)

| File | Purpose |
|---|---|
| `batcave.yaml` | Primary workspace config (terminal, capture, clients, workspace) |
| `batcave-note-routing.yaml` | 30 note type routing entries: destination folder, frontmatter schema, required/optional sections, alfred_action |
| `batcave-capture-templates.yaml` | Capture template registry: 30 templates keyed to note_types with kind, cmd_template, fields, wired |
| `batcave-client-categories.yaml` | Client categories, tiers, and client_types |
| `batcave-lanes.yaml` | Industry lane definitions (16) + portfolio lane registry (6) |

Runtime files (gitignored, created lazily):
- `data/batcave_auth.json` — attempt count, lockout state, last unlock timestamps
- `data/batcave_drafts.json` — in-progress capture drafts

### PIN gate (dual-PIN contract)

Two independent PINs:
- **Session PIN** (`session_pin_hash` in `batcave.yaml`) — cleared by training mode enable
- **Operator fallback PIN** (`operator_fallback_pin_hash`) — survives training mode

Both are stored as sha256 hex hashes. Runtime state (attempt count, lockout) lives in `data/batcave_auth.json`, separate from `data/vault_state.json`.

`alfred batcave` subcommands:
```bash
alfred batcave setup-pin [--pin PIN]       # Set operator fallback PIN
alfred batcave set-session-pin [--pin PIN] # Set session PIN + disable training mode
alfred batcave clear-pin                   # Clear both PIN hashes
alfred batcave training-mode enable        # Enable training mode (clears session PIN)
alfred batcave training-mode disable       # Disable training mode
alfred batcave status                      # Print auth state summary
```

### Multi-session terminal

Each terminal tab gets its own PTY process (`pty.fork()`) and WebSocket at `/ws/terminal/<session_id>`. Sessions are managed by `src/alfred/websites/terminal_sessions.py` (`TerminalSessionManager`).

- Max 8 concurrent sessions (configurable)
- Reattach semantics: if a WS disconnects but the PTY process is alive, a new WS reconnects to the same fd (bash history survives)
- Tab controls: `+` (new tab), `⬜` (cycle size: compact / medium / wide / full)
- Size variants applied as class on `#terminal` section element
- `kill()`: SIGTERM → 0.3s wait → SIGKILL → close fd

### Capture section-aware editor

The Capture module supports two modes:

**Quick capture** (default, note type = empty): single textarea + original route buttons.

**Structured note** (note type selected): renders required sections as collapsible text blocks + frontmatter field row from the routing schema. Actions: Save Note (POST to API → Obsidian or fallback path), To Terminal (section text → active WS), Run Alfred (alfred-kind wired templates only → prefills terminal), Save Draft.

Note routing resolution:
1. `_load_note_routing()` reads `batcave-note-routing.yaml`
2. `_resolve_note_destination()` builds path under `capture.obsidian_root` (or `capture.output_root` if Obsidian root unset)
3. `_render_note_markdown()` produces YAML frontmatter block + H2 section headers

### Template registry and alfred adapters

`batcave-capture-templates.yaml` entries:
```yaml
slug: scan-alfred
note_type: scan_alfred
kind: alfred           # alfred | ops | hermes | outreach | reference | learning | manual
cmd_template: "alfred ronin scan alfred"
fields:
  - key: target
    alfred_flag: "--target"
    required: false
wired: true            # false until verified end-to-end; manual-kind never wired
```

`buildCommand(template, fieldValues)` assembles the CLI string and prefills the terminal (does not auto-execute). `wired: true` is set per-template after individual verification. Current wired templates: `scan_alfred`, `notion_preset_entry`, `maya_session`, `elena_visibility`.

### Client/lane registries

- **Client categories/tiers/types** (`batcave-client-categories.yaml`): read-only via `GET /api/clients/categories`. Used for note frontmatter and Capture editor selects. Not Alfred areas — tags are authoritative.
- **Industry lanes** (`batcave-lanes.yaml` → `lanes[]`): 16 lanes describing typical client types, content profiles, outreach templates, and reporting style.
- **Portfolio lanes** (`batcave-lanes.yaml` → `portfolio_lanes[]`): 6 operator ventures (personal-brand, getassista, youtube-engine, office-supply-store, cybersecurity-brand, research). Each has `alfred_area` for DB filtering and `terminal_presets` for Lane View quick-launch chips.

### All Profit homepage (default landing)

Batcave opens to the All Profit homepage (`#home`) by default. JS hash routing (`switchPage(page, slug)`) switches between `#page-home` and `#page-lane` without reload; `main.command-floor` and `aside.right-rail` are hidden while either page is active.

**Summary strip** (`#ap-summary-strip`): Five stat tiles sourced from `GET /api/hq/summary`:
- Open Tasks, Blocked (tag-derived — never `status='blocked'`), Projects (active), Content (non-published `content_tasks`)
- Ronin tile: `GET /api/vault-state` first → `freeze_on=true` shows "FROZEN" (highest priority); `shadow_on=true` shows "◌"; otherwise `GET /api/ronin-awareness` → `posture_level`; on failure → "unavail"

**Lane grid** (`#ap-lane-grid`): Populated from `GET /api/portfolio/lanes`. Each card shows lane name, type badge, Ronin badge (if `ronin_installed: true`), purpose, and per-lane stat counts (`—` if DB unavailable). "Enter Lane →" calls `switchPage('lane', slug)`.

**Filters**: scope (all / personal / all-profit / getassista), type (service / store / media / cybersecurity / research), view toggle (grid / list).

### Lane View

`#page-lane` loads when `switchPage('lane', slug)` is called or `location.hash` matches `#lane/<slug>`. `loadLaneView(slug)` populates modules from lane config + live API data.

| Module | Source |
|---|---|
| Identity (name, purpose, owner) | `portfolio_lanes` YAML entry |
| Operations (task counts + task list) | `GET /api/lanes/<slug>/summary` + `GET /api/lanes/<slug>/tasks` |
| Content counts | `GET /api/lanes/<slug>/summary` → `content_ideas` (global, `content_tasks` has no `area` column) |
| Terminal chip row | `lane.terminal_presets[]` from YAML; chips call `sendToTerminal(cmd, false)` |
| Protection module | `GET /api/ronin-awareness` (awareness only, not control); `GET /api/vault-state` freeze/shadow override |
| Platform strips | Static links/labels from YAML `platforms[]`; no live metrics until real integrations exist |

**Protection rules in Lane View**:
- `ronin_installed: true` → fetch `/api/ronin-awareness`; failure → "Ronin awareness unavailable" (not stale state)
- `ronin_installed: false` → "Ronin not configured for this lane"
- `freeze_on: true` from vault-state → overlay "FROZEN", suppress posture display
- `shadow_on: true` → blur protection detail

### Alfred DB sourcing rules (enforced in `preview.py`)

| Fact | Rule |
|---|---|
| Task status values | `open` \| `done` only |
| `blocked`, `delegated` | Display tags in `tasks.tags` (comma-separated); query: `(',' \|\| COALESCE(tags,'') \|\| ',') LIKE '%,blocked,%'` |
| Content table | `content_tasks` — not `content` |
| Content statuses | `idea \| scripted \| filmed \| edited \| scheduled \| published` |
| `content_tasks` area column | Does not exist — global counts only |
| `is_deleted` filter | Required on every query (`AND is_deleted=0`) |
| DB unavailable response | `"db_available": false`; UI shows `—`, not `0` |
| Notion / SQLite sync | None — `content_tasks` and Notion content are independent |

### Recovery sequence

If Batcave is broken or the terminal won't connect:
1. `alfred batcave status` — check auth state and whether training mode is set
2. `alfred vault health` — check vault dependency health
3. `GET /api/batcave/health` — check launcher_ok, sessions_active
4. If launcher missing: check `bin/batcave-alfred-terminal` exists and is executable
5. If PIN locked: `alfred batcave clear-pin` to reset (or wait for lockout_seconds)
6. If training mode stuck: `alfred batcave training-mode disable`

---

## Unity (design vs persuasion)

In Alfred website and brand work, `unity` has two valid but different meanings. Operators and prompts must keep them separate.

### 1. Design unity
Design unity means the artifact feels like one coherent system.
This includes consistency and harmony across:
- typography
- spacing
- color
- composition
- component patterns
- iconography
- motion and interaction behavior

Use this meaning when judging whether a website, prompt surface, app UI, or brand system feels cohesive rather than patched together.

Questions for design unity:
- Does the work feel like one system when scanned quickly?
- Do pages and sections share a clear visual language?
- Are layout, type, color, and component choices working together rather than competing?
- Is variety controlled inside a stable system?

### 2. Persuasion unity
Persuasion unity means shared identity between the business and the audience.
This includes:
- real community alignment
- shared mission
- founder/operator identity
- audience role identity
- geography or local belonging
- genuine "we" framing that clarifies fit

Use this meaning when judging copy, positioning, trust strategy, and persuasion tactics.

Questions for persuasion unity:
- Is the shared identity real and relevant?
- Does it clarify who the offer is for?
- Is it supporting trust and fit rather than replacing proof?
- Would the message still hold up if the identity language were removed?

### Guardrail
Persuasion unity must never be used as a substitute for:
- credible proof
- real authority
- clear offer definition
- honest positioning
- actual product or service quality

If a prompt, brief, or review uses the word `unity` ambiguously, split it explicitly into `design unity` and `persuasion unity` or ask the operator which meaning is intended.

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

## Vault Export

Alfred mirrors its vault folder structure to a configurable external destination (Dropbox, ChromeOS mount, or any writable path). The local repo (`~/alfred-v1`) is always source of truth; the export root is where Obsidian or another app reads it.

### Export path configuration

The export root lives in `data/config/export.yaml` under `vault.root`. Update it once; Alfred reads it at export time — no restart required.

Supported destination patterns:
- `/mnt/Chromeos/MyFiles/<dir>` — ChromeOS Downloads mount
- `/home/<user>/Dropbox/<dir>` — Dropbox local folder
- Any absolute path with write permission

**Do not hardcode a machine-specific path permanently.** Update `export.yaml` when your storage target changes.

### Vault commands

```bash
# Export / config (flat commands)
alfred vault-config-show                              # show current export root and folder list
alfred vault-config-set /mnt/Chromeos/MyFiles/vault  # set a new export root
alfred vault-export                                   # create/update all vault folders at export root
alfred vault-export --dry-run                         # preview what would be created
alfred vault-seed                                     # copy note templates into vault export root
alfred vault-seed --dry-run                           # preview what templates would be seeded
alfred vault-seed --config /path/to/export.yaml       # use alternate config file

# Batcave surface (grouped commands)
alfred vault open                                     # launch Batcave local website surface
alfred vault close                                    # stop managed Batcave local website surface
alfred vault status                                   # report vault and Batcave operational state
alfred vault health                                   # report vault and Batcave dependency health
```

`vault open` launches `alfred website-preview batcave` as a background process and saves the PID. `vault close` kills it. Both report the resulting state. `vault health` returns a `OK / DEGRADED / BROKEN` verdict with per-check results.

### Ronin vault protection commands

Ronin owns Batcave-scoped integrity, containment posture, and execution protection. These commands live under `alfred ronin vault`:

```bash
alfred ronin vault shadow                             # apply Batcave privacy mode (reduce sensitive UI)
alfred ronin vault unshadow                           # restore normal Batcave UI
alfred ronin vault freeze                             # apply Batcave execution brake
alfred ronin vault unfreeze                           # restore normal Batcave execution
alfred ronin vault status                             # report Batcave protection state
```

**Freeze** blocks high-risk execution paths reachable from Batcave: command chips, terminal dispatch, API buttons, Maya action dispatch, and automation triggers. Status/health/unfreeze remain allowed while frozen. Freeze is a Batcave execution brake only — it does not claim system-wide protection.

**Shadow** suppresses sensitive visible information in the Batcave UI without destroying session state.

Both states persist in `data/vault_state.json` until explicitly lifted via `unshadow` or `unfreeze`.

### Ronin watched-path policy for Batcave

Ronin should watch Batcave-facing and execution-relevant surfaces with the following priority:

| Priority | Path type | Examples |
|---|---|---|
| Critical | Executable and command-entry surfaces | `src/alfred/cli.py`, `src/alfred/vault.py`, Ronin runtime entry |
| High | Batcave launch, preview, and terminal bridge surfaces | `artifacts/websites/batcave/public/`, `src/alfred/websites/preview.py` |
| High | Maya visibility/action bridge surfaces | `src/alfred/maya_ops.py`, `/home/admin/agents/maya_agent1.0/data/leads.json` |
| Medium | Vault templates and config surfaces | `data/vault-templates/`, `data/config/export.yaml`, `data/vault_state.json` |
| Medium | UI assets controlling shadow/freeze display | Batcave `index.html` JS/CSS freeze/shadow blocks |
| Lower | Passive note content | Seeded vault note files |

### Ronin web-surface awareness scope

Ronin is extended to provide **Batcave web-surface awareness** and protection-state visibility where implemented. This means:
- Local Batcave URL reachability (`alfred vault health` checks this)
- Batcave process liveness (via managed PID in `data/vault_state.json`)
- Freeze/shadow state surfaced in `alfred ronin vault status`

**Do not describe this as generic HTTP/HTTPS protection or network IDS/IPS.** Ronin's web-surface scope is the Batcave local preview surface only.

### Vault folder structure (canonical — do not change)

```
00-HQ/
01-Projects/
02-Tasks-Mirror/
03-Memory/
04-Hermes/
05-Ronin/
06-Content/
07-Websites-Shopify/
08-Agents/
09-Briefings/
90-Templates/
99-Inbox/
```

### Multi-platform monitoring layout

Use Alfred's existing area/tags model — do not create a parallel platform database:

- `area` for primary operational classification (e.g. `ops`, `content`, `instagram`)
- `tags` for cross-cutting differentiation (e.g. `platform:youtube`, `client:slug`, `type:monitoring`)
- Optional vault frontmatter fields: `platform`, `platforms`, `profile_type`, `profile_name`, `client_slug`, `source_type`, `source_url`, `monitored_entity`, `monitored_views`, `website_slug`, `store_slug`

Recommended file placement:
- Platform dashboards → `00-HQ/`, `06-Content/platforms/`, `07-Websites-Shopify/`
- Profile/client notes → `03-Memory/clients/`, `01-Projects/` (when tied to active work)
- Website/store monitoring → `07-Websites-Shopify/websites/`, `07-Websites-Shopify/shopify/`
- Cross-platform summaries → `00-HQ/`, `09-Briefings/`, `04-Hermes/workflows/`

---

## Brain Layer

The vault/brain layer is Alfred's context, reference, and session-resumption layer — backed by Obsidian and the vault export surface. It does not replace projects, tasks, or content records in SQLite. Execution truth stays in Alfred's database; the vault layer is for notes, context, and handoff.

Full spec: `docs/brain-spec.md`

### Note classes

| Class | Canonical folder | Purpose |
|---|---|---|
| `daily` | `00-HQ/daily/` | Daily HQ log and context |
| `handoff` | `04-Hermes/` | Cross-session handoff note |
| `project-context` | `01-Projects/` | Project context and rationale |
| `prompt` | `03-Memory/prompts/` | Reusable prompt templates |
| `memory-anchor` | `03-Memory/anchors/` | Anchors to external sources |
| `system-note` | `00-HQ/` | Operational checklists and standing reference docs |

### Frontmatter minimum

All brain-layer notes require:

```yaml
area: <hq|projects|memory|hermes|ronin|content>
note_class: <daily|handoff|project-context|prompt|memory-anchor|system-note>
updated: YYYY-MM-DD
```

`area` uses the same single-slug values as Alfred's area system. `note_class` is vault-only — it is never added to any SQLite table or CLI flag.

### Handoff protocol

Handoff notes live in `04-Hermes/` with pattern `YYYY-MM-DD-handoff.md`. They capture cross-session context for the operator or Hermes. Required body sections: **Context**, **Active Threads**, **Next Actions**. Reference Alfred task IDs in `tasks_referenced` frontmatter. Alfred does not auto-create handoff notes — operator or Claude creates them from the template at `data/vault-templates/04-Hermes/handoff.md`.

### Prompt library vs prompt_runs

| Surface | Role |
|---|---|
| `prompt_runs` SQLite table (`src/alfred/prompts.py`) | Execution history — records what was run, when, with what output |
| `03-Memory/prompts/` vault notes | Reusable prompt templates organized by category |

Do not conflate these in code or docs.

### Hermes reading contract

Hermes reads `04-Hermes/` only. A note is Hermes-scannable when it has `area: hermes`, `note_class: handoff`, and `status: active`. Hermes does not write back to vault files in v1 and does not own task or project state.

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
| `data/config/export.yaml` | Vault export root, Batcave/Maya/terminal/Ronin config | `alfred vault-config-set <path>` or edit directly |
| `data/config/connectors.yaml` | Platform connector config — auth_status, refresh intervals, account IDs for 5 providers | Edit directly; Alfred reads on every API call |
| `data/vault_state.json` | Batcave runtime state (PID, open/close timestamps, shadow/freeze flags) | Auto-managed by `vault open/close` and `ronin vault *` |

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
