"""Summary Agent – doctor-ready concise patient report summary."""

from __future__ import annotations

import logging
from typing import Any

from app.config import settings
from app.services.llm import chat_completion

logger = logging.getLogger(__name__)


def _rule_based_summary(
    risks: list[dict[str, Any]],
    trends: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    abnormal = [
        f"{r['name']}: {r.get('status')} ({r.get('value')}) – {r.get('priority')} priority"
        for r in risks
        if r.get("status") and r["status"] not in {"Normal", "Unknown"}
    ]
    improved = []
    if trends:
        for t in trends:
            summary = t.get("trend_summary") or ""
            if "improvement" in summary.lower() or "decreased" in summary.lower():
                # Only treat decrease as improved for typically high-when-bad markers
                name = (t.get("test_name") or "").lower()
                if any(k in name for k in ("glucose", "cholesterol", "ldl", "triglyceride", "hba1c")):
                    improved.append(summary)

    recommendations = [
        "Review abnormal values with a licensed healthcare provider.",
        "Continue periodic monitoring as advised by your clinician.",
    ]
    if any(r.get("priority") == "Critical" for r in risks):
        recommendations.insert(
            0,
            "Critical-priority findings detected — seek prompt clinical evaluation.",
        )

    lines = ["Patient Summary", "", "Abnormal"]
    lines.extend(f"• {a}" for a in abnormal) if abnormal else lines.append("• None flagged")
    lines.extend(["", "Improved"])
    lines.extend(f"• {i}" for i in improved) if improved else lines.append("• No clear improvement signal yet")
    lines.extend(["", "Recommendations"])
    lines.extend(f"• {r}" for r in recommendations)
    lines.append("")
    lines.append(
        "Disclaimer: Informational support only. Not a diagnosis or treatment plan."
    )

    return {
        "summary": "\n".join(lines),
        "abnormal": abnormal,
        "improved": improved,
        "recommendations": recommendations,
    }


async def generate_doctor_summary(
    risks: list[dict[str, Any]],
    trends: list[dict[str, Any]] | None = None,
    patient_name: str | None = None,
) -> dict[str, Any]:
    """Generate a concise clinician-oriented summary."""
    base = _rule_based_summary(risks, trends)

    if not settings.OPENAI_API_KEY:
        return base

    try:
        prompt = (
            f"Patient: {patient_name or 'Unknown'}\n"
            f"Risk findings: {risks}\n"
            f"Trends: {trends or []}\n\n"
            "Write a concise doctor-ready summary with sections: Abnormal, "
            "Improved, Recommendations. Do not diagnose or prescribe medications. "
            "Advise clinician follow-up where appropriate."
        )
        text = await chat_completion(
            system="You draft clinical decision-support summaries for physicians.",
            user=prompt,
            temperature=0.2,
        )
        base["summary"] = text
    except Exception as exc:
        logger.warning("LLM summary failed, using rule-based: %s", exc)

    return base
