"""
helpers.py — Alfred v1 shared utilities.

Area model:
  area  = primary area — single slug, used for navigation and list display.
  tags  = secondary areas / extra labels — comma-separated.

Delegation model:
  DELEGATION_TAG ("alfred") is a reserved tag meaning Alfred owns this record
  autonomously. It is stripped from list tag displays and replaced with ⚙.
  Use format_tags_display() in list views; format_tags() in show/detail views.

Scoring:
  urgency_score() computes a 1–19 urgency int from priority + pinned + due_date.
  Shown in list views as [priority/score].

Functions:
  ask()                 — single-line prompt with optional default
  ask_text()            — single-line prompt, optionally required (reprompts until non-empty)
  ask_optional_text()   — single-line optional prompt
  ask_choice()          — numbered-choice prompt, accepts number or exact text
  ask_yes_no()          — generic yes/no prompt
  ask_clearable()       — prompt where '-' clears an optional field
  ask_area()            — validates single-slug primary area
  validate_area()       — hard-reject CLI --area filter values not in VALID_AREAS
  ask_tags()            — collects comma-separated secondary tags
  ask_multiline()       — multi-line input, blank line to finish
  format_tags()         — full tag display (all tags, for show commands)
  format_tags_display() — list-view display: strips DELEGATION_TAG, returns (delegated, str)
  urgency_score()       — compute urgency int for list sorting and display
  record_hash()         — SHA256 fingerprint of record key fields
  confirm_delete()      — require 'DELETE' to proceed
  did_you_mean()        — suggest closest command on typo
  print_summary()       — show current record values before editing
"""

import difflib
import hashlib
import json
from datetime import date as _date


# ── Standard primary areas ────────────────────────────────────────────────────
# Primary area = single main bucket. Edit this list here.
# Every module imports VALID_AREAS from helpers, not its own copy.

VALID_AREAS: list[str] = [
    "alfred",
    "basketball",
    "content",
    "instagram",
    "learning",
    "music-video",
    "ops",
    "ronin",
    "tiktok",
    "vlog",
]

AREAS_DISPLAY = ", ".join(sorted(VALID_AREAS))


# ── Priority system ───────────────────────────────────────────────────────────
# Used across projects, tasks, content, learning, ronin, memory, prompts.
# priority = urgency / importance ranking for sorting and display.
# pinned   = sticky boolean — pinned items float to the top of every list.

VALID_PRIORITIES = ("critical", "high", "medium", "low")
PRIORITY_ORDER   = {p: i for i, p in enumerate(VALID_PRIORITIES)}  # critical=0, low=3
PRIORITIES_DISPLAY = ", ".join(VALID_PRIORITIES)


def ask_priority(current: str = "medium") -> str:
    """
    Ask for a priority level. Validates against VALID_PRIORITIES.
    Enter keeps current. Unrecognised value is warned but accepted.
    """
    print(f"  Priorities: {PRIORITIES_DISPLAY}")
    raw = ask("  Priority", current).strip().lower()
    if not raw:
        return current
    if raw not in VALID_PRIORITIES:
        print(f"  Note: '{raw}' is not a standard priority. Standard: {PRIORITIES_DISPLAY}")
        print(f"  Saving '{raw}' as-is.")
    return raw


def ask_pinned(current: bool = False) -> bool:
    """
    Ask whether to pin this record.
    Pinned items float to the top of list views.
    Returns True/False.
    """
    default = "y" if current else "n"
    raw = ask("  Pinned? (y/n)", default).strip().lower()
    return raw in ("y", "yes", "1", "true")


def format_pinned(pinned: int | None) -> str:
    """Return '📌 pinned' if pinned, else ''."""
    return "📌 pinned" if pinned else ""


def priority_sort_key(row, priority_col: str = "priority", pinned_col: str = "pinned") -> tuple:
    """
    Sort key for list queries done in Python.
    Pinned first (0), then by priority order, then keep stable.
    Usage: sorted(rows, key=priority_sort_key)
    """
    pinned   = 0 if (row[pinned_col] if pinned_col in row.keys() else 0) else 1
    pri      = PRIORITY_ORDER.get(row[priority_col] if priority_col in row.keys() else "medium", 2)
    return (pinned, pri)


# ── Basic input helpers ───────────────────────────────────────────────────────

def ask(prompt_text: str, default: str = "") -> str:
    """Single-line prompt. Returns default if user presses Enter."""
    suffix = f" [{default}]: " if default else ": "
    value = input(prompt_text + suffix).strip()
    return value if value else default


def ask_clearable(prompt_text: str, current: str = "") -> str:
    """
    Prompt for an optional field.
      Enter  → keep current value
      '-'    → clear the field (returns "" so caller stores NULL)
      text   → use new value
    """
    if current:
        suffix = f" [{current}] (- to clear): "
    else:
        suffix = " (- to clear, blank to skip): "
    value = input(prompt_text + suffix).strip()
    if value == "-":
        return ""
    return value if value else current


