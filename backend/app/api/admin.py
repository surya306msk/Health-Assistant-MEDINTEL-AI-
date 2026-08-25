"""GET & DELETE endpoints for DB admin inspection with HTTPBasic security."""

from __future__ import annotations

import secrets
from typing import Any
from datetime import date

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from sqlalchemy import select, delete, func
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.config import settings
from app.database.postgres import get_db
from app.models import Patient, Report, LabTest, Reminder
from app.database.qdrant import (
    delete_patient_embeddings,
    delete_report_embedding,
)
router = APIRouter()
security = HTTPBasic()


def authenticate_admin(credentials: HTTPBasicCredentials = Depends(security)) -> str:
    is_correct_username = secrets.compare_digest(credentials.username, settings.ADMIN_USERNAME)
    is_correct_password = secrets.compare_digest(credentials.password, settings.ADMIN_PASSWORD)
    if not (is_correct_username and is_correct_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect admin username or password",
            headers={"WWW-Authenticate": "Basic"},
        )
    return credentials.username


@router.get("/admin/patients", dependencies=[Depends(authenticate_admin)])
async def get_all_patients(db: AsyncSession = Depends(get_db)) -> list[dict[str, Any]]:
    # Fetch all patients and load report counts
    stmt = select(Patient).order_by(Patient.created_at.desc())
    res = await db.execute(stmt)
    patients = res.scalars().all()
    
    result = []
    for p in patients:
        report_stmt = select(func.count(Report.id)).where(Report.patient_id == p.id)
        reminder_stmt = select(func.count(Reminder.id)).where(Reminder.patient_id == p.id)
        
        reports_count = (await db.execute(report_stmt)).scalar() or 0
        reminders_count = (await db.execute(reminder_stmt)).scalar() or 0
        
        result.append({
            "id": p.id,
            "name": p.name,
            "dob": p.dob.isoformat() if p.dob else None,
            "gender": p.gender,
            "created_at": p.created_at.isoformat(),
            "reports_count": reports_count,
            "reminders_count": reminders_count
        })
    return result


@router.delete("/admin/patients/{patient_id}", dependencies=[Depends(authenticate_admin)])
async def delete_patient(patient_id: str, db: AsyncSession = Depends(get_db)) -> dict[str, str]:
    # Resolve reports
    reports_res = await db.execute(select(Report.id).where(Report.patient_id == patient_id))
    report_ids = reports_res.scalars().all()
    for report_id in report_ids:
        delete_report_embedding(str(report_id))
    
    if report_ids:
        # Delete related lab tests
        await db.execute(delete(LabTest).where(LabTest.report_id.in_(report_ids)))
        # Delete related reports
        await db.execute(delete(Report).where(Report.id.in_(report_ids)))
        
    # Delete related reminders
    await db.execute(delete(Reminder).where(Reminder.patient_id == patient_id))
    delete_patient_embeddings(patient_id)
    # Delete patient
    await db.execute(delete(Patient).where(Patient.id == patient_id))
    await db.commit()
    return {"status": "success", "message": f"Patient {patient_id} deleted."}


@router.get("/admin/reports", dependencies=[Depends(authenticate_admin)])
async def get_all_reports(db: AsyncSession = Depends(get_db)) -> list[dict[str, Any]]:
    stmt = select(Report).options(selectinload(Report.patient)).order_by(Report.created_at.desc())
    res = await db.execute(stmt)
    reports = res.scalars().all()
    return [
        {
            "id": r.id,
            "patient_id": r.patient_id,
            "patient_name": r.patient.name,
            "report_date": r.report_date.isoformat() if r.report_date else None,
            "pdf_path": r.pdf_path,
            "created_at": r.created_at.isoformat()
        } for r in reports
    ]


@router.delete("/admin/reports/{report_id}", dependencies=[Depends(authenticate_admin)])
async def delete_report(report_id: str, db: AsyncSession = Depends(get_db)) -> dict[str, str]:
    delete_report_embedding(report_id)
    # Delete lab tests
    await db.execute(delete(LabTest).where(LabTest.report_id == report_id))
    # Delete report
    await db.execute(delete(Report).where(Report.id == report_id))
    await db.commit()
    return {"status": "success", "message": f"Report {report_id} deleted."}
