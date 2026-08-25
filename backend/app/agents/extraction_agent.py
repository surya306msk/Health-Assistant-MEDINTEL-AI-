"""Medical Extraction Agent – OCR text → structured lab JSON via LLM."""

from __future__ import annotations

import json
import logging
import re
from typing import Any

from app.config import settings
from app.services.llm import chat_completion

logger = logging.getLogger(__name__)

EXTRACTION_SYSTEM = """You are a medical lab report extraction assistant.
Extract structured data from OCR text of a lab/medical report. You MUST extract every single lab test/reading listed in the report text. Do not omit any.

Return ONLY valid JSON with this shape:
{
  "patient": "name or null",
  "date": "YYYY-MM-DD or null",
  "tests": [
    {
      "name": "Test Name",
      "value": 10.5,
      "unit": "unit string or null",
      "normal": "reference range string or null"
    }
  ]
}

Rules:
- Extract all test parameters and values from the text.
- Use null when a field is missing.
- Parse numeric values as numbers when possible.
- Do not invent tests that are not in the text.
- This is for information extraction only, not diagnosis.
"""


def _fallback_parse(ocr_text: str) -> dict[str, Any]:
    """Heuristic parser when LLM is unavailable."""
    tests: list[dict[str, Any]] = []
    pattern = re.compile(
        r"(?P<name>[A-Za-z][A-Za-z0-9\s\-/]+?)\s*[:=]\s*"
        r"(?P<value>\d+(?:\.\d+)?(?:\s*/\s*\d+(?:\.\d+)?)?)\s*"
        r"(?P<unit>[a-zA-Z/%µμ]+(?:/[a-zA-Z]+)?)?",
        re.MULTILINE,
    )
    for match in pattern.finditer(ocr_text):
        name = match.group("name").strip()
        if len(name) < 2 or len(name) > 60:
            continue
        unit = (match.group("unit") or "").strip() or None
        tests.append(
            {
                "name": name,
                "value": float(match.group("value")),
                "unit": unit,
                "normal": None,
            }
        )
        return {
        "patient": None,
        "date": None,
        "tests": _normalize_tests(tests),
    }

def _normalize_tests(tests: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Normalize compound measurements such as blood pressure."""
    normalized: list[dict[str, Any]] = []

    for test in tests:
        name = str(test.get("name") or "Unknown").strip()
        value = test.get("value")
        unit = test.get("unit")
        normal = test.get("normal")

        # Blood pressure may be returned by the LLM as "150/95".
        if "blood pressure" in name.lower() and isinstance(value, str):
            match = re.fullmatch(
                r"\s*(\d+(?:\.\d+)?)\s*/\s*(\d+(?:\.\d+)?)\s*",
                value,
            )

            if match:
                normalized.append(
                    {
                        "name": "Blood Pressure - Systolic",
                        "value": float(match.group(1)),
                        "unit": unit or "mmHg",
                        "normal": "90-120",
                    }
                )
                normalized.append(
                    {
                        "name": "Blood Pressure - Diastolic",
                        "value": float(match.group(2)),
                        "unit": unit or "mmHg",
                        "normal": "60-80",
                    }
                )
                continue

        # Normalize numeric strings returned by the LLM.
        if isinstance(value, str):
            try:
                value = float(value.strip())
            except ValueError:
                pass

        normalized.append(
            {
                "name": name,
                "value": value,
                "unit": unit,
                "normal": normal,
            }
        )

    return normalized

async def extract_medical_data(ocr_text: str) -> dict[str, Any]:
    """Convert OCR text into structured medical JSON."""
    if not ocr_text.strip():
        return {"patient": None, "date": None, "tests": []}

    if not settings.OPENAI_API_KEY:
        logger.warning("No OPENAI_API_KEY; using heuristic extraction")
        return _fallback_parse(ocr_text)

    user_msg = f"Extract lab results from this report text:\n\n{ocr_text[:12000]}"
    try:
        raw = await chat_completion(
            system=EXTRACTION_SYSTEM,
            user=user_msg,
            temperature=0.0,
            json_mode=True,
        )
        data = json.loads(raw)
        if "tests" not in data or not isinstance(data["tests"], list):
            raise ValueError("Missing tests array")
        # Normalize blood pressure and numeric strings.
        data["tests"] = _normalize_tests(data["tests"])
        return data
    except Exception as exc:
        logger.error("LLM extraction or parse failed: %s", exc)
        return _fallback_parse(ocr_text)