def ask_text(prompt_text: str, default: str | None = None, required: bool = False) -> str:
    """Single-line prompt. Loops until non-empty when required=True."""
    while True:
        suffix = f" [{default}]: " if default else ": "
        value = input(prompt_text + suffix).strip()
        if not value:
            value = default or ""
        if required and not value:
            print("  This field is required.")
            continue
        return value


def ask_optional_text(prompt_text: str, default: str | None = None) -> str:
    """Single-line optional prompt. Blank returns default (or "")."""
    return ask_text(prompt_text, default=default, required=False)


def ask_choice(prompt_text: str, options: list[str], default: str | None = None) -> str:
    """
    Numbered-choice prompt. Accepts a number (1-based) or an exact
    case-insensitive text match. Enter selects default if given.
    Reprompts on invalid input instead of falling through.
    """
    for i, opt in enumerate(options, start=1):
        marker = " (default)" if opt == default else ""
        print(f"  {i}. {opt}{marker}")
    while True:
        suffix = f" [{default}]: " if default else ": "
        raw = input(prompt_text + suffix).strip()
        if not raw:
            if default is not None:
                return default
            print("  Please select an option.")
            continue
        if raw.isdigit():
            idx = int(raw) - 1
            if 0 <= idx < len(options):
                return options[idx]
            print(f"  Enter a number between 1 and {len(options)}.")
            continue
        for opt in options:
            if raw.lower() == opt.lower():
                return opt
        print(f"  '{raw}' is not valid. Choose a number or one of: {', '.join(options)}")


def ask_yes_no(prompt_text: str, default: bool | None = None) -> bool:
    """Generic yes/no prompt. Reprompts on invalid input."""
    suffix = " (y/n) [y]: " if default is True else (" (y/n) [n]: " if default is False else " (y/n): ")
    while True:
        raw = input(prompt_text + suffix).strip().lower()
        if not raw and default is not None:
            return default
        if raw in ("y", "yes"):
            return True
        if raw in ("n", "no"):
            return False
        print("  Please answer y or n.")


# ── Area helpers ──────────────────────────────────────────────────────────────

def ask_area(current: str = "ops") -> str:
    """
    Ask for a primary area (single slug).

    - Shows valid areas before prompting.
    - Detects multi-word input and reprompts once with a clear warning.
    - Fuzzy-matches close typos and suggests the right slug.
    - '-' clears to empty (stored as NULL).
    - Enter keeps the current value.

    Primary area = the main navigation bucket for a record.
    Use ask_tags() separately for secondary areas.
    """
    print(f"  Valid areas : {AREAS_DISPLAY}")
    raw = input(f"  Area [{current}]: ").strip()

    if not raw:
        return current
    if raw == "-":
        return ""

    tokens = raw.split()
    if len(tokens) > 1:
        print(f"  ⚠  Primary area must be ONE slug (e.g. 'ops'), not '{raw}'.")
        print(f"  If you want extra labels, use Tags instead.")
        print(f"  Valid areas: {AREAS_DISPLAY}")
        retry = input(f"  Area [{current}]: ").strip()
        if not retry:
            return current
        if retry == "-":
            return ""
        raw = retry
        if len(raw.split()) > 1:
            print(f"  Still multiple words — keeping '{current}'. Run update again to fix.")
            return current

    if raw not in VALID_AREAS:
        matches = difflib.get_close_matches(raw, VALID_AREAS, n=1, cutoff=0.6)
        if matches:
            print(f"  Note: '{raw}' is not a standard area. Did you mean '{matches[0]}'?")
        else:
            print(f"  Note: '{raw}' is not a standard area. Standard areas: {AREAS_DISPLAY}")
        print(f"  Saving '{raw}' as-is.")

    return raw


def ask_tags(current: str = "") -> str:
    """
    Ask for secondary area tags (comma-separated).

    Tags = extra findability labels beyond the primary area.
    Examples: "content,marketing"  "security,automation"

    - Enter keeps current value.
    - '-' clears all tags.
    - Multiple values separated by commas.
    - No single-slug restriction here.
    """
    if current:
        suffix = f" [{current}] (- to clear): "
    else:
        suffix = " (comma-separated, blank to skip): "
    raw = input(f"  Tags{suffix}").strip()

    if raw == "-":
        return ""
    if not raw:
        return current

    # Normalize: split on comma or space, rejoin with comma
    parts = [t.strip() for t in raw.replace(",", " ").split() if t.strip()]
    return ",".join(parts)


def format_tags(tags: str | None) -> str:
    """Full tag display — all tags. Use in show/detail views."""
    if not tags:
        return ""
    parts = [t.strip() for t in tags.split(",") if t.strip()]
    return ", ".join(parts)


