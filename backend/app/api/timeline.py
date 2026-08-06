"""GET /timeline – longitudinal lab trends."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.agents.comparison_agent import analyze_timeline
from app.database.postgres import get_db
from app.models import Patient, Report
from app.models.schemas import TimelinePoint, TimelineResponse, TimelineSeries

router = APIRouter()


@router.get("/timeline", response_model=TimelineResponse)
async def get_timeline(
    patient_id: str = Query(...),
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
        .order_by(Report.report_date.asc().nullslast())
    )
    history = []
    for report in result.scalars().all():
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

    series_raw = analyze_timeline(history)
    series = [
        TimelineSeries(
            test_name=s["test_name"],
            points=[TimelinePoint(**p) for p in s["points"]],
            trend_summary=s.get("trend_summary"),
        )
        for s in series_raw
    ]
    return TimelineResponse(patient_id=patient_id, series=series)
