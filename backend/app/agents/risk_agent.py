"""Risk Analysis Agent – classify lab values vs reference ranges."""

from __future__ import annotations

import json
import logging
import re
from typing import Any, Optional

from app.config import settings
from app.services.llm import chat_completion

logger = logging.getLogger(__name__)

# Approximate adult ranges for offline / demo classification (lab-specific).
DEFAULT_RANGES: dict[str, tuple[float, float, str]] = {
    "hemoglobin": (13.0, 17.0, "g/dL"),
    "hb": (13.0, 17.0, "g/dL"),
    "wbc": (4000, 11000, "/µL"),
    "platelets": (150000, 450000, "/µL"),
    "glucose": (70, 99, "mg/dL"),
    "fasting glucose": (70, 99, "mg/dL"),
    "blood sugar": (70, 99, "mg/dL"),
    "hba1c": (4.0, 5.6, "%"),
    "cholesterol": (0, 200, "mg/dL"),
    "ldl": (0, 100, "mg/dL"),
    "hdl": (40, 60, "mg/dL"),
    "triglycerides": (0, 150, "mg/dL"),
    "vitamin d": (30, 100, "ng/mL"),
    "creatinine": (0.6, 1.3, "mg/dL"),
    "blood pressure - systolic": (90, 120, "mmHg"),
    "blood pressure - diastolic": (60, 80, "mmHg"),
}


def _parse_range(normal: Optional[str]) -> Optional[tuple[float, float]]:
    if not normal:
        return None
    m = re.search(r"(\d+(?:\.\d+)?)\s*[-–to]+\s*(\d+(?:\.\d+)?)", normal)
    if m:
        return float(m.group(1)), float(m.group(2))
    return None


def _lookup_default(name: str) -> Optional[tuple[float, float]]:
    key = name.lower().strip()

    # Prefer exact matches first.
    if key in DEFAULT_RANGES:
        lo, hi, _ = DEFAULT_RANGES[key]
        return lo, hi

    # Then use longer keys before shorter keys to avoid
    # "hb" incorrectly matching "hba1c".
    for k in sorted(DEFAULT_RANGES, key=len, reverse=True):
        if k in key:
            lo, hi, _ = DEFAULT_RANGES[k]
            return lo, hi

    return None


def classify_value(
    name: str,
    value: Optional[float],
    normal: Optional[str] = None,
) -> dict[str, Any]:
    """Rule-based risk classification for a single lab test."""
    if value is None:
        return {
            "name": name,
            "value": value,
            "status": "Unknown",
            "priority": "Low",
            "explanation": "No numeric value available for classification.",
        }

    bounds = _parse_range(normal) or _lookup_default(name)
    if not bounds:
        return {
            "name": name,
            "value": value,
            "status": "Unknown",
            "priority": "Low",
            "explanation": "No reference range available; clinician review recommended.",
        }

    lo, hi = bounds
    span = max(hi - lo, 1e-6)

    if lo <= value <= hi:
        status, priority = "Normal", "Low"
        explanation = f"{name} ({value}) is within reference range ({lo}-{hi})."
    elif value < lo:
        deviation = (lo - value) / span
        if deviation >= 0.5 or (name.lower().find("glucose") >= 0 and value < 54):
            status = "Critical" if "glucose" in name.lower() or "sugar" in name.lower() else "Low"
            priority = "Critical"
        elif deviation >= 0.2:
            status, priority = "Low", "Medium"
        else:
            status, priority = "Low", "Low"
        explanation = f"{name} ({value}) is below reference range ({lo}-{hi})."
    else:
        deviation = (value - hi) / span
        # Glucose / HbA1c elevated thresholds get higher priority
        critical_glucose = "glucose" in name.lower() or "sugar" in name.lower()
        if critical_glucose and value >= 200:
            status, priority = "Critical", "Critical"
        elif deviation >= 1.0 or (critical_glucose and value >= 126):
            status, priority = "High", "High" if not critical_glucose or value < 200 else "Critical"
            if critical_glucose and value >= 126:
                priority = "Critical" if value >= 200 else "High"
                status = "High"
        elif deviation >= 0.25:
            status, priority = "High", "Medium"
        else:
            status, priority = "High", "Low"
        explanation = f"{name} ({value}) is above reference range ({lo}-{hi})."

    explanation += " This is informational only — consult a healthcare provider."
    return {
        "name": name,
        "value": value,
        "status": status,
        "priority": priority,
        "explanation": explanation,
        "reference_range": f"{lo}-{hi}",
    }


async def analyze_risks(tests: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Classify each extracted test using deterministic rules.

    The LLM may enrich explanations, but it must not override
    reference ranges, status, or priority.
    """
    results = [
        classify_value(
            name=t.get("name") or t.get("test_name") or "Unknown",
            value=t.get("value"),
            normal=t.get("normal") or t.get("reference_range"),
        )
        for t in tests
    ]

    if settings.OPENAI_API_KEY and results:
        try:
            prompt = (
                "Rewrite the explanations for these lab classifications in "
                "clear, concise language for a patient/clinician. "
                "Do NOT change the name, value, reference_range, status, or "
                "priority. Return a JSON list with exactly one object per "
                "input item, using only the keys: name, explanation.\n\n"
                + json.dumps(results)
            )

            raw = await chat_completion(
                system=(
                    "You are a careful clinical decision-support assistant. "
                    "You may improve wording only. Never change numerical "
                    "classification or reference ranges."
                ),
                user=prompt,
                temperature=0.0,
                json_mode=True,
            )

            refined = json.loads(raw)

            if isinstance(refined, list) and len(refined) == len(results):
                for base, extra in zip(results, refined):
                    if extra.get("explanation"):
                        base["explanation"] = extra["explanation"]

        except Exception as exc:
            logger.warning("LLM explanation enrichment skipped: %s", exc)

    return results