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


def upsert_embedding(
    collection: str,
    vector: list[float],
    payload: dict[str, Any],
    point_id: Optional[str] = None,
) -> str:
    client = get_qdrant()
    pid = point_id or str(uuid4())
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
