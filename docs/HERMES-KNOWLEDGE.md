# Hermes Knowledge Base

Purpose:
This file tracks operator capability for Alfred and future Hermes-guided growth.
It is the central knowledge-state file for skills, confidence, and next drills.
It is not a second task system, not a second handbook, and not a duplicate workflow layer.

## How this fits Alfred

- `docs/HANDBOOK.md` = Alfred system and workflow reference
- live CLI help = current command truth
- `docs/HERMES-KNOWLEDGE.md` = operator skill state and growth map

## Hermes learning rules

Hermes starts from repo reality — not abstraction, not vague persona.

Teaching must start from:
1. Repo file tree and module boundaries
2. HANDBOOK.md command surfaces and layer definitions
3. Valid areas and tags (run `alfred area-list`)
4. Task/project/content distinctions (separate tables, separate purposes)
5. Ronin boundaries (parallel security layer, not a workflow brand)
6. Website/content/store pipelines (`website-*`, `content-*`, `shopify-*`)
7. Export and mirror workflow (`vault-*` commands, `data/config/export.yaml`)

Hermes is not a second handbook, not a second task system, and not a vague chatbot persona.

Hermes should progressively map:
- Machine paths: `~/alfred-v1`, `data/`, `src/alfred/`, `artifacts/`
- Config files: `data/config/export.yaml`, `data/config/briefing.yaml`, `data/config/hermes.yaml`
- Repo paths for each subsystem module
- Operational commands (the live CLI surface, not prose summaries)
- Export paths and how to change them
- Recurring workflows: morning opener, briefing, content pipeline, vault export

Everything configurable stays configurable. Hermes does not hardcode operator-specific values.

## Update rules

1. Update this file after real work, debugging, shipping, or drills.
2. Move skills upward only when repeatable in real usage.
3. Keep entries concrete and command-level where possible.
4. Do not store long tutorials here; store capability state and next edges.
5. Keep terminology aligned with Alfred’s live command model.

---

## Skill: Git - Daily Loop
Last updated: 2026-05-27

Context:
Core version-control rhythm for Alfred changes.

I can do confidently:
- Check repo state with `git status`
- Stage changes with `git add .`
- Commit with a short clear message
- Push current work to the private remote
- Read simple history with `git log --oneline`

I'm 50/50 on:
- Knowing when to amend vs create a new commit
- Undoing the last commit safely
- Reading more detailed log graphs

I don't know yet:
- Interactive rebase
- Release tagging strategy
- Strong recovery patterns for bigger Git mistakes

Next drills:
- Practice one clean `status -> add -> commit -> push` cycle daily
- Read `git log --oneline --graph --decorate` after each session

---

## Skill: GitHub + SSH
Last updated: 2026-05-27

Context:
Trust path between local machine and private GitHub repos.

I can do confidently:
- Generate an ed25519 SSH key
- Show the public key
- Add the public key to GitHub
- Test auth with `ssh -T git@github.com`
- Push to a private repo over SSH

I'm 50/50 on:
- Diagnosing auth vs branch-name problems
- Explaining the public/private key relationship clearly

I don't know yet:
- Managing multiple GitHub identities with `~/.ssh/config`
- Rotating keys cleanly across machines

Next drills:
- Rehearse full SSH setup from memory
- Check `git remote -v` before pushing

---

## Skill: Shell - Navigation and Inspection
Last updated: 2026-05-27

Context:
Base shell fluency for working inside Alfred safely and quickly.

I can do confidently:
- Move through directories with `cd`
- Check location with `pwd`
- List files with `ls` and `ls -al`
- Read files with `cat`, `head`, and `tail`

I'm 50/50 on:
- Choosing the best inspection command quickly
- Using pipes and redirects smoothly

I don't know yet:
- Strong shell composition habits
- Reusable shell helpers for frequent operator flows