# ── Delegation tag system ─────────────────────────────────────────────────────
# DELEGATION_TAG is a reserved tag that marks a record as Alfred-owned.
# In list views it renders as ⚙ and is stripped from the tag string.
# In show/detail views format_tags() still returns it so the full picture is visible.

DELEGATION_TAG = "alfred"


def format_tags_display(tags: str | None) -> tuple[bool, str]:
    """
    List-view tag display.
    Returns (is_delegated, display_string).
    Strips DELEGATION_TAG; caller renders ⚙ when is_delegated is True.
    """
    if not tags:
        return False, ""
    parts = [t.strip() for t in tags.split(",") if t.strip()]
    delegated = DELEGATION_TAG in parts
    display = [p for p in parts if p != DELEGATION_TAG]
    return delegated, ", ".join(display)


# ── Urgency scoring ───────────────────────────────────────────────────────────
# Scale: 1 (low, no pin, no due) → 19 (critical, pinned, overdue)
# Shown in list views as [priority/score] — higher = more urgent.

_PRIORITY_BASE: dict[str, int] = {"critical": 10, "high": 7, "medium": 4, "low": 1}


def urgency_score(
    priority: str | None,
    pinned: bool,
    due_date: str | None = None,
) -> int:
    score = _PRIORITY_BASE.get(priority or "medium", 4)
    if pinned:
        score += 3
    if due_date:
        today = _date.today().strftime("%Y-%m-%d")
        if due_date < today:
            score += 6
        elif due_date == today:
            score += 4
        else:
            score += 2
    return score


# ── Record fingerprint ────────────────────────────────────────────────────────

def record_hash(fields: dict) -> str:
    """SHA256 of key record fields. Pass id + title/name + updated_at + notes."""
    data = json.dumps(fields, sort_keys=True, default=str)
    return hashlib.sha256(data.encode()).hexdigest()


# ── Area helpers (for add flows) ──────────────────────────────────────────────

def suggest_area(raw: str) -> str:
    """Soft-warn on non-standard area. Used in simple add flows."""
    if raw in VALID_AREAS:
        return raw
    matches = difflib.get_close_matches(raw, VALID_AREAS, n=1, cutoff=0.6)
    if matches:
        print(f"  Note: '{raw}' is not a standard area. Did you mean '{matches[0]}'?")
        print(f"  Saving '{raw}' as-is.")
    else:
        print(f"  Note: '{raw}' is not a standard area. Standard areas: {AREAS_DISPLAY}")
        print("  Saving as-is.")
    return raw


def prompt_area(default: str = "ops") -> str:
    """Wrapper used in add flows — same as ask_area."""
    return ask_area(default)


def validate_area(raw: str) -> str:
    """Validate a CLI --area filter against VALID_AREAS. Raises ValueError if unknown."""
    if raw in VALID_AREAS:
        return raw
    suggestion = did_you_mean(raw, VALID_AREAS)
    if suggestion:
        raise ValueError(f"Unknown area: '{raw}'. Did you mean '{suggestion}'?")
    raise ValueError(f"Unknown area: '{raw}'. Valid areas: {AREAS_DISPLAY}")


# ── Multiline input ───────────────────────────────────────────────────────────

def ask_multiline(field_name: str = "Notes") -> str:
    """
    Collect multiple lines of text. Finish with a blank line.

    Example:
        Enter Notes (blank line to finish):
        > First line
        > Second line
        >
    """
    print(f"  Enter {field_name} (blank line to finish):")
    lines: list[str] = []
    while True:
        try:
            line = input("  > ")
        except EOFError:
            break
        if line == "":
            break
        lines.append(line)
    return "\n".join(lines).strip()


# ── Update flow summary ───────────────────────────────────────────────────────

def print_summary(fields: list[tuple[str, str]]) -> None:
    """
    Print current field values before editing begins.
    Notes shown as line count to avoid flooding the terminal.
    """
    print("  Current values:")
    for label, value in fields:
        if value and "\n" in value:
            lines = value.strip().splitlines()
            display = f"({len(lines)} line{'s' if len(lines) != 1 else ''})"
        else:
            display = value if value else "—"
        print(f"    {label:<14}: {display}")
    print()
    print("  Press Enter to keep. Type '-' to clear optional fields.")
    print()


# ── Delete confirmation ───────────────────────────────────────────────────────

def confirm_delete(label: str) -> bool:
    """Show the record label and require the user to type DELETE."""
    print(f"  {label}")
    try:
        response = input("  Type DELETE to confirm: ").strip()
    except (EOFError, KeyboardInterrupt):
        return False
    return response == "DELETE"


# ── Command suggestions ───────────────────────────────────────────────────────

def did_you_mean(typed: str, known_commands: list[str]) -> str | None:
    """Return the closest known command if within edit distance, else None."""
    matches = difflib.get_close_matches(typed, known_commands, n=1, cutoff=0.65)
    return matches[0] if matches else None
