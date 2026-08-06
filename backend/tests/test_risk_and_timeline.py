"""Unit tests for risk classification and timeline analysis (no LLM required)."""

from datetime import date

from app.agents.comparison_agent import analyze_timeline
from app.agents.reminder_agent import generate_reminders
from app.agents.risk_agent import classify_value


def test_hemoglobin_low():
    result = classify_value("Hemoglobin", 10.5, "13-17")
    assert result["status"] == "Low"
    assert result["priority"] in {"Low", "Medium", "High", "Critical"}


def test_glucose_critical():
    result = classify_value("Glucose", 245, "70-110")
    assert result["status"] in {"High", "Critical"}
    assert result["priority"] in {"High", "Critical"}


def test_timeline_trend():
    history = [
        {"test_name": "Glucose", "value": 90, "report_date": date(2026, 1, 1)},
        {"test_name": "Glucose", "value": 110, "report_date": date(2026, 2, 1)},
        {"test_name": "Glucose", "value": 170, "report_date": date(2026, 5, 1)},
    ]
    series = analyze_timeline(history)
    assert len(series) == 1
    assert series[0]["test_name"] == "Glucose"
    assert series[0]["trend_summary"]
    assert "increased" in series[0]["trend_summary"].lower()


def test_reminders_vitamin_d():
    reminders = generate_reminders(
        [{"name": "Vitamin D", "status": "Low", "value": 12}]
    )
    assert reminders
    assert "90" in reminders[0]["message"] or reminders[0]["due_date"]


def test_pipeline_compiles():
    from app.services.pipeline import get_report_graph, get_chat_graph
    report_graph = get_report_graph()
    chat_graph = get_chat_graph()
    assert report_graph is not None
    assert chat_graph is not None