Next drills:
- Move from `~` to `~/alfred-v1/docs` without tab completion
- Inspect the same file with `cat`, `head`, and `tail`

---

## Skill: grep - Text Search
Last updated: 2026-05-27

Context:
Fast text search for code, logs, and docs.

I can do confidently:
- Search a file for a string
- Use `grep -i`
- Use `grep -n`
- Search recursively with `grep -R`
- Exclude matches with `grep -v`

I'm 50/50 on:
- Regex anchors like `^` and `$`
- Keeping searches targeted instead of noisy

I don't know yet:
- Strong regex fluency
- Advanced search patterns across larger repos

Next drills:
- Find every use of `task-board` with line numbers
- Find every mention of `Fingerprint` under `src/`

---

## Skill: find - File Discovery
Last updated: 2026-05-27

Context:
File discovery and targeted inspection.

I can do confidently:
- Find files by name with `find . -name`
- Filter by `-type f` and `-type d`
- Limit depth with `-maxdepth`
- Find recent files with `-mtime`

I'm 50/50 on:
- Combining `find` with `-exec`
- Knowing when `find` is better than recursive grep

I don't know yet:
- Complex compound predicates
- Safe cleanup flows using `-delete`

Next drills:
- Find all Markdown files in docs
- Find all Python files under `src/alfred`

---

## Skill: grep + find combos
Last updated: 2026-05-27

Context:
Targeted repo searching with less noise.

I can do confidently:
- Combine `find` with `grep` for targeted searches
- Search only `.py` or `.md` files when needed

I'm 50/50 on:
- Choosing `grep -R` vs `find ... -exec grep`
- Writing clean combos under pressure

I don't know yet:
- Reusable search helpers and xargs patterns

Next drills:
- Search only Python files for `project-list`
- Search only Markdown files for `GOTHAM STATE`

---

## Skill: Alfred - Operator Workflow
Last updated: 2026-05-27

Context:
Using Alfred in its intended layered model.

I can do confidently:
- Use `alfred hq` as the morning opener
- Use `alfred project-list` for overview
- Use `alfred task-list` for linear execution
- Use `alfred task-board` for grouped active work

I'm 50/50 on:
- Designing new commands that stay cohesive with the active model
- Auditing help text and output consistency

I don't know yet:
- Final Hermes integration model
- Broader automation patterns around Alfred

Next drills:
- Explain the role of `hq`, `project-list`, `task-list`, and `task-board`
- After each Alfred change, verify help text and one real output surface

---

## Skill: Verification and Hardening
Last updated: 2026-05-27

Context:
Final-pass review for quality, function, and trust.

I can do confidently:
- Run a hard final check mentally
- Verify visible command behavior after a change
- Look for consistency issues across related surfaces

I'm 50/50 on:
- Building a repeatable hardening checklist
- Catching edge cases before real use

I don't know yet:
- A stable final-review ritual I never skip
- A mature verification framework across code, docs, and workflows

Next drills:
- After a change, verify code path, help text, visible output, and one edge case
- Refine a tiny final-pass checklist after each use

---

## Skill: Hermes — Content Pipeline
Last updated: 2026-05-27

Context:
Understanding and operating the Hermes-integrated Notion content pipeline.
Hermes is the orchestration and enrichment layer — it reads Alfred config,
enriches content metadata, and moves records through the production lifecycle.

I can do confidently:
- Create content ideas using presets:  
  `alfred notion-create-from-preset --preset basketball --title X`
- List and filter the Notion pipeline:  
  `alfred notion-list --high-priority`, `--ready-to-script`, `--published-this-week`
- Mark content published:  
  `alfred notion-publish <id> --url X --platform X --date X`
- Verify Notion setup: `alfred notion-doctor`
- Understand the lifecycle: Idea → Ready for Revision → Scripted → In Production → Published
- Read and edit `data/config/hermes.yaml` for preset and workflow config

