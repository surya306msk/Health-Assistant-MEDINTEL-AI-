# MedIntel AI – Multi-Agent Medical Report Intelligence Platform

Production-oriented multi-agent system that extracts information from medical reports, compares historical records, flags abnormal trends, answers patient questions with RAG, and generates doctor-ready summaries.

> **Responsible AI:** Assists clinicians and patients. Does **not** diagnose diseases or prescribe treatments.

## One-line resume description

Built a production-grade multi-agent AI system that extracts information from medical reports, compares historical records, identifies abnormal trends, answers patient questions using RAG, and autonomously generates doctor-ready summaries.

## Architecture

```text
Upload (PDF/Image)
    → OCR Agent (PaddleOCR + PyMuPDF)
    → Medical Extraction Agent (LLM → JSON)
    → PostgreSQL
    → Embedding Agent → Qdrant
    → Risk Analysis Agent
    → Timeline Comparison Agent
    → Doctor Summary Generator
    → Reminder Agent

Q&A graph:
Question → Retrieve reports + medical knowledge → Grounded answer
```

Orchestration is implemented with **LangGraph** in `backend/app/services/pipeline.py`.

## Project structure

```text
health_assistant/
├── backend/
│   ├── app/
│   │   ├── agents/          # OCR, extraction, RAG, risk, timeline, summary, reminder
│   │   ├── api/             # FastAPI routers
│   │   ├── database/        # PostgreSQL + Qdrant
│   │   ├── models/          # ORM + Pydantic schemas
│   │   ├── services/        # LLM client + LangGraph pipelines
│   │   ├── config.py
│   │   └── main.py
│   ├── scripts/
│   ├── tests/
│   ├── Dockerfile
│   └── requirements.txt
├── frontend/                # Next.js UI
├── kubernetes/
├── evaluation/
├── samples/
├── docker-compose.yml
└── README.md
```

## Quick start

### 1. Environment

```bash
cp .env.example .env
# Set OPENAI_API_KEY for LLM extraction, embeddings, and chat
```

### 2. Infrastructure

```bash
docker compose up -d postgres qdrant
```

### 3. Backend

```bash
cd backend
python -m venv .venv

# Windows PowerShell
.\.venv\Scripts\Activate.ps1

pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

API docs: http://localhost:8000/docs

### 4. Frontend

```bash
cd frontend
cp .env.local.example .env.local
npm install
npm run dev
```

UI: http://localhost:3000

### Full stack with Docker

```bash
docker compose up --build
```

## APIs

| Method | Path | Purpose |
|--------|------|---------|
| `POST` | `/api/upload` | Upload report → multi-agent pipeline |
| `GET` | `/api/reports/{patient_id}` | Report history |
| `POST` | `/api/chat` | Patient Q&A (hybrid RAG) |
| `GET` | `/api/timeline?patient_id=` | Lab trends |
| `GET` | `/api/summary?patient_id=` | Doctor summary |
| `GET` | `/health` | Health check |

### Upload example (curl)

```bash
curl -X POST http://localhost:8000/api/upload \
  -F "file=@samples/sample_lab_report.txt" \
  -F "patient_name=John Doe"
```

> Note: Prefer PDF/image uploads; the sample `.txt` is for extraction demos. Convert to PDF or paste into an image for OCR path testing.

## Agents

| Agent | File | Role |
|-------|------|------|
| OCR | `agents/ocr_agent.py` | PDF/image → text |
| Extraction | `agents/extraction_agent.py` | Text → structured JSON |
| Embedding | `agents/embedding_agent.py` | Vectors → Qdrant |
| RAG / Knowledge | `agents/rag_agent.py` | Hybrid retrieval + answers |
| Risk | `agents/risk_agent.py` | Normal / Low / High / Critical |
| Timeline | `agents/comparison_agent.py` | Longitudinal trends |
| Summary | `agents/summary_agent.py` | Doctor-ready brief |
| Reminder | `agents/reminder_agent.py` | Retest suggestions |

Without `OPENAI_API_KEY`, the system still runs with **heuristic extraction**, **rule-based risk**, **seed knowledge**, and **template summaries** — useful for local demos.

## Phase roadmap

1. FastAPI + upload + OCR + store text  
2. LLM extraction + PostgreSQL  
3. Qdrant + RAG Q&A  
4. LangGraph + risk + timeline + summary  
5. Next.js UI + charts + Docker  
6. Kubernetes + CI/CD + Langfuse + DeepEval  

Phases 1–5 are scaffolded in this repo. Phase 6 stubs live under `kubernetes/`, `.github/workflows/`, and `evaluation/`.

## Tests

```bash
cd backend
pytest -q tests/test_risk_and_timeline.py
```

## Recruiter highlights

- Multi-agent **LangGraph** orchestration (not a single chatbot)
- Hybrid retrieval (patient reports + medical guidelines)
- Longitudinal memory in Postgres + Qdrant
- Trend charts + automated reminders
- Doctor summaries + patient-friendly Q&A
- Docker / Kubernetes / GitHub Actions foundations
- Evaluation stub for DeepEval / Langfuse

## License

MIT — for portfolio / educational use. Not a medical device.
