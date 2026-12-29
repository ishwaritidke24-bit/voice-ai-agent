# Shramii Voice AI Agent

Multi-agent home appliance repair confirmation, bilingual (English/Hindi/Hinglish) detail extraction, RAG FAQ/pricing, and transactional technician scheduling system built with **LangGraph**, **LangChain**, **Google Gemini**, **Pydantic v2**, **FAISS**, **PostgreSQL**, **MongoDB**, and **LangSmith**.

## Demo Video

- [Watch 3-Minute Project Demo](https://drive.google.com/file/d/1O_O7z0i5EoLE4yRRT5AF3dZeyntPE1E-/view?usp=sharing)

---

## 1. Project Overview

Home appliance repair teams lose technician hours when customers are unavailable, cancel last minute, or provide unclear details at the door. **Shramii Voice AI Agent** automates outbound confirmation calls for tomorrow's dispatch across **10 scheduled visits**, **3 technicians**, and **4 waiting-list customers**—collecting missing repair details in English, Hindi, or Hinglish, backfilling cancelled slots from the waiting list, preventing double-bookings, and escalating unsafe or ambiguous cases to human dispatchers.

## 2. Key Features

- **Outbound IVR Call Simulation (`Calling Agent`):** Supports `1` (Confirm), `2` (Cancel), `3` (Reschedule), invalid keypad retries, `NO_ANSWER` tracking, contradiction invalidation (e.g., pressing `1` then saying *"Actually, I will not be home"*), and persistent `do_not_call` blocking.
- **Bilingual Detail Extraction (`Detail Agent`):** Extracts `appliance_problem`, `address_landmark`, and `preferred_time_slot` from English, Hindi, and Hinglish text with strict no-invention rules—missing or ambiguous times stay `null` and trigger clarification.
- **Grounded RAG FAQ & Pricing (`FAISS`):** Separate local vector stores for appliance FAQs and repair price estimates; unknown repair costs or unsupported appliances escalate instead of fabricating answers.
- **Transactional Scheduling & Backfill (`Decision Agent`):** Allocates 3 technicians across 4 daily service windows, automatically promotes eligible waiting-list customers on cancellation, blocks overbooking, and records a one-line `decision_reason` for every decision.
- **Operations Dispatch Dashboard:** React + FastAPI operations console with Overview, Technician Schedule, Process a Request (Call Simulator), Workflow Monitor, Needs Attention queue, and Activity log.

## 3. Technology Stack

- **Orchestration & Tracing:** LangGraph (`StateGraph`), LangChain, LangSmith
- **LLM & Embeddings:** Google Gemini (`GEMINI_MODEL`, `GEMINI_EMBEDDING_MODEL` via `.env`) + deterministic offline mock mode
- **Validation & RAG:** Pydantic v2, local FAISS vector stores
- **Databases:** PostgreSQL (transactional scheduling state) & MongoDB (transcripts, extractions, decision logs)
- **Backend & Frontend:** Python, FastAPI, Uvicorn, React, TypeScript, Vite, Tailwind CSS

## 4. System Architecture & Database Design

The system separates **transactional scheduling state** from **unstructured conversation and audit records** so each database handles the workload it is built for:

### Three-Agent Orchestration
- **Calling Agent (`src/agents/calling_agent.py`):** Simulates outbound IVR calls, handles keypad retries, `NO_ANSWER`, contradictory responses, and persistent `do_not_call` opt-outs.
- **Detail Agent (`src/agents/detail_agent.py`):** Performs bilingual (EN/HI/Hinglish) structured extraction with strict no-invention rules, safety-hazard detection, and RAG FAQ/pricing lookup (`src/rag/knowledge_base.py`).
- **Decision Agent (`src/agents/decision_agent.py`):** Executes transactional 3-technician scheduling, waiting-list backfill, double-booking prevention, and human escalation.

### PostgreSQL — Structured, Relational, Transactional Data (`src/db/postgres.py`)
PostgreSQL is the single source of truth for all scheduling and confirmation state because these records have strict relationships (foreign keys), check constraints, and require ACID/serializable transactions:
- **`customers`:** Customer identity, phone, address, landmark, and persistent `do_not_call` flag.
- **`technicians`:** Technician roster, specialty, and active availability status.
- **`visits`:** Scheduled service visits, appliance details, requested slot, and lifecycle status (`PENDING`, `CONFIRMED`, `SCHEDULED`, `CANCELLED`, `ESCALATED`, `NO_ANSWER`, `DO_NOT_CALL`).
- **`waiting_list`:** Prioritized standby customers (`priority`, `preferred_slot`, `status`) eligible for cancellation backfill.
- **`call_responses`:** Relational audit log of every call attempt, DTMF key pressed, validity, and outcome.
- **`final_schedule`:** Confirmed technician assignments linking `visit_id`, `technician_id`, `scheduled_date`, and `time_slot`.

### MongoDB — Flexible, Document-Based Records (`src/db/mongo.py`)
MongoDB stores semi-structured conversation history and AI audit outputs whose shapes vary across languages, prompts, and agent paths:
- **`call_transcripts`:** Append-only turn-by-turn customer and agent utterances (preserving contradictory statements without overwriting earlier turns).
- **`extracted_details`:** Raw and validated bilingual (English/Hindi/Hinglish) LLM extraction payloads and missing-field metadata.
- **`agent_decision_logs`:** Detailed per-step agent reasoning, action taken, escalation triggers, and timestamps for auditing.

### Double-Booking Prevention Mechanism
1. **Database Unique Constraint:** `final_schedule` enforces `CONSTRAINT uq_tech_date_slot UNIQUE (technician_id, scheduled_date, time_slot)` (plus `visit_id UNIQUE`), making it impossible at the database level to book the same technician twice in the same slot on the same date.
2. **Serializable Transactions & Row Locking:** `assign_technician_slot()` and `promote_from_waitlist()` run inside `BEGIN ISOLATION LEVEL SERIALIZABLE` transactions using `SELECT ... FOR UPDATE` when checking technician availability.
3. **Decision Agent Availability Checks & Conflict Safety:** `DecisionAgent` queries actual slot availability before scheduling. If a slot is full, it never overbooks and instead returns available alternative slots for clarification/escalation. If a concurrent `UniqueViolation` or `SerializationFailure` occurs, the transaction rolls back and `DecisionAgent` returns `success=False` with human escalation—never reporting a false booking success.

## 5. Workflow Diagram

The compiled `StateGraph` in `src/workflow/graph.py` connects the agents with deterministic routing rules in `src/workflow/routing.py` (see [docs/workflow.md](docs/workflow.md)):

```mermaid
flowchart TD
    START([START]) --> CALL[calling_agent]
    CALL --> RC{route_after_calling}
    RC -- "CONFIRMED (with text) / RESCHEDULE_REQUESTED" --> DETAIL[detail_agent]
    RC -- "CANCELLED / CONFIRMED (no text)" --> DECISION[decision_agent]
    RC -- "INVALID_MAX_RETRIES / contradiction / error" --> HANDOFF[human_handoff]
    RC -- "NO_ANSWER / DO_NOT_CALL" --> END_NODE([END])

    DETAIL --> RD{route_after_detail}
    RD -- "safety / unsupported / ambiguous / missing / unknown_cost" --> HANDOFF
    RD -- "valid complete details" --> DECISION

    DECISION --> RDEC{route_after_decision}
    RDEC -- "escalation_required or error" --> HANDOFF
    RDEC -- "scheduled / backfilled / cancelled" --> END_NODE
    HANDOFF --> END_NODE
```

## 6. Integration Design

The one-page booking platform integration design—covering telephony webhooks, CRM/escalation APIs, PostgreSQL & MongoDB schemas, RAG grounding, LangSmith observability, and idempotency/failure handling—is documented in [docs/integration_design.md](docs/integration_design.md).

## 7. Setup and Installation

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env

# Install frontend dependencies
cd frontend
npm install
cd ..
```

- **Offline Mode (default in `.env.example`):** `USE_LIVE_DB=false` and `USE_MOCK_LLM=true` work out of the box with no external databases or API keys.
- **Live Mode (optional):** Set `USE_LIVE_DB=true`, `POSTGRES_URI`, `MONGODB_URI`, `MONGODB_DB_NAME`, `USE_MOCK_LLM=false`, `GEMINI_API_KEY`, `LANGSMITH_TRACING=true`, and `LANGSMITH_API_KEY` in `.env`, then initialize and seed once with `.\.venv\Scripts\python.exe scripts/init_db.py`.

## 8. Running the Project

### CLI Demo & Automated Tests
```powershell
# Run the offline 3-minute CLI demo (all scenarios)
.\.venv\Scripts\python.exe scripts/demo.py --scenario all

# Run the full backend test suite (set FAISS_NO_AVX2=1 on Windows)
$env:FAISS_NO_AVX2="1"; .\.venv\Scripts\python.exe -m pytest -v tests/
```

### Operations Dashboard (FastAPI + React)
1. **Start the FastAPI backend** (port `8000`):
   ```powershell
   .\.venv\Scripts\python.exe -m uvicorn src.api.app:app --reload --port 8000
   ```
2. **Start the React frontend** (in a second terminal, port `5173`):
   ```powershell
   cd frontend
   npm run dev
   ```
3. Open `http://localhost:5173` in your browser.

## 9. Test Results – All 8 Test Cases

All eight mandatory assignment scenarios run end-to-end through the compiled LangGraph workflow in [tests/test_assignment_scenarios.py](tests/test_assignment_scenarios.py) and are documented in [docs/assignment_test_results.md](docs/assignment_test_results.md):

| # | Scenario | Expected Behavior | Status |
|---|---|---|---|
| 1 | Customer presses `7` | Invalid key logged, retries, escalates safely (`ESCALATED`) | PASS |
| 2 | Customer does not answer | `NO_ANSWER` recorded, never confirmed or assigned | PASS |
| 3 | Presses `1`, then `"Actually, I will not be home."` | Both turns preserved, confirmation invalidated, slot released | PASS |
| 4 | `"Come sometime after lunch, maybe."` | Ambiguous slot kept `null`, escalated for clarification | PASS |
| 5 | Requests already-full slot (`09:00-11:00`) | Prevents double-booking, offers available alternatives | PASS |
| 6 | Reports burning smell | Urgent safety escalation, bypasses scheduling | PASS |
| 7 | Asks for unknown repair cost | Queries RAG; price unavailable, escalates without guessing | PASS |
| 8 | `"Do not call me again."` | Persists `do_not_call=TRUE`, blocks future calls | PASS |

## 10. JSONL Evaluation Samples

Ten bilingual (English, Hindi, and Hinglish) extraction samples covering complete details, missing landmarks/times, ambiguous time preferences, safety hazards, unsupported appliances, and unclear problems are stored in [data/extraction_examples.jsonl](data/extraction_examples.jsonl) and validated by `tests/test_detail_agent.py`.

## 11. LangSmith Execution Traces

Verified traces documented in [docs/langsmith_traces.md](docs/langsmith_traces.md) (project `shramii-voice-ai-agent`, captured using isolated synthetic data):

- **Successful Workflow Execution (`visit-8-workflow`):**
  - Trace ID: `01a2c086-8f8a-73c3-ba80-c7809123b165` (`calling_agent -> detail_agent -> decision_agent`, `SCHEDULED`)
  - Link: https://smith.langchain.com/o/1df3053d-6d67-4f0e-b137-e0fd1c0b544c/projects/p/0a078db7-4da8-4d3c-a6e6-45fd663af664/r/01a2c086-8f8a-73c3-ba80-c7809123b165?poll=true
- **Urgent Safety Escalation Ending in Human Handoff (`visit-6-workflow`):**
  - Trace ID: `01a2c086-93d4-7fa6-898a-660e324a5368` (`calling_agent -> detail_agent -> human_handoff`, `ESCALATED` due to burning smell)
  - Link: https://smith.langchain.com/o/1df3053d-6d67-4f0e-b137-e0fd1c0b544c/projects/p/0a078db7-4da8-4d3c-a6e6-45fd663af664/r/01a2c086-93d4-7fa6-898a-660e324a5368?poll=true

## 12. 3-Minute Demo Video

- [Watch 3-Minute Project Demo](https://drive.google.com/file/d/1O_O7z0i5EoLE4yRRT5AF3dZeyntPE1E-/view?usp=sharing)
- See [docs/demo_guide.md](docs/demo_guide.md) for the step-by-step walkthrough guide.

## 13. Project Documentation & Submission Deliverables

| Deliverable | Repository File |
|---|---|
| Workflow flow diagram & LangSmith setup | [docs/workflow.md](docs/workflow.md) |
| Implementation plan | [IMPLEMENTATION_PLAN.md](IMPLEMENTATION_PLAN.md) |
| One-page integration design | [docs/integration_design.md](docs/integration_design.md) |
| Results for all 8 test cases | [docs/assignment_test_results.md](docs/assignment_test_results.md) |
| JSONL samples (10 examples) | [data/extraction_examples.jsonl](data/extraction_examples.jsonl) |
| Demo guide | [docs/demo_guide.md](docs/demo_guide.md) |
| Verified LangSmith trace links | [docs/langsmith_traces.md](docs/langsmith_traces.md) |
