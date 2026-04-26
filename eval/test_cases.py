"""Predefined evaluation inputs with expected field values.

Each case defines what a well-behaved parser *should* extract.
The eval harness scores both baseline and fewshot modes against these.

Difficulty tiers
----------------
simple  — explicit date/time, no jargon. Both modes should handle well.
medium  — office jargon (EOD/COB/ASAP) or implicit duration from event type.
          Few-shot specialisation should score measurably higher here.
hard    — ambiguous or compound expressions where few-shot examples provide
          the strongest signal advantage.
"""
from __future__ import annotations

from typing import Any, Dict, List

TestCase = Dict[str, Any]

TEST_CASES: List[TestCase] = [
    # ── Simple ────────────────────────────────────────────────────────────────
    {
        "id": "simple_01",
        "tier": "simple",
        "raw_text": "Team meeting on Friday at 3pm for 30 minutes",
        "expected": {
            "title_keywords": ["team", "meeting"],
            "has_time": True,
            "priority": "medium",
            "has_duration": True,
            "is_recurring": False,
        },
    },
    {
        "id": "simple_02",
        "tier": "simple",
        "raw_text": "Dentist appointment next Tuesday at 10am, one hour",
        "expected": {
            "title_keywords": ["dentist"],
            "has_time": True,
            "priority": "medium",
            "has_duration": True,
            "is_recurring": False,
        },
    },
    {
        "id": "simple_03",
        "tier": "simple",
        "raw_text": "Lunch with the team tomorrow at noon for 1 hour",
        "expected": {
            "title_keywords": ["lunch"],
            "has_time": True,
            "priority": "low",
            "has_duration": True,
            "is_recurring": False,
        },
    },
    {
        "id": "simple_04",
        "tier": "simple",
        "raw_text": "Send weekly status update every Friday at 9am",
        "expected": {
            "title_keywords": ["status", "update"],
            "has_time": True,
            "priority": "medium",
            "has_duration": False,
            "is_recurring": True,
        },
    },
    # ── Medium (office jargon + implicit duration) ────────────────────────────
    {
        "id": "medium_01",
        "tier": "medium",
        "raw_text": "Submit the budget proposal EOD today — deadline, do not miss",
        "expected": {
            "title_keywords": ["budget", "proposal"],
            "has_time": True,   # EOD today
            "priority": "high",
            "has_duration": False,
            "is_recurring": False,
        },
    },
    {
        "id": "medium_02",
        "tier": "medium",
        "raw_text": "Quick standup with the eng team at 10am",
        "expected": {
            "title_keywords": ["standup"],
            "has_time": True,
            "priority": "medium",
            "has_duration": True,   # inferred: 15 minutes
            "is_recurring": False,
        },
    },
    {
        "id": "medium_03",
        "tier": "medium",
        "raw_text": "Coffee chat with the new hire next Wednesday around 2pm",
        "expected": {
            "title_keywords": ["coffee"],
            "has_time": True,
            "priority": "low",
            "has_duration": True,   # inferred: 30 minutes
            "is_recurring": False,
        },
    },
    {
        "id": "medium_04",
        "tier": "medium",
        "raw_text": "Review PR from Jordan ASAP, blocking the release",
        "expected": {
            "title_keywords": ["review", "pr"],
            "has_time": True,   # ASAP
            "priority": "high",
            "has_duration": False,
            "is_recurring": False,
        },
    },
    # ── Hard (compound / ambiguous) ───────────────────────────────────────────
    {
        "id": "hard_01",
        "tier": "hard",
        "raw_text": "Monthly all-hands on the last Monday of every month at 2pm",
        "expected": {
            "title_keywords": ["all-hands", "all hands"],
            "has_time": True,
            "priority": "medium",
            "has_duration": False,
            "is_recurring": True,
        },
    },
    {
        "id": "hard_02",
        "tier": "hard",
        "raw_text": "Prep slides for the board meeting COB Thursday — critical presentation",
        "expected": {
            "title_keywords": ["slides", "board"],
            "has_time": True,   # COB Thursday
            "priority": "high",
            "has_duration": False,
            "is_recurring": False,
        },
    },
    {
        "id": "hard_03",
        "tier": "hard",
        "raw_text": "1:1 with Alex every other Tuesday at 4pm",
        "expected": {
            "title_keywords": ["1:1"],
            "has_time": True,
            "priority": "medium",
            "has_duration": True,   # inferred: 30 minutes
            "is_recurring": True,
        },
    },
    {
        "id": "hard_04",
        "tier": "hard",
        "raw_text": "Catch up with the product team sometime next week, nothing urgent",
        "expected": {
            "title_keywords": ["product"],
            "has_time": True,
            "priority": "low",
            "has_duration": False,
            "is_recurring": False,
        },
    },
]
