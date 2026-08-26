"""Unit tests for patient name resolution, extraction, normalization, and HbA1c classification."""

import pytest
from app.services.patient_resolution import (
    normalize_patient_name,
    extract_patient_name_from_filename,
    resolve_patient_name
)
from app.agents.risk_agent import classify_value

def test_normalization():
    """Verify Case/underscore/hyphen/space normalization."""
    assert normalize_patient_name("John Doe") == "john doe"
    assert normalize_patient_name("john doe") == "john doe"
    assert normalize_patient_name("JOHN DOE") == "john doe"
    assert normalize_patient_name("John_Doe") == "john doe"
    assert normalize_patient_name("john-doe") == "john doe"
    assert normalize_patient_name("John  Doe") == "john doe"
    assert normalize_patient_name("  John_Doe-Smith  ") == "john doe smith"

def test_filename_extraction():
    """Verify patient name extraction from various filenames, ignoring keywords/dates."""
    assert extract_patient_name_from_filename("John_Doe_2026-07-21.pdf") == "John Doe"
    assert extract_patient_name_from_filename("Jane_Smith_Lipid_Panel_Apr2026.txt") == "Jane Smith"
    assert extract_patient_name_from_filename("Robert_Chen_Diabetic_Check_Aug2026.txt") == "Robert Chen"
    assert extract_patient_name_from_filename("medical_report.pdf") is None
    assert extract_patient_name_from_filename("lab_report_2026.txt") is None
    assert extract_patient_name_from_filename("John.pdf") is None  # ambiguous (only one word)

def test_resolve_report_and_filename_match():
    """Case 1: Report name + filename name match."""
    result = resolve_patient_name(
        report_name="John Doe",
        filename="John_Doe_2026-07-21.pdf",
        manual_name=None
    )
    # Normed match: "john doe" == "john doe". Returns report_name (authoritative)
    assert result == "John Doe"

def test_resolve_report_only():
    """Case 2: Report name only."""
    result = resolve_patient_name(
        report_name="John Doe",
        filename="medical_report.pdf",
        manual_name=None
    )
    assert result == "John Doe"

def test_resolve_filename_only():
    """Case 3: Filename name only."""
    result = resolve_patient_name(
        report_name=None,
        filename="John_Doe_2026-07-21.pdf",
        manual_name=None
    )
    assert result == "John Doe"

def test_resolve_mismatch():
    """Case 4: Report/filename mismatch raises ValueError."""
    with pytest.raises(ValueError) as exc_info:
        resolve_patient_name(
            report_name="Robert Chen",
            filename="John_Doe_2026-07-21.pdf",
            manual_name=None
        )
    assert "Patient name mismatch" in str(exc_info.value)
    assert "filename = John Doe" in str(exc_info.value)
    assert "report = Robert Chen" in str(exc_info.value)

def test_resolve_manual_fallback():
    """Case 5: Neither report nor filename contains a name, falls back to manual name."""
    result = resolve_patient_name(
        report_name=None,
        filename="medical_report.pdf",
        manual_name="Jane Smith"
    )
    assert result == "Jane Smith"

def test_resolve_none_fails():
    """Case 5: No name can be resolved anywhere raises ValueError."""
    with pytest.raises(ValueError) as exc_info:
        resolve_patient_name(
            report_name=None,
            filename="medical_report.pdf",
            manual_name=None
        )
    assert "No patient name could be resolved" in str(exc_info.value)

def test_hba1c_classification():
    """Verify that HbA1c classification remains correct and deterministic."""
    # HbA1c = 6.8%
    # Reference range = 4.0-5.6
    # Status = High
    result = classify_value("HbA1c", 6.8, "4.0-5.6")
    assert result["status"] == "High"
    assert result["reference_range"] == "4.0-5.6"
    assert result["value"] == 6.8
