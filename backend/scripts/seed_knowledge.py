"""Seed a few medical knowledge chunks into Qdrant (optional)."""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path
from uuid import uuid4

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.agents.embedding_agent import embed_and_store_knowledge
from app.agents.rag_agent import SEED_KNOWLEDGE
from app.database.qdrant import ensure_collections


async def main() -> None:
    ensure_collections()
    for item in SEED_KNOWLEDGE:
        doc_id = str(uuid4())
        await embed_and_store_knowledge(
            doc_id=doc_id,
            title=item["title"],
            text=item["text"],
            source=item["source"],
        )
        print(f"Seeded: {item['title']}")
    print("Done.")


if __name__ == "__main__":
    asyncio.run(main())
