"""LangGraph orchestration for report processing and Q&A flows."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any, Optional, TypedDict

from langgraph.graph import END, StateGraph

from app.agents.comparison_agent import analyze_timeline
from app.agents.embedding_agent import embed_and_store_report
from app.agents.extraction_agent import extract_medical_data
from app.agents.ocr_agent import run_ocr
from app.agents.rag_agent import answer_with_rag
from app.agents.reminder_agent import generate_reminders
from app.agents.risk_agent import analyze_risks
from app.agents.summary_agent import generate_doctor_summary

logger = logging.getLogger(__name__)


class ReportState(TypedDict, total=False):
    file_path: str
    patient_id: str
    report_id: str
    ocr_text: str
    extracted: dict[str, Any]
    risks: list[dict[str, Any]]
    timeline: list[dict[str, Any]]
    history: list[dict[str, Any]]
    summary: dict[str, Any]
    reminders: list[dict[str, Any]]
    embedding_id: Optional[str]
    error: Optional[str]


class ChatState(TypedDict, total=False):
    patient_id: str
    question: str
    report_snippets: list[str]
    answer: str
    sources: list[str]
    error: Optional[str]


async def node_ocr(state: ReportState) -> ReportState:
    if state.get("ocr_text"):
        return state
    text = run_ocr(state["file_path"])
    return {**state, "ocr_text": text}


async def node_extract(state: ReportState) -> ReportState:
    if state.get("extracted"):
        return state
    extracted = await extract_medical_data(state.get("ocr_text", ""))
    return {**state, "extracted": extracted}


async def node_embed(state: ReportState) -> ReportState:
    emb_id = await embed_and_store_report(
        report_id=state.get("report_id") or "pending",
        patient_id=state.get("patient_id") or "unknown",
        text=state.get("ocr_text", ""),
        metadata={"file_path": state.get("file_path")},
    )
    return {**state, "embedding_id": emb_id}


async def node_risk(state: ReportState) -> ReportState:
    tests = (state.get("extracted") or {}).get("tests", [])
    risks = await analyze_risks(tests)
    return {**state, "risks": risks}


async def node_timeline(state: ReportState) -> ReportState:
    history = list(state.get("history") or [])
    # Include current extraction in timeline view
    extracted = state.get("extracted") or {}
    report_date = extracted.get("date")
    for t in extracted.get("tests", []):
        history.append(
            {
                "test_name": t.get("name"),
                "value": t.get("value"),
                "unit": t.get("unit"),
                "report_date": report_date,
            }
        )
    # Merge risk status onto current tests
    risk_map = {r["name"]: r for r in state.get("risks") or []}
    for row in history:
        if row.get("test_name") in risk_map and not row.get("status"):
            row["status"] = risk_map[row["test_name"]].get("status")
    timeline = analyze_timeline(history)
    return {**state, "timeline": timeline}


async def node_summary(state: ReportState) -> ReportState:
    patient_id = state.get("patient_id")
    patient_name = None
    if patient_id:
        from app.database.postgres import AsyncSessionLocal
        from app.models import Patient
        async with AsyncSessionLocal() as session:
            db_patient = await session.get(Patient, patient_id)
            if db_patient:
                patient_name = db_patient.name

    if not patient_name:
        patient_name = (state.get("extracted") or {}).get("patient")

    summary = await generate_doctor_summary(
        risks=state.get("risks") or [],
        trends=state.get("timeline"),
        patient_name=patient_name,
    )
    
    extracted_date_str = (state.get("extracted") or {}).get("date")
    from_date = None
    if extracted_date_str:
        from app.api.upload import _parse_date
        from_date = _parse_date(extracted_date_str)
        
    reminders = generate_reminders(state.get("risks") or [], from_date=from_date)
    return {**state, "summary": summary, "reminders": reminders}


def build_report_graph():
    graph = StateGraph(ReportState)
    graph.add_node("ocr", node_ocr)
    graph.add_node("extract", node_extract)
    graph.add_node("embed", node_embed)
    graph.add_node("risk", node_risk)
    graph.add_node("analyze_timeline", node_timeline)
    graph.add_node("generate_summary", node_summary)

    graph.set_entry_point("ocr")
    graph.add_edge("ocr", "extract")
    graph.add_edge("extract", "embed")
    graph.add_edge("embed", "risk")
    graph.add_edge("risk", "analyze_timeline")
    graph.add_edge("analyze_timeline", "generate_summary")
    graph.add_edge("generate_summary", END)
    return graph.compile()


async def node_answer(state: ChatState) -> ChatState:
    result = await answer_with_rag(
        question=state["question"],
        patient_id=state["patient_id"],
        report_snippets=state.get("report_snippets"),
    )
    return {
        **state,
        "answer": result["answer"],
        "sources": result.get("sources") or [],
    }


def build_chat_graph():
    graph = StateGraph(ChatState)
    graph.add_node("generate_answer", node_answer)
    graph.set_entry_point("generate_answer")
    graph.add_edge("generate_answer", END)
    return graph.compile()


_report_graph = None
_chat_graph = None


def get_report_graph():
    global _report_graph
    if _report_graph is None:
        _report_graph = build_report_graph()
    return _report_graph


def get_chat_graph():
    global _chat_graph
    if _chat_graph is None:
        _chat_graph = build_chat_graph()
    return _chat_graph


async def run_report_pipeline(
    *,
    file_path: str | Path,
    patient_id: str,
    report_id: str,
    history: list[dict[str, Any]] | None = None,
    ocr_text: str | None = None,
    extracted: dict[str, Any] | None = None,
) -> ReportState:
    """Execute the full OCR → summary LangGraph pipeline."""
    graph = get_report_graph()
    initial: ReportState = {
        "file_path": str(file_path),
        "patient_id": patient_id,
        "report_id": report_id,
        "history": history or [],
    }
    if ocr_text is not None:
        initial["ocr_text"] = ocr_text
    if extracted is not None:
        initial["extracted"] = extracted
    return await graph.ainvoke(initial)


async def run_chat_pipeline(
    *,
    patient_id: str,
    question: str,
    report_snippets: list[str] | None = None,
) -> ChatState:
    graph = get_chat_graph()
    initial: ChatState = {
        "patient_id": patient_id,
        "question": question,
        "report_snippets": report_snippets or [],
    }
    return await graph.ainvoke(initial)
