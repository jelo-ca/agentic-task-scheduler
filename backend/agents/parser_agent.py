"""Text-to-task parser agent with two prompt modes.

baseline  — zero-shot: minimal instruction, no examples.
fewshot   — few-shot: 5 hand-crafted examples that specialise the model on
            scheduling jargon (EOD/COB/ASAP), implicit durations from event
            type, and priority inference from urgency language.

The measurable difference between modes appears in field completeness, priority
accuracy, and duration inference on the eval harness (eval/run_eval.py).
"""
from __future__ import annotations

import json
import re
from typing import Any, Dict, Literal

from google import genai as _genai

from backend.config import GEMINI_API_KEY

# ── Output schema ──────────────────────────────────────────────────────────────
# Matches Agent 2 (Parser) contract defined in findings.md
ParsedTask = Dict[str, Any]

_FIELDS = (
    "title",
    "time_expressions",
    "duration_hint",
    "recurrence_hint",
    "priority_hint",
    "description_fragments",
)

_EMPTY_RESULT: ParsedTask = {
    "title": "",
    "time_expressions": [],
    "duration_hint": None,
    "recurrence_hint": None,
    "priority_hint": None,
    "description_fragments": [],
}

# ── Prompts ────────────────────────────────────────────────────────────────────

_BASELINE_TMPL = """\
Extract scheduling details from the following text as a JSON object.

Fields to extract:
- title: string (event name)
- time_expressions: list of strings (when the event happens)
- duration_hint: string or null (how long)
- recurrence_hint: string or null (if repeating, e.g. "every Monday")
- priority_hint: "low", "medium", "high", or null
- description_fragments: list of strings (other relevant details)

Text: {raw_text!r}

Return only valid JSON. No explanation.
"""

_FEWSHOT_EXAMPLES = """\
Text: "Team sync tomorrow at 2pm for one hour"
JSON: {"title": "Team sync", "time_expressions": ["tomorrow at 2pm"], "duration_hint": "1 hour", "recurrence_hint": null, "priority_hint": "medium", "description_fragments": []}

Text: "Need to finish the quarterly report EOD today, super urgent"
JSON: {"title": "Finish quarterly report", "time_expressions": ["EOD today"], "duration_hint": null, "recurrence_hint": null, "priority_hint": "high", "description_fragments": ["super urgent"]}

Text: "Weekly 1:1 with my manager every Monday at 9am"
JSON: {"title": "1:1 with manager", "time_expressions": ["every Monday at 9am"], "duration_hint": "30 minutes", "recurrence_hint": "every Monday", "priority_hint": "medium", "description_fragments": []}

Text: "Coffee chat with Sarah next Thursday around noon"
JSON: {"title": "Coffee chat with Sarah", "time_expressions": ["next Thursday around noon"], "duration_hint": "30 minutes", "recurrence_hint": null, "priority_hint": "low", "description_fragments": []}

Text: "Call the client ASAP, they're waiting on a decision"
JSON: {"title": "Client call", "time_expressions": ["ASAP"], "duration_hint": "15 minutes", "recurrence_hint": null, "priority_hint": "high", "description_fragments": ["client waiting on decision"]}
"""

_FEWSHOT_TMPL = """\
Extract scheduling details from text as a JSON object with exactly these fields:
title, time_expressions, duration_hint, recurrence_hint, priority_hint, description_fragments.

Specialisation rules:
- priority_hint: "high" for urgent/ASAP/critical/deadline/overdue language; \
"low" for casual/optional/social events; "medium" otherwise.
- duration_hint: infer from event type when not explicit — \
"coffee chat" or "coffee" = "30 minutes", "quick call" = "15 minutes", \
"standup" = "15 minutes", "1:1" = "30 minutes", "workshop" = "2 hours".
- time_expressions: include office jargon verbatim — EOD (end of day 5 pm), \
COB (close of business 5 pm), ASAP, EOM, EOW are valid time expressions.
- recurrence_hint: extract the recurrence pattern as a plain string if present.

Examples:
{examples}
Text: {raw_text!r}
JSON:\
"""


def _call_gemini(prompt: str) -> str:
    if not GEMINI_API_KEY:
        raise RuntimeError("GEMINI_API_KEY is not set.")
    client = _genai.Client(api_key=GEMINI_API_KEY)
    response = client.models.generate_content(
        model="gemini-2.0-flash",
        contents=prompt,
        config=_genai.types.GenerateContentConfig(temperature=0.0),
    )
    return response.text


def _extract_json(raw: str) -> ParsedTask:
    """Pull the first JSON object out of a Gemini response string."""
    match = re.search(r"\{.*\}", raw, re.DOTALL)
    if not match:
        return dict(_EMPTY_RESULT)
    try:
        data = json.loads(match.group())
    except json.JSONDecodeError:
        return dict(_EMPTY_RESULT)
    # Normalise: ensure all expected fields are present
    result = dict(_EMPTY_RESULT)
    result.update({k: data[k] for k in _FIELDS if k in data})
    return result


def parse_task(
    raw_text: str,
    mode: Literal["baseline", "fewshot"] = "fewshot",
) -> ParsedTask:
    """Parse *raw_text* into a structured dict using the chosen prompt mode.

    Parameters
    ----------
    raw_text:
        The user's plain-text scheduling input.
    mode:
        ``"baseline"`` — zero-shot prompt (no examples).
        ``"fewshot"``  — prompt pre-seeded with 5 scheduling-domain examples
                         that specialise priority, duration, and jargon handling.

    Returns
    -------
    dict with keys: title, time_expressions, duration_hint, recurrence_hint,
    priority_hint, description_fragments.
    """
    if mode == "baseline":
        prompt = _BASELINE_TMPL.format(raw_text=raw_text)
    else:
        prompt = _FEWSHOT_TMPL.format(
            examples=_FEWSHOT_EXAMPLES, raw_text=raw_text
        )

    raw_response = _call_gemini(prompt)
    return _extract_json(raw_response)
