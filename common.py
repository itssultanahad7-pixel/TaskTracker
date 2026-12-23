"""Shared helpers used by the task and employee screens.

Nothing in here knows about tasks, employees or storage: it is only text,
dates, ID patterns and table formatting.
"""

import re
from datetime import date

# Task and employee codes both look like "AB1234".
ID_PATTERN = re.compile(r"^[A-Z]{2}[0-9]{4}$")


def clean_text(value, default=""):
    """Return stripped text, or default if value is not a string."""
    return value.strip() if isinstance(value, str) else default


def clean_choice(value, choices, default):
    """Return the matching choice (any case), or default if none matches."""
    text = clean_text(value).lower()
    for choice in choices:
        if text == choice.lower():
            return choice
    return default


def clean_date(value):
    """Return an ISO date string, or "" if the value is not a real date."""
    text = clean_text(value)
    if not text:
        return ""
    try:
        return date.fromisoformat(text).isoformat()
    except ValueError:
        return ""


def clean_id(value):
    """Return a valid ID like 'AB1234' (upper-case), or None."""
    if not isinstance(value, str):
        return None
    text = value.strip().upper()
    if ID_PATTERN.match(text):
        return text
    return None


def shorten(text, width):
    """Trim text so it fits in the given width, ending with ... if cut."""
    if len(text) <= width:
        return text
    return text[: width - 3] + "..."


def ask_date(label="Due date", default=""):
    """Ask for a date in YYYY-MM-DD format; returns the default if blank/invalid."""
    hint = f"blank for {default}" if default else "blank for none"
    raw = input(f"{label} (YYYY-MM-DD, {hint}): ").strip()
    if not raw:
        return default
    try:
        return date.fromisoformat(raw).isoformat()
    except ValueError:
        print(f"'{raw}' is not a valid date; using {default or 'none'}.")
        return default


def employee_name(employee):
    """Join the name parts that are present."""
    parts = (employee["first_name"], employee["middle_name"], employee["last_name"])
    return " ".join(part for part in parts if part)
