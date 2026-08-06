"""Timeline / Comparison Agent – longitudinal lab trend analysis."""

from __future__ import annotations

from collections import defaultdict
from datetime import date
from typing import Any, Optional


def _pct_change(first: float, last: float) -> float:
    if first == 0:
        return 0.0
    return ((last - first) / abs(first)) * 100.0


def analyze_timeline(
    history: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """
    Build per-test timelines and trend summaries.

    Each history item should include:
      test_name, value, unit?, status?, report_date?
    """
    by_test: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in history:
        name = row.get("test_name") or row.get("name")
        if not name:
            continue
        by_test[name].append(row)

    series: list[dict[str, Any]] = []
    for test_name, rows in by_test.items():
        def _get_date_key(r: dict[str, Any]) -> date:
            d = r.get("report_date")
            if not d:
                return date.min
            if isinstance(d, date):
                return d
            if isinstance(d, str):
                try:
                    return date.fromisoformat(d.strip())
                except ValueError:
                    return date.min
            return date.min

        rows_sorted = sorted(
            rows,
            key=_get_date_key,
        )
        points = [
            {
                "date": _get_date_key(r) if r.get("report_date") else None,
                "value": r.get("value"),
                "unit": r.get("unit"),
                "status": r.get("status"),
            }
            for r in rows_sorted
        ]

        numeric = [p for p in points if isinstance(p["value"], (int, float))]
        trend_summary: Optional[str] = None
        if len(numeric) >= 2:
            first, last = numeric[0]["value"], numeric[-1]["value"]
            change = _pct_change(float(first), float(last))
            direction = "increased" if change > 0 else "decreased" if change < 0 else "remained stable"
            months = len(numeric)
            if abs(change) < 1:
                trend_summary = f"{test_name} remained relatively stable across {months} readings."
            else:
                trend_summary = (
                    f"{test_name} has {direction} {abs(change):.0f}% over {months} readings."
                )
                if change > 20 and "glucose" in test_name.lower():
                    trend_summary += " Trend may indicate deterioration — consult a clinician."
                elif change < -15:
                    trend_summary += " Trend may indicate improvement — confirm with your provider."
        elif len(numeric) == 1:
            trend_summary = f"Only one reading available for {test_name}."

        series.append(
            {
                "test_name": test_name,
                "points": points,
                "trend_summary": trend_summary,
            }
        )

    return series
