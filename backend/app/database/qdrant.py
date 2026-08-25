"""Qdrant vector database client helpers."""

from typing import Any, Optional
from uuid import uuid4

from qdrant_client import QdrantClient
from qdrant_client.http import models as qmodels

from app.config import settings

_client: Optional[QdrantClient] = None


def get_qdrant() -> QdrantClient:
    global _client
    if _client is None:
        _client = QdrantClient(
            url=settings.qdrant_url,
            api_key=settings.QDRANT_API_KEY,
            prefer_grpc=False,
        )
    return _client


def ensure_collections(vector_size: int = 1536) -> None:
    client = get_qdrant()

    for name in (
        settings.QDRANT_COLLECTION_REPORTS,
        settings.QDRANT_COLLECTION_KNOWLEDGE,
    ):
        existing = [c.name for c in client.get_collections().collections]

        if name not in existing:
            client.create_collection(
                collection_name=name,
                vectors_config=qmodels.VectorParams(
                    size=vector_size,
                    distance=qmodels.Distance.COSINE,
                ),
            )

    # Required for patient-specific filtering in RAG
    client.create_payload_index(
        collection_name=settings.QDRANT_COLLECTION_REPORTS,
        field_name="patient_id",
        field_schema=qmodels.PayloadSchemaType.KEYWORD,
    )

    # Required for report-level deletion
    client.create_payload_index(
        collection_name=settings.QDRANT_COLLECTION_REPORTS,
        field_name="report_id",
        field_schema=qmodels.PayloadSchemaType.KEYWORD,
    )

def upsert_embedding(
    collection: str,
    vector: list[float],
    payload: dict[str, Any],
    point_id: Optional[str] = None,
) -> str:
    client = get_qdrant()
    pid = str(uuid4())
    client.upsert(
        collection_name=collection,
        points=[
            qmodels.PointStruct(
                id=pid,
                vector=vector,
                payload=payload,
            )
        ],
    )
    return pid


def delete_report_embedding(report_id: str) -> None:
    """Delete all Qdrant report points belonging to a report."""
    client = get_qdrant()

    client.delete(
        collection_name=settings.QDRANT_COLLECTION_REPORTS,
        points_selector=qmodels.FilterSelector(
            filter=qmodels.Filter(
                must=[
                    qmodels.FieldCondition(
                        key="report_id",
                        match=qmodels.MatchValue(value=report_id),
                    )
                ]
            )
        ),
    )


def delete_patient_embeddings(patient_id: str) -> None:
    """Delete all Qdrant report points belonging to a patient."""
    client = get_qdrant()

    client.delete(
        collection_name=settings.QDRANT_COLLECTION_REPORTS,
        points_selector=qmodels.FilterSelector(
            filter=qmodels.Filter(
                must=[
                    qmodels.FieldCondition(
                        key="patient_id",
                        match=qmodels.MatchValue(value=patient_id),
                    )
                ]
            )
        ),
    )


def search_similar(
    collection: str,
    vector: list[float],
    limit: int = 5,
    query_filter: Optional[qmodels.Filter] = None,
) -> list[dict[str, Any]]:
    client = get_qdrant()
    results = client.search(
        collection_name=collection,
        query_vector=vector,
        limit=limit,
        query_filter=query_filter,
        with_payload=True,
    )
    return [
        {
            "id": str(r.id),
            "score": r.score,
            "payload": r.payload or {},
        }
        for r in results
    ]
