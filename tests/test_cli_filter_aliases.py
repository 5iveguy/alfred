"""
tests/test_cli_filter_aliases.py — Phase 5A filter-model hardening.

Covers:
  - singular command aliases (project/task/content) are registered and
    route to the same dispatch as their -list counterparts
  - --ops/--youtube are registered on every filterable list/board parser
  - _resolve_filter_aliases() translates flags to canonical area/tag attrs
    and rejects conflicting combinations
  - validate_area() rejection is wired into main() for the --area path
"""

import argparse

import pytest

from alfred.cli import build_parser, _resolve_filter_aliases, _all_commands, main


FILTERABLE_COMMANDS = [
    "project-list", "content-list", "task-list",
    "task-board", "task-active", "memory-list", "prompt-list",
]


@pytest.fixture(scope="module")
def parser():
    return build_parser()


def _sub(parser, name):
    return parser._subparsers._actions[-1].choices[name]


# ── singular command aliases ──────────────────────────────────────────────────

def test_singular_aliases_registered(parser):
    known = _all_commands(parser)
    for alias in ("project", "task", "content"):
        assert alias in known


@pytest.mark.parametrize("alias,canonical,argv", [
    ("project", "project-list", ["--area", "ops"]),
    ("task",    "task-list",    ["--area", "ops"]),
    ("content", "content-list", ["--area", "ops"]),
])
def test_singular_alias_parses_identically_to_canonical(parser, alias, canonical, argv):
    alias_args     = _sub(parser, alias).parse_args(argv)
    canonical_args = _sub(parser, canonical).parse_args(argv)
    assert alias_args.area == canonical_args.area


# ── --ops / --youtube registration ────────────────────────────────────────────

@pytest.mark.parametrize("command", FILTERABLE_COMMANDS)
def test_ops_and_youtube_registered(parser, command):
    sub = _sub(parser, command)
    args = sub.parse_args(["--ops"])
    assert args.ops is True
    args = sub.parse_args(["--youtube"])
    assert args.youtube is True


# ── _resolve_filter_aliases() ─────────────────────────────────────────────────

def test_resolve_ops_sets_area():
    args = argparse.Namespace(ops=True, youtube=False, area=None, tag=None)
    err = _resolve_filter_aliases(args)
    assert err is None
    assert args.area == "ops"


def test_resolve_youtube_sets_tag():
    args = argparse.Namespace(ops=False, youtube=True, area=None, tag=None)
    err = _resolve_filter_aliases(args)
    assert err is None
    assert args.tag == "youtube"


def test_resolve_no_flags_is_noop():
    args = argparse.Namespace(ops=False, youtube=False, area=None, tag=None)
    err = _resolve_filter_aliases(args)
    assert err is None
    assert args.area is None
    assert args.tag is None


def test_resolve_ops_matching_area_is_fine():
    args = argparse.Namespace(ops=True, youtube=False, area="ops", tag=None)
    err = _resolve_filter_aliases(args)
    assert err is None
    assert args.area == "ops"


def test_resolve_ops_conflicting_area_errors():
    args = argparse.Namespace(ops=True, youtube=False, area="ronin", tag=None)
    err = _resolve_filter_aliases(args)
    assert err is not None
    assert "conflict" in err.lower()


def test_resolve_youtube_conflicting_tag_errors():
    args = argparse.Namespace(ops=False, youtube=True, area=None, tag="vlog")
    err = _resolve_filter_aliases(args)
    assert err is not None
    assert "conflict" in err.lower()


# ── end-to-end: main() rejects invalid --area before touching the DB ─────────
# These never reach get_connection() since validation runs right after
# parse_args(), so no DB fixture/mocking is needed for the failure path.

@pytest.mark.parametrize("command", FILTERABLE_COMMANDS)
def test_main_rejects_unknown_area(monkeypatch, capsys, command):
    monkeypatch.setattr("sys.argv", ["alfred", command, "--area", "totally-bogus-area"])
    with pytest.raises(SystemExit) as exc_info:
        main()
    assert exc_info.value.code == 1
    out = capsys.readouterr().out
    assert "Unknown area" in out


def test_main_rejects_ops_area_conflict(monkeypatch, capsys):
    monkeypatch.setattr("sys.argv", ["alfred", "task-list", "--ops", "--area", "ronin"])
    with pytest.raises(SystemExit) as exc_info:
        main()
    assert exc_info.value.code == 1
    out = capsys.readouterr().out
    assert "conflict" in out.lower()
