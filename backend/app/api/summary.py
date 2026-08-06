"""GET /summary – doctor-ready summary for a patient."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.agents.comparison_agent import analyze_timeline
from app.agents.summary_agent import generate_doctor_summary
from app.database.postgres import get_db
from app.models import Patient, Report
from app.models.schemas import SummaryResponse

router = APIRouter()


@router.get("/summary", response_model=SummaryResponse)
async def get_summary(
    patient_id: str = Query(...),
    lang: str | None = Query(None),
    db: AsyncSession = Depends(get_db),
):
    try:
        import uuid
        uuid.UUID(patient_id)
    except ValueError:
        raise HTTPException(400, "Invalid patient_id format. Must be a valid UUID.")

    patient = await db.get(Patient, patient_id)
    if not patient:
        raise HTTPException(404, "Patient not found")

    result = await db.execute(
        select(Report)
        .where(Report.patient_id == patient_id)
        .options(selectinload(Report.tests))
        .order_by(Report.created_at.desc())
    )
    reports = list(result.scalars().all())
    if not reports:
        raise HTTPException(404, "No reports for patient")

    latest = reports[0]
    
    # Base structure
    risks = [
        {
            "name": t.test_name,
            "value": t.value,
            "status": t.status,
            "priority": t.priority,
            "explanation": t.explanation,
        }
        for t in latest.tests
    ]
    
    history = []
    for report in reports:
        for test in report.tests:
            history.append(
                {
                    "test_name": test.test_name,
                    "value": test.value,
                    "unit": test.unit,
                    "status": test.status,
                    "report_date": report.report_date,
                }
            )
    trends = analyze_timeline(history)
    built = await generate_doctor_summary(
        risks=risks,
        trends=trends,
        patient_name=patient.name,
    )
    
    summary_text = latest.summary or built["summary"]
    abnormal_list = built["abnormal"]
    improved_list = built["improved"]
    recommendations_list = built["recommendations"]

    # Translate if target language is specified
    if lang and lang.lower() not in {"en", "english"}:
        from app.services.llm import translate_text
        summary_text = await translate_text(summary_text, lang)
        abnormal_list = [await translate_text(item, lang) for item in abnormal_list]
        improved_list = [await translate_text(item, lang) for item in improved_list]
        recommendations_list = [await translate_text(item, lang) for item in recommendations_list]

    return SummaryResponse(
        patient_id=patient_id,
        summary=summary_text,
        abnormal=abnormal_list,
        improved=improved_list,
        recommendations=recommendations_list,
    )
