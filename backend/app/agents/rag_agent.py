"""Knowledge / RAG Agent – retrieve trusted medical context for answers."""

from __future__ import annotations

import logging
from typing import Any

from qdrant_client.http import models as qmodels

from app.config import settings
from app.database.qdrant import search_similar
from app.services.llm import chat_completion, embed_texts

logger = logging.getLogger(__name__)

# Seed knowledge used when Qdrant is empty / offline (educational only).
SEED_KNOWLEDGE: list[dict[str, str]] = [
    {
        "title": "Hemoglobin",
        "source": "General clinical reference",
        "text": (
            "Hemoglobin is the oxygen-carrying protein in red blood cells. "
            "Typical adult reference ranges are roughly 13–17 g/dL for males "
            "and 12–15 g/dL for females (lab-specific ranges vary). Low values "
            "may relate to anemia; interpretation requires a clinician."
        ),
    },
    {
        "title": "Blood glucose",
        "source": "American Diabetes Association (educational summary)",
        "text": (
            "Fasting plasma glucose is often considered normal below about "
            "100 mg/dL; 100–125 mg/dL may indicate impaired fasting glucose; "
            "126 mg/dL or higher on more than one occasion can be consistent "
            "with diabetes. Always confirm with a healthcare provider."
        ),
    },
    {
        "title": "HbA1c",
        "source": "CDC / clinical education summary",
        "text": (
            "HbA1c reflects average blood glucose over ~2–3 months. "
            "Below 5.7% is often considered normal; 5.7–6.4% prediabetes; "
            "6.5% or higher may indicate diabetes. Retesting intervals and "
            "targets are individualized by clinicians."
        ),
    },
    {
        "title": "Vitamin D",
        "source": "NIH ODS educational summary",
        "text": (
            "Serum 25-hydroxyvitamin D is commonly used to assess vitamin D "
            "status. Deficiency definitions vary by organization. Follow-up "
            "testing intervals are determined by a clinician."
        ),
    },
]


def _seed_search(question: str, limit: int = 3) -> list[dict[str, Any]]:
    q = question.lower()
    scored = []
    for item in SEED_KNOWLEDGE:
        score = sum(1 for tok in item["title"].lower().split() if tok in q)
        score += sum(1 for tok in q.split() if tok in item["text"].lower())
        if score:
            scored.append((score, item))
    scored.sort(key=lambda x: x[0], reverse=True)
    return [
        {
            "score": float(s),
            "payload": {"title": i["title"], "text": i["text"], "source": i["source"]},
        }
        for s, i in scored[:limit]
    ]


async def retrieve_knowledge(question: str, limit: int = 4) -> list[dict[str, Any]]:
    """Retrieve medical knowledge chunks relevant to a question."""
    if settings.OPENAI_API_KEY:
        try:
            vectors = await embed_texts([question])
            hits = search_similar(
                settings.QDRANT_COLLECTION_KNOWLEDGE,
                vectors[0],
                limit=limit,
            )
            if hits:
                return hits
        except Exception as exc:
            logger.warning("Qdrant knowledge search failed: %s", exc)
    return _seed_search(question, limit=limit)


async def retrieve_patient_context(
    question: str,
    patient_id: str,
    limit: int = 4,
) -> list[dict[str, Any]]:
    """Retrieve patient report chunks filtered by patient_id."""
    if not settings.OPENAI_API_KEY:
        return []
    try:
        vectors = await embed_texts([question])
        filt = qmodels.Filter(
            must=[
                qmodels.FieldCondition(
                    key="patient_id",
                    match=qmodels.MatchValue(value=patient_id),
                )
            ]
        )
        return search_similar(
            settings.QDRANT_COLLECTION_REPORTS,
            vectors[0],
            limit=limit,
            query_filter=filt,
        )
    except Exception as exc:
        logger.warning("Patient context search failed: %s", exc)
        return []


async def answer_with_rag(
    question: str,
    patient_id: str,
    report_snippets: list[str] | None = None,
) -> dict[str, Any]:
    """Hybrid RAG: patient history + medical knowledge → grounded answer."""
    knowledge_hits = await retrieve_knowledge(question)
    report_hits = await retrieve_patient_context(question, patient_id)

    knowledge_blocks = [
        f"[{h['payload'].get('source', 'source')}] {h['payload'].get('text', '')}"
        for h in knowledge_hits
    ]
    report_blocks = [
        h["payload"].get("text", "") for h in report_hits if h.get("payload")
    ]
    if report_snippets:
        report_blocks.extend(report_snippets)

    context = "PATIENT REPORT CONTEXT:\n" + (
        "\n---\n".join(report_blocks) if report_blocks else "(none available)"
    )
    context += "\n\nMEDICAL KNOWLEDGE:\n" + (
        "\n---\n".join(knowledge_blocks) if knowledge_blocks else "(none available)"
    )

    system = (
        "You are MedIntel AI, a medical information assistant. "
        "Answer using ONLY the provided context when possible. "
        "Do not diagnose or prescribe. If values look abnormal, advise "
        "consulting a healthcare provider. Cite sources when present."
    )
    user = f"{context}\n\nQUESTION: {question}"

    fallback_answer = (
        "I can answer more accurately once an LLM API key is configured. "
        "Based on available educational notes:\n\n"
        + ("\n".join(knowledge_blocks[:2]) if knowledge_blocks else "No knowledge retrieved.")
        + "\n\nPlease consult your healthcare provider for personal medical advice."
    )

    if settings.OPENAI_API_KEY:
        try:
            answer = await chat_completion(system=system, user=user, temperature=0.2)
        except Exception as exc:
            logger.warning("LLM chat completion failed, using fallback: %s", exc)
            answer = fallback_answer
    else:
        answer = fallback_answer

    sources = []
    for h in knowledge_hits:
        src = h["payload"].get("source") or h["payload"].get("title")
        if src and src not in sources:
            sources.append(src)

    return {"answer": answer, "sources": sources}
