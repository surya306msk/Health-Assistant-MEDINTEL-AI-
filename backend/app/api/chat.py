"""POST /chat – patient Q&A via hybrid RAG."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database.postgres import get_db
from app.models import Patient, Report
from app.models.schemas import ChatRequest, ChatResponse
from app.services.pipeline import run_chat_pipeline

router = APIRouter()


@router.post("/chat", response_model=ChatResponse)
async def chat(request: ChatRequest, db: AsyncSession = Depends(get_db)):
    try:
        import uuid
        uuid.UUID(request.patient_id)
    except ValueError:
        raise HTTPException(400, "Invalid patient_id format. Must be a valid UUID.")

    patient = await db.get(Patient, request.patient_id)
    if not patient:
        raise HTTPException(404, "Patient not found")

    result = await db.execute(
        select(Report)
        .where(Report.patient_id == request.patient_id)
        .order_by(Report.created_at.desc())
        .limit(3)
    )
    snippets = [r.raw_text for r in result.scalars().all() if r.raw_text]

    state = await run_chat_pipeline(
        patient_id=request.patient_id,
        question=request.question,
        report_snippets=snippets,
    )

    answer = state.get("answer") or "Unable to generate an answer."

    if request.lang and request.lang.lower() not in {"en", "english"}:
        from app.services.llm import translate_text
        answer = await translate_text(answer, request.lang)

    return ChatResponse(
        answer=answer,
        sources=state.get("sources") or [],
    )
