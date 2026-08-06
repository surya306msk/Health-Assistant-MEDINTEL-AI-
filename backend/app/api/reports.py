"""Report history endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.database.postgres import get_db
from app.models import Patient, Reminder, Report
from app.models.schemas import PatientOut, ReportOut

router = APIRouter()


@router.get("/patients", response_model=list[PatientOut])
async def list_patients(db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Patient).order_by(Patient.created_at.desc()))
    return list(result.scalars().all())


@router.get("/patients/by-name/{name}")
async def get_patient_by_name(name: str, db: AsyncSession = Depends(get_db)):
    from sqlalchemy import func
    result = await db.execute(
        select(Patient)
        .where(func.lower(Patient.name) == func.lower(name))
        .order_by(Patient.created_at.desc())
    )
    patient = result.scalars().first()
    if not patient:
        raise HTTPException(404, "Patient not found")
    return {
        "id": patient.id,
        "name": patient.name,
    }


@router.get("/reports/{patient_id}", response_model=list[ReportOut])
async def get_patient_reports(
    patient_id: str,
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
        .order_by(Report.report_date.desc().nullslast(), Report.created_at.desc())
    )
    return list(result.scalars().all())


@router.get("/reminders/{patient_id}")
async def get_reminders(
    patient_id: str,
    status: str | None = Query(None),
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

    stmt = select(Reminder).where(Reminder.patient_id == patient_id)
    if status:
        stmt = stmt.where(Reminder.status == status)
    stmt = stmt.order_by(Reminder.due_date.asc().nullslast())
    result = await db.execute(stmt)
    rows = result.scalars().all()
    return [
        {
            "id": r.id,
            "message": r.message,
            "due_date": r.due_date,
            "related_test": r.related_test,
            "status": r.status,
        }
        for r in rows
    ]
