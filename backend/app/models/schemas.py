"""Pydantic schemas for API request/response payloads."""

from datetime import date, datetime
from typing import Any, Optional

from pydantic import BaseModel, Field


class PatientCreate(BaseModel):
    name: str
    dob: Optional[date] = None
    gender: Optional[str] = None


class PatientOut(BaseModel):
    id: str
    name: str
    dob: Optional[date] = None
    gender: Optional[str] = None

    model_config = {"from_attributes": True}


class LabTestOut(BaseModel):
    id: str
    test_name: str
    value: Optional[float] = None
    unit: Optional[str] = None
    reference_range: Optional[str] = None
    status: Optional[str] = None
    priority: Optional[str] = None
    explanation: Optional[str] = None

    model_config = {"from_attributes": True}


class ReportOut(BaseModel):
    id: str
    patient_id: str
    report_date: Optional[date] = None
    pdf_path: str
    summary: Optional[str] = None
    created_at: datetime
    tests: list[LabTestOut] = Field(default_factory=list)

    model_config = {"from_attributes": True}


class UploadResponse(BaseModel):
    report_id: str
    patient_id: str
    extracted_tests: int
    risk_flags: list[dict[str, Any]] = Field(default_factory=list)
    summary: Optional[str] = None
    message: str = "Report processed successfully"


class ChatRequest(BaseModel):
    patient_id: str
    question: str
    lang: Optional[str] = None


class ChatResponse(BaseModel):
    answer: str
    sources: list[str] = Field(default_factory=list)
    disclaimer: str = (
        "This information is for educational purposes only and does not "
        "constitute medical advice. Consult your healthcare provider."
    )


class TimelinePoint(BaseModel):
    date: Optional[date]
    value: Optional[float]
    unit: Optional[str] = None
    status: Optional[str] = None


class TimelineSeries(BaseModel):
    test_name: str
    points: list[TimelinePoint]
    trend_summary: Optional[str] = None


class TimelineResponse(BaseModel):
    patient_id: str
    series: list[TimelineSeries]


class SummaryResponse(BaseModel):
    patient_id: str
    summary: str
    abnormal: list[str] = Field(default_factory=list)
    improved: list[str] = Field(default_factory=list)
    recommendations: list[str] = Field(default_factory=list)