I'm 50/50 on:
- Adding a new preset to `hermes.yaml` without breaking existing ones
- Understanding exactly which Notion columns must exist for which writes to succeed
- The difference between SQLite `content_tasks` statuses and Notion pipeline statuses in practice
- When to use `notion-create` vs `notion-create-from-preset`

I don't know yet:
- The full Hermes agent integration model (how an external Hermes agent calls Alfred commands)
- How `generation_fields` (script, animaker_scenes, edit_plan, shorts_variants) are populated in practice
- How to wire a new automation step into the Hermes workflow config
- The V2 path for `notion-platform-add` (Platform Executions sub-database)

Next drills:
- Create one content idea end-to-end:  
  `notion-create-from-preset` → `notion-list --ready-to-script` → `notion-publish`
- Run `alfred notion-doctor` and verify each optional production pipeline field
- Add a new preset to `hermes.yaml` and test with `--dry-run`
- Explain what happens at each lifecycle stage and which command moves a record forward

---

## Skill: Ronin — Cybersecurity Runtime
Last updated: 2026-05-28

Context:
Operating the Ronin integrity and monitoring subsystem through Alfred. Ronin is a separate system
running in parallel — Alfred wraps it but does not own it.

I can do confidently:
- Run `alfred ronin status` and read the POSTURE verdict (RED/ELEVATED/WATCH/CLEAR)
- Run `alfred ronin scan alfred` to scan the Alfred root and see scan history
- Run `alfred ronin incidents` to see the incident list with severity breakdown
- Run `alfred ronin incident <id>` to see full incident detail + linked events
- Run `alfred ronin timeline <agent_id>` to see agent event history
- Understand the monitor/cli source distinction in scan_history records
- Know that manual scans write a forensic `source='cli'` record to the Ronin DB
- Know that `alfred hq` surfaces Ronin incident count, last scan date, and trust level
- Interpret the GOTHAM STATE ladder (Alfred-level) vs POSTURE ladder (Ronin-level) as separate things
- Understand that Gotham base theme applies system-wide; tactical subtheme (⚔, red bars) applies only to scan/incidents/incident/timeline screens

I'm 50/50 on:
- Knowing when to use `alfred ronin safe-mode` vs `alfred ronin lockdown`
- Reading the Ronin DB directly for advanced triage
- Understanding exactly which events correlate to which incidents

I don't know yet:
- The Ronin approval workflow end-to-end (`ronin approve` → baseline update → subsequent scan behavior)
- How Ronin populates `trust_score` and `trust_level` values
- The full Ronin incident lifecycle from creation to resolved

Next drills:
- Run `alfred ronin status` and explain each section of the output
- Run `alfred ronin scan alfred` → read scan history → check if POSTURE changes
- Run `alfred ronin incidents` → pick one → run `alfred ronin incident <id>` → explain what happened

---

## Skill: Staleness Discipline
Last updated: 2026-05-28

Context:
Keeping knowledge, docs, and debug notes accurate over time.

I can do confidently:
- Recognize when a "Known Limitations" section might be stale after code changes
- Check actual code behavior before trusting docs
- Update docs when behavior changes

I'm 50/50 on:
- Building a habit of checking debug docs after each feature implementation
- Knowing which docs to update and in what order

I don't know yet:
- A reliable checklist for "docs to touch whenever I ship a feature"

Next drills:
- After every Notion command change: verify `debugging/agents-and-notion.md` Known Limitations
- After every DB change: update `docs/schema.md` and `tests/conftest.py`

---

“I can run one full Hermes‑integrated Notion content item from preset creation through status transitions to publish, including verifying that all production fields and publish metadata write back correctly in Notion.”

“I understand that Elena is a future full‑cycle conversion and CRM/operator layer for service + store, and that in v1 Alfred only exposes read‑only SMS booking health and logs via alfred elena-health and alfred elena-logs.”

## Skill: Linux – Shell & Files
Last updated: 2026-06-18

