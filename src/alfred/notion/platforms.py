"""
notion/platforms.py — Platform profile definitions for Alfred content ops.

HOW TO ADD A NEW PLATFORM
--------------------------
1. Add a new dict entry below.
2. The key is the slug used in CLI flags (--platform tiktok).
3. Done — all commands that accept --platform now recognise it.
"""

from __future__ import annotations
from typing import Any


PLATFORMS: dict[str, dict[str, Any]] = {
    "youtube": {
        "label":            "YouTube",
        "content_type":     "Long-form video",
        "default_series":   "Hot Take",
        "default_priority": "Medium",
        "orientation":      "landscape",
        "max_duration_min": None,
        "notes":            "Standard long-form. Full script recommended.",
    },
    "youtube-shorts": {
        "label":            "YouTube Shorts",
        "content_type":     "Short-form video",
        "default_series":   "YouTube Short",
        "default_priority": "Medium",
        "orientation":      "vertical",
        "max_duration_min": 1,
        "notes":            "Vertical, under 60 seconds. Hook in first 3 seconds.",
    },
    "tiktok": {
        "label":            "TikTok",
        "content_type":     "Short-form video",
        "default_series":   "YouTube Short",
        "default_priority": "Medium",
        "orientation":      "vertical",
        "max_duration_min": 10,
        "notes":            "Caption-first. Hook in first 2 seconds. Trending audio.",
    },
    "instagram": {
        "label":            "Instagram",
        "content_type":     "Post / Reel",
        "default_series":   "Social Post",
        "default_priority": "Low",
        "orientation":      "square or vertical",
        "max_duration_min": 1,
        "notes":            "Caption-driven. Strong visual. Link in bio strategy.",
    },
    "twitter": {
        "label":            "X / Twitter",
        "content_type":     "Post",
        "default_series":   "Social Post",
        "default_priority": "Low",
        "orientation":      None,
        "max_duration_min": None,
        "notes":            "Text-first. Thread or single post. No link tax.",
    },
    "threads": {
        "label":            "Threads",
        "content_type":     "Post",
        "default_series":   "Social Post",
        "default_priority": "Low",
        "orientation":      None,
        "max_duration_min": None,
        "notes":            "Conversational. Cross-post from X with light edits.",
    },
}

VALID_PLATFORMS   = tuple(PLATFORMS.keys())
PLATFORMS_DISPLAY = ", ".join(VALID_PLATFORMS)


def get_platform(slug: str) -> dict[str, Any] | None:
    return PLATFORMS.get(slug.lower())


def describe_platform(slug: str) -> None:
    profile = get_platform(slug)
    if not profile:
        print(f"Unknown platform '{slug}'. Valid: {PLATFORMS_DISPLAY}")
        return
    print(f"\n  Platform : {profile['label']}")
    print(f"  Type     : {profile['content_type']}")
    print(f"  Series   : {profile['default_series']}")
    print(f"  Priority : {profile['default_priority']}")
    if profile.get("orientation"):
        print(f"  Format   : {profile['orientation']}")
    if profile.get("max_duration_min"):
        print(f"  Max len  : {profile['max_duration_min']} min")
    if profile.get("notes"):
        print(f"  Notes    : {profile['notes']}")
