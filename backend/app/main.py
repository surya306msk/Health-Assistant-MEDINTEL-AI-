"""MedIntel AI – FastAPI application entrypoint."""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import chat, reports, summary, timeline, upload, admin, reminders
from app.config import settings
from app.database.postgres import init_db


@asynccontextmanager
async def lifespan(_app: FastAPI):
    await init_db()
    yield


app = FastAPI(
    title=settings.APP_NAME,
    description=(
        "Multi-agent medical report intelligence platform. "
        "Assists clinicians and patients with extraction, summarization, "
        "trend analysis, and retrieval of authoritative information. "
        "Not for diagnosis or prescribing treatment."
    ),
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(upload.router, prefix="/api", tags=["Upload"])
app.include_router(reports.router, prefix="/api", tags=["Reports"])
app.include_router(chat.router, prefix="/api", tags=["Chat"])
app.include_router(timeline.router, prefix="/api", tags=["Timeline"])
app.include_router(summary.router, prefix="/api", tags=["Summary"])
app.include_router(admin.router, prefix="/api", tags=["Admin"])
app.include_router(reminders.router, prefix="/api", tags=["Reminders"])


@app.get("/health")
async def health():
    return {"status": "ok", "service": settings.APP_NAME}
