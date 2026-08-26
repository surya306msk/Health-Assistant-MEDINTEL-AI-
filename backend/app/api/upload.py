"""POST /upload – ingest a medical report through the multi-agent pipeline."""

from __future__ import annotations

import uuid
from datetime import date, datetime
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.config import settings
from app.database.postgres import get_db
from app.models import LabTest, Patient, Reminder, Report
from app.models.schemas import UploadResponse
from app.services.pipeline import run_report_pipeline

router = APIRouter()

ALLOWED_SUFFIXES = {
    ".pdf",
    ".png",
    ".jpg",
    ".jpeg",
    ".webp",
    ".tif",
    ".tiff",
    ".bmp",
    ".txt",  # demo / fixture path (skips OCR)
}

def _parse_date(value: str | None) -> date | None:
    if not value:
        return None
    try:
        return date.fromisoformat(value)
    except ValueError:
        return None


@router.post("/upload", response_model=UploadResponse)
async def upload_report(
    file: UploadFile = File(...),
    patient_name: str | None = Form(None),
    patient_id: str | None = Form(None),
    dob: str | None = Form(None),
    gender: str | None = Form(None),
    db: AsyncSession = Depends(get_db),
):
    suffix = Path(file.filename or "report.pdf").suffix.lower()
    if suffix not in ALLOWED_SUFFIXES:
        raise HTTPException(400, f"Unsupported file type: {suffix}")

    upload_root = Path(settings.UPLOAD_DIR)
    upload_root.mkdir(parents=True, exist_ok=True)
    stored_name = f"{uuid.uuid4()}{suffix}"
    dest = upload_root / stored_name
    content = await file.read()
    dest.write_bytes(content)

    # Clean optional Form parameters from default placeholders or empty values
    if patient_id:
        patient_id = patient_id.strip()
        if patient_id.lower() in {"", "string", "null", "undefined"}:
            patient_id = None

    if dob:
        dob = dob.strip()
        if dob.lower() in {"", "string", "null", "undefined"}:
            dob = None

    if gender:
        gender = gender.strip()
        if gender.lower() in {"", "string", "null", "undefined"}:
            gender = None

    # Load OCR text and extract medical data
    from app.agents.ocr_agent import run_ocr
    from app.agents.extraction_agent import extract_medical_data
    ocr_text = run_ocr(dest)
    extracted_data = await extract_medical_data(ocr_text)

    # Resolve or create patient
    patient: Patient | None = None
    if patient_id:
        try:
            uuid.UUID(patient_id)
        except ValueError:
            raise HTTPException(400, "Invalid patient_id format. Must be a valid UUID.")
        patient = await db.get(Patient, patient_id)
        if not patient:
            raise HTTPException(404, "Patient not found")
    else:
        # Resolve patient name
        from app.services.patient_resolution import resolve_patient_name
        report_patient_name = extracted_data.get("patient")

        try:
            resolved_name = resolve_patient_name(
                report_name=report_patient_name,
                filename=file.filename,
                manual_name=patient_name
            )
        except ValueError as e:
            raise HTTPException(400, str(e))

        # Check if patient with the same name (case-insensitive) already exists
        from sqlalchemy import func
        stmt = select(Patient).where(func.lower(Patient.name) == func.lower(resolved_name))
        res = await db.execute(stmt)
        patient = res.scalars().first()
        if not patient:
            patient = Patient(
                name=resolved_name,
                dob=_parse_date(dob),
                gender=gender,
            )
            db.add(patient)
            await db.flush()

    # Check if a report with the same filename already exists for this patient
    stmt = select(Report).where(
        Report.patient_id == patient.id,
        Report.original_filename == file.filename
    )
    existing_report_res = await db.execute(stmt)
    if existing_report_res.scalars().first():
        raise HTTPException(
            400,
            f"Report '{file.filename}' already exists for patient '{patient.name}' (Patient ID: {patient.id})"
        )

    report = Report(
        patient_id=patient.id,
        pdf_path=str(dest),
        original_filename=file.filename,
        report_date=None,
    )
    db.add(report)
    await db.flush()

    # Prior lab history for timeline agent
    prior = await db.execute(
        select(Report)
        .where(Report.patient_id == patient.id)
        .options(selectinload(Report.tests))
        .order_by(Report.created_at.asc())
    )
    history: list[dict] = []
    for r in prior.scalars().all():
        if r.id == report.id:
            continue
        for t in r.tests:
            history.append(
                {
                    "test_name": t.test_name,
                    "value": t.value,
                    "unit": t.unit,
                    "status": t.status,
                    "report_date": r.report_date,
                }
            )

    try:
        result = await run_report_pipeline(
            file_path=dest,
            patient_id=patient.id,
            report_id=report.id,
            history=history,
            ocr_text=ocr_text,
            extracted=extracted_data,
        )
    except Exception as exc:
        raise HTTPException(500, f"Pipeline failed: {exc}") from exc

    extracted = result.get("extracted") or {}
    risks = result.get("risks") or []
    summary_obj = result.get("summary") or {}
    reminders = result.get("reminders") or []

    report.raw_text = result.get("ocr_text")
    report.summary = summary_obj.get("summary")
    report.report_date = _parse_date(extracted.get("date")) or date.today()

    risk_by_name = {r["name"]: r for r in risks}
    for t in extracted.get("tests", []):
        name = t.get("name") or "Unknown"
        risk = risk_by_name.get(name, {})
        db.add(
            LabTest(
                report_id=report.id,
                test_name=name,
                value=t.get("value"),
                unit=t.get("unit"),
                reference_range=t.get("normal") or risk.get("reference_range"),
                status=risk.get("status"),
                priority=risk.get("priority"),
                explanation=risk.get("explanation"),
            )
        )

    for rem in reminders:
        due = rem.get("due_date")
        if isinstance(due, datetime):
            due = due.date()
        db.add(
            Reminder(
                patient_id=patient.id,
                message=rem["message"],
                due_date=due,
                related_test=rem.get("related_test"),
                status=rem.get("status", "pending"),
            )
        )

    await db.flush()

    return UploadResponse(
        report_id=report.id,
        patient_id=patient.id,
        extracted_tests=len(extracted.get("tests", [])),
        risk_flags=[
            {
                "name": r.get("name"),
                "status": r.get("status"),
                "priority": r.get("priority"),
            }
            for r in risks
            if r.get("status") not in {None, "Normal", "Unknown"}
        ],
        summary=summary_obj.get("summary"),
    )