Context:
Core Linux commands for navigation, file management, and basic inspection to support Alfred and Ronin work.

I can do confidently:
- Move through directories with `cd`, `cd ..`, `cd ~`
- Check location with `pwd`
- List files with `ls`, `ls -a`, `ls -l`
- Read files with `cat`, `head`, and `tail`

I'm 50/50 on:
- Using `ls -lh`, `ls -lt`, `ls -lat` for better listings
- Using `cp -r` and `rm -rf` safely in the right directory
- Remembering `tail -f` habit for logs

I don't know yet:
- Strong habits for safe destructive commands (confirming `pwd` before `rm -rf`)
- Combining `ls` and `grep` for targeted listings

Next drills:
- Daily: navigate from `~` to a target project directory with `cd` only, then run `pwd` and `ls -lat`
- In a scratch dir: create, copy, move, and delete files/folders using `touch`, `mkdir`, `cp`, `mv`, and `rm -rf`
- Practice `tail -f` on a log file and stopping it with Ctrl + C three times


## Skill: Linux – Networking & SSH
Last updated: 2026-06-18

Context:
Baseline networking and SSH commands to support cyber drills and Ronin work.

I can do confidently:
- Check IP info with `ip addr` and `ip route`
- Test connectivity with `ping` to IPs and domains
- List TCP/UDP sockets with `ss -t` and `ss -u`

I'm 50/50 on:
- Reading `ss -tp` output to identify processes on ports
- Using `ssh user@ip` vs `ssh -p 2222 user@ip`
- Running one-off remote commands over SSH

I don't know yet:
- Safer SSH config management with `~/.ssh/config`
- Advanced `ss` filtering during incident triage

Next drills:
- Weekly: run `ip addr`, `ip route`, and explain each key field in your own words
- Practice `ping` against 3 different hosts and read results
- Use SSH to log into a test machine and run a remote `ls -lat` command


## Skill: SQL – Basics for Security
Last updated: 2026-06-18

Context:
Core SQL read/write skills to understand queries and reason about injection risks.

I can do confidently:
- Run `SELECT * FROM table;`
- Select specific columns with `SELECT column FROM table;`
- Filter with simple `WHERE` clauses using `=` and `LIKE`

I'm 50/50 on:
- Combining filters with `AND`, `OR`, and `NOT`
- Using `ORDER BY` and `ORDER BY ... DESC`
- Using aggregates like `COUNT()`, `SUM()`, and `AVG()`

I don't know yet:
- Reading more complex `JOIN` chains beyond a single `INNER JOIN`
- Quickly spotting all injection points in unfamiliar queries

Next drills:
- Practice writing 5 queries that filter and order results using `WHERE` and `ORDER BY`
- Write 3 queries using `COUNT()` or `SUM()` with `GROUP BY`
- Write 2 simple `INNER JOIN` queries and explain them in plain language
# RONIN KNOWLEDGE — Tunneling / Remote Access

## Purpose
How I expose or reach remote devices safely without creating unnecessary surface area.

## When it matters
- Pi is off-LAN
- Need remote Alfred access
- Need agent sync path

## Signals
- SSH unreachable
- Reverse tunnel stale
- Port open but service dead

## Operator response
1. Verify device is online
2. Verify tunnel provider/session
3. Verify SSH/service reachability
4. Run Ronin posture checks after reconnect

## Commands
- ssh ...
- tailscale status
- cloudflared ...
- alfred ronin monitor status

## MITRE / concepts
- External remote services
- Valid accounts
- Encrypted channel use

## Lessons learned
- Prefer one stable access method
- Avoid stacking multiple half-configured tunnels

---

## Skill: Vault Export
Last updated: 2026-06-29

Context:
Alfred exports its vault folder structure to a configurable external destination.
Source of truth: ~/alfred-v1 (local repo).
Export target: data/config/export.yaml → vault.root.
Supported destinations: /mnt/Chromeos/MyFiles/<dir>, Dropbox local folder, any writable path.

