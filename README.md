# Legal AI Backend

A **production-grade multi-agent legal analysis platform** built with FastAPI.  
It processes legal case filings through a chain of specialised AI agents and returns a comprehensive, auditable analysis report.

---

## Architecture Overview

```
CaseInput (HTTP POST)
       │
       ▼
┌──────────────┐
│ Intake Agent │  — validates, cleans, normalises, extracts metadata
└──────┬───────┘
       │  NormalizedCase
       ▼
┌────────────────────────────┐
│ Legal Intelligence Agent   │  — rule engine + vector retrieval + ML scoring
└──────────────┬─────────────┘
               │  LegalAnalysisResult
               ▼
┌────────────────────────────┐
│ Fairness Supervisor Agent  │  — bias detection + fairness metrics
└──────────────┬─────────────┘
               │  FairnessReport
               ▼
┌──────────────────────┐
│     Orchestrator     │  — combines outputs, persists audit log
└──────────────────────┘
               │
               ▼
  FinalCaseAnalysisReport (HTTP response)
```

---

## Agent Descriptions

### 1. Intake Agent (`intake_agent/`)
Responsible for ingesting raw case data.  
- Validates input against Pydantic schemas  
- Normalises unicode / whitespace  
- Strips PII placeholders  
- Extracts citations, dates, section references  
- Produces a `NormalizedCase` payload  

### 2. Legal Intelligence Agent (`legal_agent/`)
Performs automated legal analysis.  
- **Rule Engine** — keyword-density scoring for 10 core legal elements  
- **Retrieval Engine** — FAISS/ChromaDB vector search for relevant precedents  
- **Knowledge Base** — curated seed precedent store  
- **ML Engine** — weighted composite risk scorer  
- Outputs `LegalAnalysisResult` with risk level and recommendations  

### 3. Fairness Supervisor Agent (`fairness_agent/`)
Monitors for bias and fairness concerns.  
- Detects protected-attribute mentions (race, gender, religion, age, disability, nationality)  
- Computes local sentiment around each attribute  
- Calculates Demographic Parity Difference (DPD) and Representation Disparity Index (RDI)  
- Z-score anomaly detection on attribute frequencies  
- Outputs `FairnessReport` with bias flags and recommendations  

### 4. Orchestrator (`orchestrator/`)
Coordinates the pipeline.  
- Sequences agent calls  
- Passes outputs between agents  
- Persists audit logs to PostgreSQL  
- Handles partial failures gracefully  
- Returns `FinalCaseAnalysisReport`  

---

## Technology Stack

| Layer | Technology |
|-------|-----------|
| Framework | FastAPI + Uvicorn |
| ORM | SQLAlchemy 2 (async) |
| Database | PostgreSQL (asyncpg) |
| Vector DB | FAISS (default) or ChromaDB |
| NLP | spaCy |
| Config | pydantic-settings + python-dotenv |
| Auth | JWT (python-jose) |
| Logging | structlog |

---

## Project Structure

```
legal-ai-backend/
├── app/
│   ├── main.py                    # FastAPI app factory
│   ├── core/
│   │   ├── config.py              # Settings from .env
│   │   ├── security.py            # JWT + password utils
│   │   ├── dependencies.py        # FastAPI DI providers
│   │   └── lifecycle.py           # Startup / shutdown hooks
│   ├── agents/
│   │   ├── base_agent.py          # Abstract base with timing + error wrapping
│   │   ├── intake_agent/          # Ingestion + normalisation
│   │   ├── legal_agent/           # Legal analysis pipeline
│   │   ├── fairness_agent/        # Bias detection + fairness metrics
│   │   └── orchestrator/          # Pipeline coordinator
│   ├── api/
│   │   ├── routes/
│   │   │   ├── case_routes.py     # /cases/* endpoints
│   │   │   └── review_routes.py   # /review/* endpoints
│   │   └── router.py              # Central router mount
│   ├── database/
│   │   ├── db.py                  # Engine + session factory
│   │   ├── models.py              # SQLAlchemy ORM models
│   │   ├── repositories.py        # Data access layer
│   │   └── migrations.py          # DB setup helpers
│   ├── memory/
│   │   ├── case_memory.py         # In-process LRU cache
│   │   ├── precedent_memory.py    # Retrieval result cache
│   │   └── agent_logs.py          # In-memory execution ring buffer
│   ├── schemas/
│   │   ├── case_schema.py         # CaseInput / CaseObject
│   │   ├── agent_response_schema.py # AgentRequest / AgentResponse
│   │   └── final_report_schema.py  # FinalCaseAnalysisReport
│   └── utils/
│       ├── file_handler.py        # Async file I/O
│       ├── logger.py              # structlog setup
│       ├── helpers.py             # UUID, datetime, clamp etc.
│       └── text_processing.py     # NLP preprocessing
├── requirements.txt
├── .env.example
└── README.md
```

