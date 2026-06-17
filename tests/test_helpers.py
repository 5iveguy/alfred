"""
tests/test_helpers.py — Unit tests for helpers.py shared utilities.

Covers: urgency_score, format_tags_display, format_tags, record_hash, did_you_mean.
"""

import pytest

from alfred.helpers import (
    urgency_score, format_tags_display, format_tags,
    record_hash, did_you_mean, validate_area, VALID_AREAS, PRIORITY_ORDER,
    AREAS_DISPLAY,
)


class TestUrgencyScore:
    def test_critical_pinned_overdue_is_max(self):
        score = urgency_score("critical", pinned=True, due_date="2020-01-01")
        assert score == 19  # 10 + 3 + 6

    def test_low_unpinned_no_due(self):
        score = urgency_score("low", pinned=False, due_date=None)
        assert score == 1

    def test_medium_default(self):
        score = urgency_score("medium", pinned=False, due_date=None)
        assert score == 4

    def test_pinned_adds_3(self):
        base   = urgency_score("medium", pinned=False)
        pinned = urgency_score("medium", pinned=True)
        assert pinned - base == 3

    def test_overdue_adds_6(self):
        no_due  = urgency_score("medium", pinned=False, due_date=None)
        overdue = urgency_score("medium", pinned=False, due_date="2020-01-01")
        assert overdue - no_due == 6

    def test_today_adds_4(self):
        from datetime import date
        today = date.today().strftime("%Y-%m-%d")
        no_due = urgency_score("medium", pinned=False, due_date=None)
        due_today = urgency_score("medium", pinned=False, due_date=today)
        assert due_today - no_due == 4

    def test_upcoming_adds_2(self):
        no_due   = urgency_score("medium", pinned=False, due_date=None)
        upcoming = urgency_score("medium", pinned=False, due_date="2099-12-31")
        assert upcoming - no_due == 2

    def test_none_priority_defaults_to_medium(self):
        assert urgency_score(None, pinned=False) == urgency_score("medium", pinned=False)


class TestFormatTagsDisplay:
    def test_strips_alfred_delegation_tag(self):
        delegated, display = format_tags_display("alfred,ops,learning")
        assert delegated is True
        assert "alfred" not in display
        assert "ops" in display
        assert "learning" in display

    def test_no_alfred_tag(self):
        delegated, display = format_tags_display("ops,learning")
        assert delegated is False
        assert display == "ops, learning"

    def test_empty_tags(self):
        delegated, display = format_tags_display("")
        assert delegated is False
        assert display == ""

    def test_none_tags(self):
        delegated, display = format_tags_display(None)
        assert delegated is False
        assert display == ""

    def test_alfred_only_tag(self):
        delegated, display = format_tags_display("alfred")
        assert delegated is True
        assert display == ""


class TestFormatTags:
    def test_simple_tags(self):
        assert format_tags("ops,learning") == "ops, learning"

    def test_preserves_alfred_tag(self):
        result = format_tags("alfred,ops")
        assert "alfred" in result

    def test_none_returns_empty(self):
        assert format_tags(None) == ""

    def test_empty_returns_empty(self):
        assert format_tags("") == ""


class TestRecordHash:
    def test_same_input_same_hash(self):
        fields = {"id": 1, "title": "test", "updated_at": "2026-01-01", "notes": None}
        assert record_hash(fields) == record_hash(fields)

    def test_different_input_different_hash(self):
        a = record_hash({"id": 1, "title": "a"})
        b = record_hash({"id": 1, "title": "b"})
        assert a != b

    def test_returns_hex_string(self):
        h = record_hash({"id": 1})
        assert isinstance(h, str)
        assert len(h) == 64  # SHA256 = 64 hex chars
        int(h, 16)  # must be valid hex


class TestDidYouMean:
    def test_close_match(self):
        commands = ["task-list", "task-add", "project-list"]
        result = did_you_mean("tast-list", commands)
        assert result == "task-list"

    def test_no_match_returns_none(self):
        commands = ["task-list", "task-add"]
        result = did_you_mean("xyz-completely-unrelated", commands)
        assert result is None


class TestValidateArea:
    def test_known_area_passes_through(self):
        assert validate_area("ops") == "ops"

    def test_typo_raises_with_suggestion(self):
        with pytest.raises(ValueError, match="Did you mean 'ops'"):
            validate_area("opps")

    def test_unrelated_garbage_raises_with_valid_areas_list(self):
        with pytest.raises(ValueError) as exc_info:
            validate_area("xyz-completely-unrelated")
        assert AREAS_DISPLAY in str(exc_info.value)

    def test_case_sensitive_rejects_different_case(self):
        with pytest.raises(ValueError):
            validate_area("OPS")


class TestValidAreas:
    def test_known_areas_present(self):
        assert "ops" in VALID_AREAS
        assert "alfred" in VALID_AREAS
        assert "content" in VALID_AREAS
        assert "ronin" in VALID_AREAS

    def test_priority_order_covers_all_levels(self):
        assert "critical" in PRIORITY_ORDER
        assert "high" in PRIORITY_ORDER
        assert "medium" in PRIORITY_ORDER
        assert "low" in PRIORITY_ORDER
        assert PRIORITY_ORDER["critical"] < PRIORITY_ORDER["high"]
        assert PRIORITY_ORDER["high"] < PRIORITY_ORDER["medium"]
        assert PRIORITY_ORDER["medium"] < PRIORITY_ORDER["low"]