I can do confidently:
- Show current export config: `alfred vault-config-show`
- Set a new export root: `alfred vault-config-set /mnt/Chromeos/MyFiles/<dir>`
- Export vault folder structure: `alfred vault-export`
- Preview what would be created: `alfred vault-export --dry-run`
- Seed note templates into vault: `alfred vault-seed`
- Understand that the folder structure (00-HQ … 99-Inbox) is canonical and must not be changed without explicit request

I'm 50/50 on:
- Which folder a specific note type belongs in
- When to use area vs tags for platform/monitoring classification

I don't know yet:
- Obsidian plugin configuration that enhances vault navigation
- Automating vault sync on schedule

Next drills:
- Run `alfred vault-config-show` and `alfred vault-export --dry-run` after every storage change
- Verify export root exists before assuming vault is current

---

## Skill: Real Terminal (Batcave)
Last updated: 2026-06-29

Context:
The Batcave shell exposes a real PTY terminal via xterm.js + WebSocket.
Backend: src/alfred/websites/preview.py → PTY session at /ws/terminal.
Start the server: `alfred website-preview batcave`.
Open in browser: http://localhost:8000/ (default port).

I can do confidently:
- Start the Batcave preview server: `alfred website-preview batcave`
- Start on a different port: `alfred website-preview batcave --port 9000`
- Use Ctrl+` to focus the terminal from any module
- Send a chip command to the terminal by clicking it (types the command, no auto-run)
- Know the terminal is LIVE — not a staging/hand-off surface

I'm 50/50 on:
- Diagnosing WebSocket connection failures (server not running vs port conflict)

I don't know yet:
- Custom xterm.js theme overrides post-build
- Resize behavior across all viewport widths

Next drills:
- Run `alfred website-build batcave && alfred website-preview batcave` as a paired workflow
- Practice using chips to type commands then modify them in the real terminal before executing

---

## Skill: Vault Layer Knowledge
Last updated: 2026-06-29

Context:
The vault/brain layer is a context, reference, and session-resumption layer built on Obsidian and the vault export surface. Defined in `docs/brain-spec.md`. Hermes reads from `04-Hermes/` only — it does not own tasks or write back to vault files in v1.

I can do confidently:
- Hermes reads only `04-Hermes/` handoff notes in v1
- A note is Hermes-scannable when it has `area: hermes`, `note_class: handoff`, and `status: active`
- Frontmatter fields Hermes parses: `area`, `note_class`, `status`, `session_date`, `from`, `to`, `tasks_referenced`
- Hermes does NOT write back to vault files in v1
- Hermes does NOT cross-read other vault folders (`00-HQ`, `01-Projects`, `03-Memory`, etc.)
- Task ownership stays in Alfred's SQLite tables — not in vault notes
- `prompt_runs` SQLite table = execution log; `03-Memory/prompts/` vault notes = reusable template library (distinct surfaces, not to be conflated)

I'm 50/50 on:
- When to create a handoff note vs relying on Alfred task state for session resumption
- Which Hermes automation trigger would scan `04-Hermes/` (not yet wired in v1)

I don't know yet:
- End-to-end verified handoff flow with Hermes automation (not yet implemented)
- How Hermes would be triggered to scan `04-Hermes/` in a scheduled or event-driven way in v2

Next drills:
- Create a handoff note manually using `data/vault-templates/04-Hermes/handoff.md`
- Verify the note has `area: hermes`, `note_class: handoff`, `status: active` before treating it as Hermes-readable
- Read `docs/brain-spec.md` Section E end-to-end before describing Hermes vault behavior

Status: learning (not yet verified end-to-end)

---

## Skill: Batcave Capture Template Contract
Last updated: 2026-06-30

Context:
Batcave has a section-aware Capture editor with a 30-template registry (`data/config/batcave-capture-templates.yaml`). Each template maps to a `note_type` from `batcave-note-routing.yaml`. Hermes-kind templates use the Capture editor for structured handoff note creation — they do NOT auto-trigger Hermes scanning.

I can do confidently:
- Template record fields: `slug`, `note_type`, `kind` (ops/alfred/hermes/outreach/reference/learning/manual), `cmd_template`, `fields[]`, `target_default`, `wired`
- `wired: false` is the default; a template is set to `wired: true` only after verifying end-to-end that `buildCommand()` produces the correct alfred CLI string and the terminal prefill works correctly
- `manual`-kind templates (ava_handoff, claude_handoff) are never set to `wired: true` — they have no automated alfred action
- `hermes`-kind templates (hermes_handoff, hermes_handoff_email) go through "Save Note" path to Obsidian — they do NOT trigger Hermes automation
- Templates verified and wired as of 2026-06-30: `scan_alfred`, `notion_preset_entry`, `maya_session`, `elena_visibility`
- `buildCommand(template, fieldValues)` appends `alfred_flag "value"` pairs for non-empty fields; returns null if a required field is missing
- The Run Alfred button is shown ONLY for `kind: alfred` templates with `wired: true`
- Non-alfred templates (ops, hermes, outreach, reference, learning, manual) always go through Save Note path — terminal prefill is for Hermes section text only

I'm 50/50 on:
- When to save a hermes_handoff note vs creating a Hermes handoff in a different way

I don't know yet:
- End-to-end Hermes automation trigger from a vault handoff note (not yet wired in v1)

Adapter verification protocol (before setting wired: true):
1. Select the template in Batcave Capture editor
2. Fill in frontmatter fields that have `alfred_flag` values
3. Verify `buildCommand()` produces the correct alfred CLI string in the cmd preview
4. Click "Run Alfred" — verify terminal is prefilled with the command
5. Run the command manually — verify it executes without error
6. Set `wired: true` in `data/config/batcave-capture-templates.yaml` for that template

Status: learning (template registry shipped; 4 templates verified wired)

---

## Skill: Batcave All Profit Homepage and Lane View
Last updated: 2026-06-30

Context:
Batcave's default landing is the All Profit homepage (`#home`), not the legacy section-scroll layout. Two-page JS hash routing (`#home` / `#lane/<slug>`) shows one page shell at a time; `main.command-floor` and `aside.right-rail` are hidden on both pages. Data sources are Alfred SQLite (`/api/hq/summary`, `/api/lanes/<slug>/summary`, `/api/lanes/<slug>/tasks`) and YAML config (`/api/portfolio/lanes`).

I can do confidently:
- `switchPage('home')` / `switchPage('lane', slug)` routing model
- Summary strip tiles: open tasks, blocked (tag-derived), active projects, content backlog (`content_tasks` non-published), Ronin posture
- Ronin tile precedence: vault-state `freeze_on=true` → "FROZEN"; `shadow_on=true` → hidden; ronin-awareness `posture_level`; fetch failure → "unavail" — never last-known-state
- Lane cards: sourced from `portfolio_lanes` in `batcave-lanes.yaml`; each has `alfred_area` for DB filtering and `terminal_presets` for Lane View chip row
- Lane View protection module rules: `ronin_installed: true` → fetch `/api/ronin-awareness`; failure → "Ronin awareness unavailable"; freeze from vault-state overrides posture display
- DB sourcing rules: `blocked` is always a tag value (`tags LIKE '%,blocked,%'`), never `status='blocked'`; table is `content_tasks`; `content_tasks` has no `area` column; DB unavailable → show `—` not `0`

I'm 50/50 on:
- Per-lane content counts (no `area` column on `content_tasks` means global count shown for all lanes)

I don't know yet:
- Real platform strip metrics (currently links + workflow state only — no live API integrations)

Status: shipped (All Profit homepage + Lane View wired in v1)