---

## Installation

### Prerequisites
- Python 3.11+
- PostgreSQL 14+
- (Optional) CUDA for GPU-accelerated FAISS

### Steps

```bash
# 1. Clone the repository
git clone https://github.com/your-org/legal-ai-backend.git
cd legal-ai-backend

# 2. Create and activate virtual environment
python -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate

# 3. Install dependencies
pip install -r requirements.txt

# 4. Download spaCy model
python -m spacy download en_core_web_lg

# 5. Configure environment
cp .env.example .env
# Edit .env — fill in DATABASE_URL, SECRET_KEY, OPENAI_API_KEY etc.

# 6. Create database tables
python -m app.database.migrations create
```

---

## Environment Configuration

Copy `.env.example` to `.env` and fill in every value marked  
`# USER MUST ADD VALUE IN .env`.

| Variable | Description |
|----------|-------------|
| `DATABASE_URL` | Async PostgreSQL DSN (`postgresql+asyncpg://...`) |
| `SECRET_KEY` | JWT signing secret (use a long random string) |
| `SPACY_MODEL` | spaCy model name (`en_core_web_lg` recommended) |
| `VECTOR_DB_PATH` | File path for FAISS / ChromaDB persistence |
| `VECTOR_DB_BACKEND` | `faiss` (default) or `chroma` |
| `OPENAI_API_KEY` | OpenAI API key (optional, used for enhanced embeddings) |
| `LOG_LEVEL` | `DEBUG` / `INFO` / `WARNING` / `ERROR` |
| `LOG_FORMAT` | `json` (production) or `text` (development) |
| `APP_ENV` | `development` / `staging` / `production` |

---

## Running the Server

```bash
# Development (auto-reload)
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload

# Or via __main__
python -m app.main

# Production (4 workers)
uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 4
```

The interactive API docs are available at **http://localhost:8000/docs**  
(disabled in production — set `APP_ENV=development` to enable).

---

## API Usage Examples

### Analyze a Case

```bash
curl -X POST http://localhost:8000/api/v1/cases/analyze \
  -H "Content-Type: application/json" \
  -d '{
    "title": "Smith v. Acme Corp",
    "case_number": "2024-CV-00123",
    "jurisdiction": "California Superior Court",
    "case_type": "civil",
    "raw_text": "Plaintiff John Smith alleges that Acme Corp breached its duty of care resulting in damages exceeding $500,000. The defendant negligently failed to maintain safety standards causing direct injury to the plaintiff. This court has jurisdiction under California Civil Code section 1714.",
    "documents": []
  }'
```

### Retrieve a Case

```bash
curl http://localhost:8000/api/v1/cases/{case_id}
```

### Retrieve Case Analysis

```bash
curl http://localhost:8000/api/v1/cases/{case_id}/analysis
```

### Submit a Judicial Override

```bash
curl -X POST http://localhost:8000/api/v1/cases/{case_id}/override \
  -H "Content-Type: application/json" \
  -d '{
    "reviewer_id": "judge-001",
    "override_decision": "Dismiss — insufficient evidence of proximate causation.",
    "justification": "Plaintiff failed to demonstrate direct causal link between defendant act and harm.",
    "override_type": "full"
  }'
```

### View Audit Logs

```bash
curl "http://localhost:8000/api/v1/review/audit-logs?limit=20"
```

### View Fairness Flags

```bash
curl http://localhost:8000/api/v1/review/fairness-flags
```

---

## Key Design Principles

- **Modular** — Each agent is an independent, testable unit  
- **Auditable** — Every agent execution is logged to PostgreSQL  
- **Explainable** — Final reports include a human-readable explanation field  
- **Bias-aware** — Dedicated Fairness Agent monitors all cases  
- **Extensible** — Swap rule sets, ML models, or vector backends via config  

---

## License

MIT
