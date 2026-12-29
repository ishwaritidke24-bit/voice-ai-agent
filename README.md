# Shramii Voice AI Agent

Multi-agent home appliance repair confirmation, bilingual (English/Hindi/Hinglish) detail extraction, RAG FAQ/pricing, and transactional technician scheduling system built with **LangGraph**, **LangChain**, **Google Gemini**, **Pydantic v2**, **FAISS**, **PostgreSQL**, **MongoDB**, and **LangSmith**.

## Architecture
- **Calling Agent ([src/agents/calling_agent.py](file:///d:/MY%20PROJECTSZ/shramii-voice-ai-agent/src/agents/calling_agent.py)):** Outbound IVR simulation (`1` confirm, `2` cancel, `3` reschedule), invalid key retries, `NO_ANSWER`, contradiction invalidation, and persistent `do_not_call` blocking.
- **Detail Agent ([src/agents/detail_agent.py](file:///d:/MY%20PROJECTSZ/shramii-voice-ai-agent/src/agents/detail_agent.py)):** Bilingual (EN/HI/Hinglish) structured extraction with strict no-invention rules, ambiguous-time protection, safety escalation, and 10 JSONL examples in [data/extraction_examples.jsonl](file:///d:/MY%20PROJECTSZ/shramii-voice-ai-agent/data/extraction_examples.jsonl).
- **RAG Knowledge Base ([src/rag/knowledge_base.py](file:///d:/MY%20PROJECTSZ/shramii-voice-ai-agent/src/rag/knowledge_base.py)):** Separate FAISS indices for [data/faq_kb.json](file:///d:/MY%20PROJECTSZ/shramii-voice-ai-agent/data/faq_kb.json) and [data/repair_price_list.json](file:///d:/MY%20PROJECTSZ/shramii-voice-ai-agent/data/repair_price_list.json).
- **Decision Agent ([src/agents/decision_agent.py](file:///d:/MY%20PROJECTSZ/shramii-voice-ai-agent/src/agents/decision_agent.py)):** Transactional 3-technician scheduling, waiting-list backfill, double-booking prevention, and human escalation.
- **LangGraph Workflow ([src/workflow/graph.py](file:///d:/MY%20PROJECTSZ/shramii-voice-ai-agent/src/workflow/graph.py)):** Compiled `StateGraph` with conditional routing ([src/workflow/routing.py](file:///d:/MY%20PROJECTSZ/shramii-voice-ai-agent/src/workflow/routing.py)), error boundaries, and LangSmith tracing.

## Quick Start (Offline Deterministic Demo & Tests)
```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env

# Run the offline 3-minute demo (all scenarios)
.\.venv\Scripts\python.exe scripts/demo.py --scenario all

# Run the full test suite (on Windows, set FAISS_NO_AVX2=1)
$env:FAISS_NO_AVX2="1"; .\.venv\Scripts\python.exe -m pytest -v tests/
```

## Operations Dashboard (FastAPI + React/Tailwind)
The repository includes a B2B field-service dispatch dashboard connected directly to the LangGraph workflow:
1. **Start the FastAPI backend** (port `8000`):
   ```powershell
   .\.venv\Scripts\python.exe -m uvicorn src.api.app:app --reload --port 8000
   ```
2. **Start the React frontend** (in a second terminal, port `5173`):
   ```powershell
   cd frontend
   npm install
   npm run dev
   ```
3. Open `http://localhost:5173` in your browser.
   - **Offline mode (`USE_LIVE_DB=false`, default):** Works out of the box with no API keys or running databases using `DemoStateStore` and `USE_MOCK_LLM=true` (labeled `Offline Deterministic Simulation` in the UI).
   - **Live database mode (`USE_LIVE_DB=true`):** Set `USE_LIVE_DB=true`, `POSTGRES_URI`, `MONGODB_URI`, and `MONGODB_DB_NAME` in `.env`, initialize & seed once with `.\.venv\Scripts\python.exe scripts/init_db.py`, and start the backend. The app fails explicitly (`HTTP 503` / degraded `/api/health`) if PostgreSQL or MongoDB is unreachable—it never silently falls back to mock storage.
   - **Live Gemini & LangSmith:** Set `USE_MOCK_LLM=false`, `GEMINI_API_KEY`, `LANGSMITH_API_KEY`, and `LANGSMITH_TRACING=true` in `.env`.

## Database Design & Live Setup

The system separates **transactional scheduling state** from **unstructured conversation and audit records** so each database handles the workload it is built for:

### PostgreSQL — Structured, Relational, Transactional Data ([src/db/postgres.py](file:///d:/MY%20PROJECTSZ/shramii-voice-ai-agent/src/db/postgres.py))
PostgreSQL is the single source of truth for all scheduling and confirmation state because these records have strict relationships (foreign keys), check constraints, and require ACID/serializable transactions:
- **`customers`:** Customer identity, phone, address, landmark, and persistent `do_not_call` flag.
- **`technicians`:** Technician roster, specialty, and active availability status.
- **`visits`:** Scheduled service visits, appliance details, requested slot, and lifecycle status (`PENDING`, `CONFIRMED`, `SCHEDULED`, `CANCELLED`, `ESCALATED`, `NO_ANSWER`, `DO_NOT_CALL`).
- **`waiting_list`:** Prioritized standby customers (`priority`, `preferred_slot`, `status`) eligible for cancellation backfill.
- **`call_responses`:** Relational audit log of every call attempt, DTMF key pressed, validity, and outcome.
- **`final_schedule`:** Confirmed technician assignments linking `visit_id`, `technician_id`, `scheduled_date`, and `time_slot`.

### MongoDB — Flexible, Document-Based Records ([src/db/mongo.py](file:///d:/MY%20PROJECTSZ/shramii-voice-ai-agent/src/db/mongo.py))
MongoDB stores semi-structured conversation history and AI audit outputs whose shapes vary across languages, prompts, and agent paths:
- **`call_transcripts`:** Append-only turn-by-turn customer and agent utterances (preserving contradictory statements without overwriting earlier turns).
- **`extracted_details`:** Raw and validated bilingual (English/Hindi/Hinglish) LLM extraction payloads and missing-field metadata.
- **`agent_decision_logs`:** Detailed per-step agent reasoning, action taken, escalation triggers, and timestamps for auditing.

### Double-Booking Prevention Mechanism
1. **Database Unique Constraint:** `final_schedule` enforces `CONSTRAINT uq_tech_date_slot UNIQUE (technician_id, scheduled_date, time_slot)` (plus `visit_id UNIQUE`), making it impossible at the database level to book the same technician twice in the same slot on the same date.
2. **Serializable Transactions & Row Locking:** `assign_technician_slot()` and `promote_from_waitlist()` run inside `BEGIN ISOLATION LEVEL SERIALIZABLE` transactions using `SELECT ... FOR UPDATE` when checking technician availability.
3. **Decision Agent Availability Checks & Conflict Safety:** `DecisionAgent` queries actual slot availability before scheduling. If a slot is full, it never overbooks and instead returns available alternative slots for clarification/escalation. If a concurrent `UniqueViolation` or `SerializationFailure` occurs, the transaction rolls back and `DecisionAgent` returns `success=False` with human escalation—never reporting a false booking success.

### Live Database Setup
- Configure `POSTGRES_URI`, `MONGODB_URI`, `GEMINI_API_KEY`, and `LANGSMITH_API_KEY` in `.env`, then run `.\.venv\Scripts\python.exe scripts/init_db.py` once to initialize and seed 10 visits, 3 technicians, and 4 waiting-list customers.

## Documentation
- [Implementation Plan](file:///d:/MY%20PROJECTSZ/shramii-voice-ai-agent/IMPLEMENTATION_PLAN.md)
- [Assignment Test Results (All 8 Scenarios)](file:///d:/MY%20PROJECTSZ/shramii-voice-ai-agent/docs/assignment_test_results.md)
- [Verified LangSmith Traces](file:///d:/MY%20PROJECTSZ/shramii-voice-ai-agent/docs/langsmith_traces.md)
- [Demo Guide](file:///d:/MY%20PROJECTSZ/shramii-voice-ai-agent/docs/demo_guide.md)
- [One-Page Integration Design](file:///d:/MY%20PROJECTSZ/shramii-voice-ai-agent/docs/integration_design.md)
- [LangGraph Workflow, Flow Diagram & LangSmith Setup](file:///d:/MY%20PROJECTSZ/shramii-voice-ai-agent/docs/workflow.md)
