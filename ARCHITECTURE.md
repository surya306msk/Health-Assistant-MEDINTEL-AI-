# MedIntel AI – System Architecture & Technology Stack

This document details the high-level architecture, multi-agent orchestration, data flows, and technology stack choices for the MedIntel AI platform.

---

## 1. System Flow & Data Pipeline

MedIntel AI is structured as a multi-agent system coordinating OCR, information extraction, storage, risk flagging, timeline trends, and medical summary generation.

```mermaid
graph TD
    %% Upload Pipeline
    subgraph Upload & Processing Pipeline (LangGraph Workflow)
        A[File Upload: PDF / Image / TXT] --> B[OCR Agent]
        B -->|Extract Raw Text| C[Medical Extraction Agent]
        C -->|Structured JSON| D[PostgreSQL DB]
        C -->|Structured JSON| E[Embedding Agent]
        E -->|Vector Embeddings| F[(Qdrant Vector DB)]
        C -->|Extracts| G[Risk Analysis Agent]
        G -->|Status & Priorities| H[Timeline Comparison Agent]
        H -->|Historical Merged Trends| I[Doctor Summary Agent]
        I -->|Summaries & Recommendations| J[Reminder Agent]
        J -->|Reminders & Scheduled Tests| D
    end

    %% User Interactions
    subgraph UI & Client Interactions (Next.js Application)
        Client[Web Dashboard] -->|1. Uploads Report| UploadAPI[FastAPI Upload Router]
        UploadAPI -->|Triggers Pipeline| A
        Client -->|2. Visualizes Trends| TrendAPI[FastAPI Timeline Router]
        TrendAPI -->|Reads Patient History| D
        Client -->|3. Patient Q&A| ChatAPI[FastAPI Chat Router]
    end

    %% Chat & RAG Workflow
    subgraph Q&A / RAG Workflow (LangGraph Chat Graph)
        ChatAPI -->|Query| RAG[RAG Agent]
        F -->|Retrieve Similar Snippets| RAG
        D -->|Retrieve Patient Profile| RAG
        RAG -->|Structured Context + Prompt| LLM[LLM Engine: GPT-4o]
        LLM -->|Grounded Answer| ChatAPI
    end
```

---

## 2. Technology Stack Comparison

The table below highlights the selected technologies, the alternatives considered, and the key architectural reasons for the decisions:

| Layer | Selected Technology | Alternatives Considered | Key Architectural Rationale |
| --- | --- | --- | --- |
| `Backend Framework` | FastAPI + Uvicorn | Django, Flask | FastAPI provides native asynchronous support which is essential for non-blocking concurrent LLM calls and agent pipelines. It also auto-generates OpenAPI documentations and implements strict Pydantic type validation. |
| `Agent Orchestration` | LangGraph | LangChain Chains, AutoGen | LangGraph models the multi-step system as a Directed Acyclic Graph (DAG) with explicit state management. This prevents unpredictable agent loops and guarantees structured transitions from OCR to Extraction, Risk analysis, and Summary. |
| `Relational Database` | PostgreSQL (SQLAlchemy / asyncpg) | MongoDB, MySQL | Medical records require strict schema enforcement and strong relational integrity. Postgres handles relational joins, transactions, and historical data queries efficiently. |
| `Vector Database` | Qdrant | Pinecone, PGVector | Qdrant provides rapid similarity searches with advanced payload filtering. This allows filtering context by patient_id at the database level, ensuring patient reports are never cross-contaminated during Retrieval-Augmented Generation (RAG). |
| `Optical Character Recognition` | PaddleOCR & PyMuPDF (fitz) | Tesseract OCR, Cloud Vision API | PyMuPDF serves as a fast-path text extractor for selectable PDFs. For scanned files/images, PaddleOCR runs locally on-premise without sending patient data to external APIs, ensuring privacy while offering superior recognition of tabular medical grids. |
| `Frontend Dashboard` | Next.js 15 (React 19, TS) + Recharts | Vite SPA, Chart.js | Next.js supports App Routing and seamless page transitions, while Recharts provides modular, responsive React-native SVG graphics for rendering clean, interactive longitudinal medical charts. |

---

## 3. End-to-End Pipeline Execution

When a medical document is uploaded, the background processing pipeline runs sequentially through these steps:

1. `OCR Processing` (ocr_agent.py)
   Determines if the document has a selectable text layer. If yes, it parses the PDF stream instantly using PyMuPDF. If no, it converts pages to image buffers and triggers local PaddleOCR parsing.

2. `Entity & Lab Extraction` (extraction_agent.py)
   Sends the raw text to GPT-4o with strict JSON instructions. The model extracts patient details, report dates, and all lab parameters (names, numerical values, units, reference ranges).

3. `Knowledge Vector Storage` (embedding_agent.py)
   Embeds the text blocks via OpenAI text-embedding-3-small and registers them into Qdrant for semantic search lookup.

4. `Clinical Range Analysis` (risk_agent.py)
   Parses reference ranges and compares values using rule-based metrics to flag tests as Normal, Low, High, or Critical.

5. `Timeline Historical Merge` (comparison_agent.py)
   Pulls past data for the patient from PostgreSQL, aligns the new readings chronologically, and calculates delta trends over time.

6. `Summary & Reminders` (summary_agent.py & reminder_agent.py)
   Synthesizes a structured clinical summary for medical staff, and logs automated reminders (e.g., retest dates) based on abnormal findings.
