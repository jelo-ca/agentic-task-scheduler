"""Disjoint holdout and adversarial evaluation cases.

These cases are intentionally different from parser few-shot examples to reduce
prompt leakage and estimate generalization more realistically.
"""
from __future__ import annotations

from typing import Any, Dict, List

HoldoutCase = Dict[str, Any]

HOLDOUT_CASES: List[HoldoutCase] = [
    {
        "id": "holdout_01",
        "tier": "simple",
        "raw_text": "Book dentist cleaning on May 13 at 8:30am for 45 minutes",
        "expected": {
            "title_keywords": ["dentist", "cleaning"],
            "priority": "medium",
            "has_duration": True,
            "is_recurring": False,
            "time_anchor_keywords": ["may 13", "8:30am"],
        },
    },
    {
        "id": "holdout_02",
        "tier": "simple",
        "raw_text": "Pay rent on the first of every month at 9am",
        "expected": {
            "title_keywords": ["rent"],
            "priority": "medium",
            "has_duration": False,
            "is_recurring": True,
            "time_anchor_keywords": ["first", "month", "9am"],
        },
    },
    {
        "id": "holdout_03",
        "tier": "medium",
        "raw_text": "Need to submit expense report by COB tomorrow, this blocks reimbursement",
        "expected": {
            "title_keywords": ["expense", "report"],
            "priority": "high",
            "has_duration": False,
            "is_recurring": False,
            "time_anchor_keywords": ["cob", "tomorrow"],
        },
    },
    {
        "id": "holdout_04",
        "tier": "medium",
        "raw_text": "Office hours with intern next Thursday around 11, not urgent",
        "expected": {
            "title_keywords": ["office", "hours", "intern"],
            "priority": "low",
            "has_duration": False,
            "is_recurring": False,
            "time_anchor_keywords": ["next thursday", "11"],
        },
    },
    {
        "id": "holdout_05",
        "tier": "medium",
        "raw_text": "Schedule product retro every second Wednesday at 4pm",
        "expected": {
            "title_keywords": ["product", "retro"],
            "priority": "medium",
            "has_duration": False,
            "is_recurring": True,
            "time_anchor_keywords": ["second wednesday", "4pm"],
        },
    },
    {
        "id": "holdout_06",
        "tier": "hard",
        "raw_text": "Draft launch memo EOD Friday, and if I miss it then Monday 10am fallback",
        "expected": {
            "title_keywords": ["launch", "memo"],
            "priority": "high",
            "has_duration": False,
            "is_recurring": False,
            "time_anchor_keywords": ["eod friday", "monday 10am"],
        },
    },
    {
        "id": "holdout_07",
        "tier": "hard",
        "raw_text": "Gym session alternate Tuesdays at 6am starting next week",
        "expected": {
            "title_keywords": ["gym", "session"],
            "priority": "medium",
            "has_duration": False,
            "is_recurring": True,
            "time_anchor_keywords": ["alternate tuesdays", "6am", "next week"],
        },
    },
    {
        "id": "holdout_08",
        "tier": "hard",
        "raw_text": "Ping legal ASAP re contract redlines before noon",
        "expected": {
            "title_keywords": ["legal", "contract", "redlines"],
            "priority": "high",
            "has_duration": False,
            "is_recurring": False,
            "time_anchor_keywords": ["asap", "before noon"],
        },
    },
]

