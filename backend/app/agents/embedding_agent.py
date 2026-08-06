"""Embedding helpers + report/knowledge upsert into Qdrant."""

from __future__ import annotations

import logging
from typing import Any, Optional

from app.config import settings
from app.database.qdrant import ensure_collections, upsert_embedding
from app.services.llm import embed_texts

logger = logging.getLogger(__name__)


async def embed_and_store_report(
    *,
    report_id: str,
    patient_id: str,
    text: str,
    metadata: Optional[dict[str, Any]] = None,
) -> Optional[str]:
    """Embed report text and store in the patient_reports collection."""
    if not text.strip():
        return None
    if not settings.OPENAI_API_KEY:
        logger.warning("Skipping embeddings – no OPENAI_API_KEY")
        return None

    try:
        ensure_collections()
        vectors = await embed_texts([text[:8000]])
        payload = {
            "report_id": report_id,
            "patient_id": patient_id,
            "text": text[:4000],
            "type": "patient_report",
            **(metadata or {}),
        }
        return upsert_embedding(
            settings.QDRANT_COLLECTION_REPORTS,
            vectors[0],
            payload,
            point_id=report_id,
        )
    except Exception as exc:
        logger.error("Failed to store report embedding: %s", exc)
        return None


async def embed_and_store_knowledge(
    *,
    doc_id: str,
    title: str,
    text: str,
    source: str = "guideline",
) -> Optional[str]:
    """Embed a medical knowledge chunk into the knowledge collection."""
    if not settings.OPENAI_API_KEY:
        return None
    try:
        ensure_collections()
        vectors = await embed_texts([text[:8000]])
        payload = {
            "doc_id": doc_id,
            "title": title,
            "text": text[:4000],
            "source": source,
            "type": "medical_knowledge",
        }
        return upsert_embedding(
            settings.QDRANT_COLLECTION_KNOWLEDGE,
            vectors[0],
            payload,
            point_id=doc_id,
        )
    except Exception as exc:
        logger.error("Failed to store knowledge embedding: %s", exc)
        return None
