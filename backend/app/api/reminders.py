"""GET & POST endpoints for managing patient follow-up reminders."""

from __future__ import annotations

from typing import Any
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.database.postgres import get_db
from app.models import Reminder

router = APIRouter()


@router.get("/reminders")
async def get_reminders(patient_id: str, db: AsyncSession = Depends(get_db)) -> list[dict[str, Any]]:
    stmt = select(Reminder).where(Reminder.patient_id == patient_id).order_by(Reminder.created_at.desc())
    res = await db.execute(stmt)
    reminders = res.scalars().all()
    return [
        {
            "id": r.id,
            "patient_id": r.patient_id,
            "message": r.message,
            "due_date": r.due_date.isoformat() if r.due_date else None,
            "related_test": r.related_test,
            "status": r.status,
            "created_at": r.created_at.isoformat(),
        }
        for r in reminders
    ]


@router.post("/reminders/{reminder_id}/toggle")
async def toggle_reminder(reminder_id: str, db: AsyncSession = Depends(get_db)) -> dict[str, str]:
    reminder = await db.get(Reminder, reminder_id)
    if not reminder:
        raise HTTPException(404, "Reminder not found")
        
    reminder.status = "completed" if reminder.status == "pending" else "pending"
    await db.commit()
    return {"status": "success", "new_status": reminder.status}
