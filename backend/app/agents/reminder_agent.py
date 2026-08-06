"""Reminder Agent – suggest retest / follow-up reminders from abnormal labs."""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any


# Educational defaults — clinicians should set actual intervals.
RETEST_RULES: list[dict[str, Any]] = [
    {
        "match": ["vitamin d", "25-oh", "25oh"],
        "statuses": {"Low", "Critical"},
        "days": 90,
        "message": "Consider retesting Vitamin D in about 90 days (confirm with your clinician).",
    },
    {
        "match": ["hba1c", "a1c"],
        "statuses": {"High", "Critical"},
        "days": 90,
        "message": "Elevated HbA1c — discuss repeat testing in ~3 months with your provider.",
    },
    {
        "match": ["glucose", "blood sugar", "fasting glucose"],
        "statuses": {"High", "Critical"},
        "days": 30,
        "message": "Elevated glucose — follow your clinician's advice on monitoring and retesting.",
    },
    {
        "match": ["hemoglobin", "hb"],
        "statuses": {"Low", "Critical"},
        "days": 60,
        "message": "Low hemoglobin — ask your clinician about follow-up CBC timing.",
    },
    {
        "match": ["cholesterol", "ldl", "triglyceride"],
        "statuses": {"High", "Critical"},
        "days": 90,
        "message": "Lipid abnormality — discuss lipid panel recheck interval with your provider.",
    },
]


def _name_matches(test_name: str, keys: list[str]) -> bool:
    lower = test_name.lower()
    return any(k in lower for k in keys)


def generate_reminders(
    risks: list[dict[str, Any]],
    from_date: date | None = None,
) -> list[dict[str, Any]]:
    """Create reminder suggestions from risk classifications."""
    base_date = from_date or date.today()
    reminders: list[dict[str, Any]] = []
    seen: set[str] = set()

    for risk in risks:
        name = risk.get("name") or ""
        status = risk.get("status") or ""
        for rule in RETEST_RULES:
            if status not in rule["statuses"]:
                continue
            if not _name_matches(name, rule["match"]):
                continue
            key = f"{name}:{rule['days']}"
            if key in seen:
                continue
            seen.add(key)
            reminders.append(
                {
                    "related_test": name,
                    "message": rule["message"],
                    "due_date": base_date + timedelta(days=rule["days"]),
                    "status": "pending",
                }
            )
    return reminders
