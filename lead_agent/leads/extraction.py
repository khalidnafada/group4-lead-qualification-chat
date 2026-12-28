"""Reads the model's marker lines, checks them, and scores the lead (issue #3: summary logic).

Small models sometimes skip fields, fill in placeholders or invent names, so the model's
output is never trusted blindly.
"""
import json
import re
from typing import Any

from lead_agent.leads.fields import (BUDGET_CLARITY_VALUES, BUDGET_POINTS,
                                     DETAILED_NEED_MIN_CHARS, PLACEHOLDERS, REQUIRED_FIELDS,
                                     TIMELINE_URGENCY_VALUES, URGENCY_POINTS)

LEAD_MARKER = "LEAD_JSON:"
HANDOFF_MARKER = "HANDOFF_JSON:"


def find_marker_json(text: str, marker: str) -> dict | None:
    """Return the JSON object written after `marker`, or None if missing or broken."""
    position = text.find(marker)
    if position == -1:
        return None
    rest = text[position + len(marker):]
    start = rest.find("{")
    if start == -1:
        return None
    try:
        value, _ = json.JSONDecoder().raw_decode(rest[start:])
    except ValueError:
        return None
    return value if isinstance(value, dict) else None


def visible_text(text: str) -> str:
    """The part of the reply a person should see (everything before the first marker)."""
    cut = len(text)
    for marker in (LEAD_MARKER, HANDOFF_MARKER):
        position = text.find(marker)
        if position != -1:
            cut = min(cut, position)
    shown = text[:cut]
    return re.sub(r"```\w*\s*$", "", shown.strip()).strip()  # drop a dangling code fence


def _clean_text(value: Any) -> str:
    text = "" if value is None else str(value).strip()
    if text.lower() in PLACEHOLDERS or (text.startswith("<") and text.endswith(">")):
        return ""  # e.g. the model copied "<name>" from the prompt template
    return text


def _mentioned(value: str, user_text: str) -> bool:
    """True if at least one word of `value` really appears in what the user wrote."""
    haystack = user_text.lower()
    return any(word in haystack for word in value.lower().split() if len(word) >= 2)


def compute_score(urgency: str, budget_clarity: str, need: str) -> int:
    """Score 1-10 worked out by code, not by the model (small models rate inconsistently)."""
    points = URGENCY_POINTS.get(urgency, 0) + BUDGET_POINTS.get(budget_clarity, 0)
    points += 2 if len(need) >= DETAILED_NEED_MIN_CHARS else 1
    return max(1, min(10, points))


def validate_lead(args: Any, user_text: str) -> tuple[dict[str, str], list[str]]:
    """Return (clean fields, required fields that are missing or not trustworthy)."""
    args = args if isinstance(args, dict) else {}
    clean = {key: _clean_text(args.get(key)) for key in
             ("business_type", "name", "company", "contact", "need", "budget",
              "timeline", "summary")}

    # Lead identity and business details must be grounded in the user's own messages.
    for key in ("business_type", "name", "company", "contact"):
        if clean[key] and not _mentioned(clean[key], user_text):
            clean[key] = ""

    urgency = _clean_text(args.get("timeline_urgency"))
    clean["timeline_urgency"] = urgency if urgency in TIMELINE_URGENCY_VALUES else "unclear"
    clarity = _clean_text(args.get("budget_clarity"))
    clean["budget_clarity"] = clarity if clarity in BUDGET_CLARITY_VALUES else "not_given"

    missing = [key for key in REQUIRED_FIELDS if not clean[key]]
    return clean, missing
