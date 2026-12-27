# Implementation Plan: Shramii Voice AI Agent

## 1. Workspace & Environment Inspection Summary

- **Workspace Path:** `d:\MY PROJECTSZ\shramii-voice-ai-agent` (currently empty, not yet initialized as a Git repository).
- **Remote GitHub Repository:** `https://github.com/ishwaritidke24-bit/voice-ai-agent.git` (verified via `git ls-remote`: currently empty, no existing commits or branches).
- **Local Runtime & Tools:**
  - Python `3.12.9` and `pip 26.2.1` are available.
  - `mongosh 2.2.5` is available.
  - `psql` and `docker` are not on `PATH`; PostgreSQL and MongoDB connections will be configured via `.env` (`POSTGRES_URI`, `MONGODB_URI`) so the project works seamlessly with either local database services or hosted instances (e.g., local PostgreSQL/MongoDB or cloud URIs).

---

## 2. Complete Technical Architecture

### 2.1 High-Level Overview
The system is a **multi-agent appointment confirmation, bilingual detail extraction, and technician scheduling pipeline** built with **LangGraph**, **LangChain**, **Google Gemini API**, **Pydantic v2**, **PostgreSQL**, **MongoDB**, and **LangSmith**.

```
+-----------------------------------------------------------------------+
|                         CLI / Simulation Runner                       |
|   (Seeds 10 visits, 3 technicians, 4 waitlist | Runs 8 test cases)    |
+-----------------------------------+-----------------------------------+
                                    |
                                    v
+-----------------------------------------------------------------------+
|                       LangGraph StateGraph                            |
|                                                                       |
|  [Calling Agent] ---> (route_after_calling)                           |
|       |                  |-- confirm / reschedule --> [Detail Agent]  |
|       |                  |-- cancel / dnc / no_answer / invalid_max   |
|       |                  v                            |               |
|       |           [Detail Agent] <--------------------+               |
|       |             (Gemini + Pydantic + RAG)                         |
|       |                  |                                            |
|       |                  v (route_after_detail)                       |
|       |                  |-- burning_smell / unknown_cost /           |
|       |                  |   contradiction / dnc ---> [Human Handoff] |
|       |                  |-- valid_details ---------> [Decision Agent]|
|       |                                                    |          |
|       +----------------------------------------------------+          |
|                                    |                                  |
|                                    v                                  |
|                        [Decision Agent]                               |
|             (PostgreSQL Serializable Transactions + Waitlist)         |
|                  |-- slot_full / ambiguous / urgent -> [Human Handoff]|
|                  |-- scheduled / cancelled_backfilled -> [END]        |
+-----------------------------------+-----------------------------------+
                                    |
          +-------------------------+-------------------------+
          |                                                   |
          v                                                   v
+-------------------------------+         +-------------------------------+
|          PostgreSQL           |         |            MongoDB            |
| - customers (do_not_call)     |         | - call_transcripts            |
| - technicians (3 techs)       |         | - extracted_details           |
| - visits (10 initial visits)  |         | - agent_decision_logs         |
| - waiting_list (4 customers)  |         +-------------------------------+
| - call_responses              |
| - final_schedule (UNIQUE slot)|         +-------------------------------+
+-------------------------------+         |           LangSmith           |
                                          | - End-to-end execution traces |
                                          +-------------------------------+
```

### 2.2 Proposed Repository Structure
```text
shramii-voice-ai-agent/
├── .env.example
├── .gitignore
├── README.md
├── IMPLEMENTATION_PLAN.md
├── DEVELOPMENT_LOG.md
├── requirements.txt
├── data/
│   ├── faq_price_list.json          # Home appliance FAQ & repair price list for RAG
│   ├── mock_seed.py                 # 10 visits, 3 technicians, 4 waitlist customers
│   └── hindi_english_examples.jsonl # 10 Hindi/English extraction examples
├── docs/
│   ├── langgraph_flow.md            # Mermaid flow diagram & node explanations
│   ├── booking_integration_design.md# 1-page booking-platform integration design
│   └── langsmith_traces.md          # Links/screenshots/explanations of 1 success & 1 failed trace
├── src/
│   ├── __init__.py
│   ├── config.py                    # Env vars (GEMINI_MODEL, DB URIs, LangSmith)
│   ├── schemas.py                   # Pydantic v2 models + LangGraph AgentState
│   ├── db/
│   │   ├── __init__.py
│   │   ├── postgres.py              # Connection pool, schema init, transactional queries
│   │   └── mongo.py                 # MongoDB client, transcript/JSON/decision log writers
│   ├── rag/
│   │   ├── __init__.py
│   │   └── knowledge_base.py        # FAQ & price list embeddings + retriever
│   ├── agents/
│   │   ├── __init__.py
│   │   ├── calling_agent.py         # Simulated IVR/phone call, DTMF 1/2/3, retries, DNC
│   │   ├── detail_agent.py          # Bilingual (HI/EN) extraction + RAG + contradiction check
│   │   ├── decision_agent.py        # 3-tech scheduling, waitlist backfill, escalation
│   │   └── human_handoff.py         # Escalation ticket & log persistence
│   └── graph/
│       ├── __init__.py
│       └── workflow.py              # LangGraph StateGraph, conditional edges, runner
├── scripts/
│   ├── init_db.py                   # Initialize PostgreSQL tables, constraints & seed data
│   ├── run_demo.py                  # 3-minute interactive/scripted demo runner
│   └── run_test_cases.py            # Runs all 8 required test cases and prints report
└── tests/
    ├── test_calling_agent.py
    ├── test_detail_agent.py
    ├── test_decision_agent.py
    ├── test_rag.py
    └── test_eight_scenarios.py
```

---

## 3. LangGraph Shared State Schema

Defined in `src/schemas.py` using `TypedDict` (for LangGraph state) backed by Pydantic v2 validation models:

```python
from typing import Annotated, Any, Literal, Optional, TypedDict
from operator import add

class TranscriptTurn(TypedDict):
    speaker: Literal["agent", "customer", "system"]
    text: str
    dtmf_key: Optional[str]
    timestamp: str

class ExtractedDetails(TypedDict):
    appliance_type: Optional[str]
    appliance_problem: Optional[str]
    address_landmark: Optional[str]
    preferred_time_slot: Optional[str]       # Normalized e.g. "14:00-16:00" or None if ambiguous
    raw_time_expression: Optional[str]       # Exact customer wording e.g. "after lunch, maybe"
    language_detected: Literal["en", "hi", "hinglish", "unknown"]
    is_urgent_safety_issue: bool             # True for burning smell, sparks, gas leak, etc.
    contradicts_confirmation: bool           # True if pressed 1 then said won't be home
    do_not_call_requested: bool              # True if "Do not call me again"
    unknown_cost_query: bool                 # True if customer asked for cost not in RAG FAQ
    ambiguous_slot: bool                     # True if time is vague/unconfirmed
    confidence_notes: str

class AgentState(TypedDict):
    # Identifiers
    visit_id: int
    customer_id: int
    customer_name: str
    customer_phone: str
    current_slot: str                        # Existing booked slot for tomorrow
    
    # Calling Agent state
    call_answered: bool
    dtmf_inputs: Annotated[list[str], add]   # All keypresses including invalid ones (e.g. ["7", "1"])
    call_outcome: Literal[
        "CONFIRMED",
        "CANCELLED",
        "RESCHEDULE_REQUESTED",
        "NO_ANSWER",
        "INVALID_MAX_RETRIES",
        "DO_NOT_CALL",
        "PENDING",
    ]
    retry_count: int
    
    # Conversation & Transcript (append-only to preserve contradictions)
    transcript: Annotated[list[TranscriptTurn], add]
    customer_utterances: list[str]           # Simulated speech / text inputs for Detail Agent
    
    # Detail Agent state
    extracted_details: Optional[ExtractedDetails]
    rag_context: list[str]                   # Retrieved FAQ / price list snippets
    rag_cost_found: Optional[bool]
    
    # Decision Agent state
    assigned_technician_id: Optional[int]
    assigned_slot: Optional[str]
    booking_status: str                      # Mirrors PostgreSQL visits.status
    waitlist_promoted_visit_id: Optional[int]
    escalation_required: bool
    escalation_reason: Optional[str]
    decision_reason: str                     # Mandatory one-line reason
    
    # Tracing & Audit
    agent_steps: Annotated[list[str], add]
    error_message: Optional[str]
```

---

## 4. Agent Responsibilities, Inputs, and Outputs

### 4.1 Calling Agent (`calling_agent`)
- **Responsibilities:**
  - Check `customers.do_not_call` in PostgreSQL before initiating a call; if `True`, immediately abort and set `call_outcome = "DO_NOT_CALL"`.
  - Simulate an outbound phone call presenting IVR options: `1` to confirm, `2` to cancel, `3` to reschedule.
  - Handle unanswered calls (`call_answered = False` -> `call_outcome = "NO_ANSWER"`).
  - Handle invalid DTMF keys (e.g., `7`): log the invalid attempt, re-prompt up to max retries (2 retries), and if still invalid -> `call_outcome = "INVALID_MAX_RETRIES"`.
  - Persist every call response (answered/unanswered, key pressed, validity, timestamp) to PostgreSQL `call_responses` and append turns to `transcript`.
- **Inputs:** `visit_id`, `customer_id`, simulated `call_answered`, simulated `dtmf_inputs` sequence.
- **Outputs:** Updated `call_outcome`, `dtmf_inputs`, `transcript`, `booking_status`, and DB row in `call_responses`.

### 4.2 Detail Agent (`detail_agent`)
- **Responsibilities:**
  - Triggered only when `call_outcome` is `"CONFIRMED"` or `"RESCHEDULE_REQUESTED"`.
  - Process Hindi, English, or Hinglish customer text/simulated speech transcripts.
  - Use **LangChain + Gemini (`GEMINI_MODEL`)** with `with_structured_output(ExtractedDetailsModel)` (Pydantic v2) to extract:
    - `appliance_problem`
    - `address_landmark`
    - `preferred_time_slot` (strictly mapped to valid slots `09:00-11:00`, `11:00-13:00`, `14:00-16:00`, `16:00-18:00`, or `None` if vague like *"after lunch, maybe"*).
  - **Never invent missing information** (`None` for anything not explicitly stated).
  - Detect **do-not-call** requests (*"Do not call me again"*), **safety/urgency** (*"burning smell"*), **contradictions** (pressed `1` to confirm, then said *"Actually, I will not be home"*), and **cost questions** (queried against the RAG FAQ & price list).
  - Preserve all contradictory statements verbatim in MongoDB `call_transcripts` and save extracted JSON to MongoDB `extracted_details`.
- **Inputs:** `call_outcome`, `customer_utterances`, `rag_context` (from `knowledge_base.py`).
- **Outputs:** Validated `extracted_details` dict, updated `transcript`, MongoDB documents.

### 4.3 Decision Agent (`decision_agent`)
- **Responsibilities:**
  - Execute inside a **PostgreSQL `SERIALIZABLE` transaction** (with `SELECT ... FOR UPDATE` row locking) to guarantee zero double booking.
  - **Slot & Technician Allocation:**
    - 3 technicians × 4 standard 2-hour slots (`09:00-11:00`, `11:00-13:00`, `14:00-16:00`, `16:00-18:00`) = 12 total slots for tomorrow.
    - Check technician availability for the requested slot. Never auto-confirm an ambiguous (`ambiguous_slot=True`) or full/unavailable slot.
  - **Waitlist Backfill:**
    - When a visit is `CANCELLED` (or freed by reschedule), query `waiting_list` ordered by `priority ASC, created_at ASC` and assign the highest-priority waiting customer whose preferred/flexible slot matches the freed technician slot.
  - **Human Escalation Triggers:**
    - Safety hazard (`is_urgent_safety_issue=True`, e.g., burning smell).
    - Unknown repair cost (`unknown_cost_query=True` and `rag_cost_found=False`).
    - Contradictory customer response (`contradicts_confirmation=True`).
    - Ambiguous preferred slot (`ambiguous_slot=True`).
    - Requested slot is already full across all 3 technicians.
    - Max invalid DTMF retries or unanswered call requiring manual follow-up.
  - **Persistent DNC:** If `do_not_call_requested=True`, set `customers.do_not_call = TRUE` in PostgreSQL and cancel/close the visit.
  - **One-Line Reason:** Generate a concise, deterministic one-line `decision_reason` for every decision and log to MongoDB `agent_decision_logs`.
- **Inputs:** `visit_id`, `call_outcome`, `extracted_details`, PostgreSQL schedule state.
- **Outputs:** `assigned_technician_id`, `assigned_slot`, `booking_status`, `waitlist_promoted_visit_id`, `escalation_required`, `escalation_reason`, `decision_reason`.

### 4.4 Human Handoff Node (`human_handoff`)
- **Responsibilities:**
  - Persist escalation status (`ESCALATED`) and `escalation_reason` in PostgreSQL `visits` and MongoDB `agent_decision_logs`.
  - Format a structured handoff summary for a human operator (customer info, transcript excerpt, exact reason).

---

## 5. Conditional Routing & Human Handoff

```mermaid
flowchart TD
    START([Start Visit Workflow]) --> DNC_CHECK{Customer DNC?}
    DNC_CHECK -- Yes --> END_DNC([End: Do Not Call])
    DNC_CHECK -- No --> CALL[Calling Agent]
    
    CALL --> ROUTE_CALL{call_outcome}
    ROUTE_CALL -- "CONFIRMED / RESCHEDULE_REQUESTED" --> DETAIL[Detail Agent + RAG]
    ROUTE_CALL -- "CANCELLED" --> DECISION[Decision Agent]
    ROUTE_CALL -- "NO_ANSWER / INVALID_MAX_RETRIES / DO_NOT_CALL" --> HANDOFF[Human Handoff / Close]
    
    DETAIL --> ROUTE_DETAIL{Safety / Cost / Contradiction / DNC?}
    ROUTE_DETAIL -- "do_not_call_requested" --> DECISION
    ROUTE_DETAIL -- "burning_smell / unknown_cost / contradiction" --> HANDOFF
    ROUTE_DETAIL -- "valid_or_ambiguous_slot" --> DECISION
    
    DECISION --> ROUTE_DECISION{escalation_required?}
    ROUTE_DECISION -- True --> HANDOFF
    ROUTE_DECISION -- False --> END_OK([End: Scheduled / Backfilled])
    HANDOFF --> END_ESC([End: Escalated / Closed])
```

**Conditional Edge Functions:**
1. `route_after_calling(state)`:
   - `CONFIRMED` or `RESCHEDULE_REQUESTED` -> `"detail_agent"`
   - `CANCELLED` -> `"decision_agent"` (to free slot & promote waitlist)
   - `NO_ANSWER`, `INVALID_MAX_RETRIES`, `DO_NOT_CALL` -> `"human_handoff"`
2. `route_after_detail(state)`:
   - If `is_urgent_safety_issue` or (`unknown_cost_query` and not `rag_cost_found`) or `contradicts_confirmation` -> `"human_handoff"` (with `decision_reason` set)
   - Otherwise -> `"decision_agent"` (handles DNC persistence, ambiguous slots, full slots, or valid scheduling)
3. `route_after_decision(state)`:
   - If `escalation_required` -> `"human_handoff"`
   - Otherwise -> `END`

---

## 6. Database Design (PostgreSQL & MongoDB)

### 6.1 PostgreSQL Schema (Relational Source of Truth)
All tables use strict foreign keys, `CHECK` constraints, and `UNIQUE` constraints to enforce data integrity and prevent double booking at the database level.

1. **`customers`**
   - `customer_id SERIAL PRIMARY KEY`
   - `name VARCHAR(120) NOT NULL`
   - `phone VARCHAR(20) UNIQUE NOT NULL`
   - `address TEXT NOT NULL`
   - `landmark VARCHAR(200)`
   - `do_not_call BOOLEAN NOT NULL DEFAULT FALSE`
   - `created_at TIMESTAMPTZ DEFAULT NOW()`

2. **`technicians`**
   - `technician_id SERIAL PRIMARY KEY`
   - `name VARCHAR(120) NOT NULL`
   - `specialty VARCHAR(120) NOT NULL`
   - `is_active BOOLEAN NOT NULL DEFAULT TRUE`

3. **`visits`**
   - `visit_id SERIAL PRIMARY KEY`
   - `customer_id INT NOT NULL REFERENCES customers(customer_id)`
   - `appliance_type VARCHAR(100) NOT NULL`
   - `issue_description TEXT`
   - `scheduled_date DATE NOT NULL`
   - `requested_slot VARCHAR(20) NOT NULL CHECK (requested_slot IN ('09:00-11:00','11:00-13:00','14:00-16:00','16:00-18:00'))`
   - `status VARCHAR(30) NOT NULL CHECK (status IN ('PENDING','CONFIRMED','CANCELLED','RESCHEDULE_REQUESTED','ESCALATED','DO_NOT_CALL','NO_ANSWER','SCHEDULED'))`
   - `is_from_waitlist BOOLEAN NOT NULL DEFAULT FALSE`
   - `updated_at TIMESTAMPTZ DEFAULT NOW()`

4. **`waiting_list`**
   - `waitlist_id SERIAL PRIMARY KEY`
   - `customer_id INT NOT NULL REFERENCES customers(customer_id)`
   - `appliance_type VARCHAR(100) NOT NULL`
   - `issue_description TEXT`
   - `preferred_slot VARCHAR(20) CHECK (preferred_slot IN ('09:00-11:00','11:00-13:00','14:00-16:00','16:00-18:00','ANY'))`
   - `priority INT NOT NULL`
   - `status VARCHAR(20) NOT NULL DEFAULT 'WAITING' CHECK (status IN ('WAITING','PROMOTED','EXPIRED'))`
   - `created_at TIMESTAMPTZ DEFAULT NOW()`

5. **`call_responses`**
   - `response_id SERIAL PRIMARY KEY`
   - `visit_id INT NOT NULL REFERENCES visits(visit_id)`
   - `customer_id INT NOT NULL REFERENCES customers(customer_id)`
   - `answered BOOLEAN NOT NULL`
   - `dtmf_key VARCHAR(10)`
   - `is_valid_key BOOLEAN NOT NULL`
   - `outcome VARCHAR(30) NOT NULL`
   - `created_at TIMESTAMPTZ DEFAULT NOW()`

6. **`final_schedule`**
   - `schedule_id SERIAL PRIMARY KEY`
   - `visit_id INT UNIQUE NOT NULL REFERENCES visits(visit_id)`
   - `technician_id INT NOT NULL REFERENCES technicians(technician_id)`
   - `scheduled_date DATE NOT NULL`
   - `time_slot VARCHAR(20) NOT NULL CHECK (time_slot IN ('09:00-11:00','11:00-13:00','14:00-16:00','16:00-18:00'))`
   - `assigned_at TIMESTAMPTZ DEFAULT NOW()`
   - **Double-booking prevention constraint:** `CONSTRAINT uq_tech_date_slot UNIQUE (technician_id, scheduled_date, time_slot)`

### 6.2 MongoDB Document Structure (Unstructured & Audit Logs)
Database: `shramii_voice_ai`
1. **`call_transcripts`:**
   ```json
   {
     "visit_id": 3,
     "customer_id": 3,
     "scheduled_date": "2026-12-28",
     "turns": [
       {"speaker": "agent", "text": "Press 1 to confirm...", "dtmf_key": null, "timestamp": "..."},
       {"speaker": "customer", "text": "Pressed 1", "dtmf_key": "1", "timestamp": "..."},
       {"speaker": "customer", "text": "Actually, I will not be home.", "dtmf_key": null, "timestamp": "..."}
     ],
     "has_contradiction": true,
     "created_at": "..."
   }
   ```
2. **`extracted_details`:**
   ```json
   {
     "visit_id": 3,
     "customer_id": 3,
     "raw_utterances": ["Actually, I will not be home."],
     "extracted_json": { "...Pydantic validated JSON..." },
     "model_used": "gemini-2.5-flash",
     "created_at": "..."
   }
   ```
3. **`agent_decision_logs`:**
   ```json
   {
     "visit_id": 3,
     "agent_name": "decision_agent",
     "action": "ESCALATE",
     "reason": "Customer pressed 1 to confirm but later stated they will not be home.",
     "booking_status": "ESCALATED",
     "technician_id": null,
     "time_slot": null,
     "waitlist_promoted_visit_id": null,
     "timestamp": "..."
   }
   ```

---

## 7. Booking Status Transitions & Scheduling Rules

### 7.1 Status Transitions
- `PENDING` -> `CONFIRMED` -> `SCHEDULED` (when slot & technician are available and details are clear)
- `PENDING` -> `RESCHEDULE_REQUESTED` -> `SCHEDULED` (when new requested slot is clear and available)
- `PENDING` -> `CANCELLED` (triggers waitlist backfill for the freed slot)
- `PENDING` / `CONFIRMED` / `RESCHEDULE_REQUESTED` -> `ESCALATED` (burning smell, unknown cost, contradiction, ambiguous slot, full slot, max invalid retries)
- `PENDING` -> `NO_ANSWER` (unanswered call -> flagged for human follow-up)
- `ANY` -> `DO_NOT_CALL` (sets `customers.do_not_call = TRUE`; future runs skip calling)

### 7.2 Scheduling Rules
- **3 Technicians:** `Tech-1 (AC/Cooling)`, `Tech-2 (Washing Machine/Appliances)`, `Tech-3 (General/Kitchen)`.
- **4 Standard Slots:** `09:00-11:00`, `11:00-13:00`, `14:00-16:00`, `16:00-18:00`.
- **Transaction Safety:** All slot checks and inserts into `final_schedule` run inside `BEGIN ISOLATION LEVEL SERIALIZABLE` with `SELECT ... FOR UPDATE` on `technicians` and `final_schedule`.
- **Waitlist Promotion:** When a visit is cancelled or vacated, the highest-priority `WAITING` customer matching the freed slot (or marked `ANY`) is promoted into a new `visits` row (`is_from_waitlist=TRUE`) and assigned to the freed technician slot.

---

## 8. Implementation Milestones (Git Commit & Push After Each)

1. **Milestone 1: Project Setup & Database Layer (`chore: initialize project architecture`)**
   - Initialize Git, configure `origin`, `.gitignore`, `.env.example`, `requirements.txt`, `src/config.py`, `src/schemas.py`, `src/db/postgres.py`, `src/db/mongo.py`, `data/mock_seed.py`, `scripts/init_db.py`, and `DEVELOPMENT_LOG.md`.
   - Test DB schema creation, constraints, and double-booking rejection.
2. **Milestone 2: RAG FAQ & Repair Price List (`feat: implement FAQ retrieval`)**
   - Create `data/faq_price_list.json` and `src/rag/knowledge_base.py` using LangChain + Gemini embeddings (with deterministic fallback/local vector search).
   - Unit test known cost lookup vs. unknown repair cost detection.
3. **Milestone 3: Calling Agent (`feat: implement calling agent`)**
   - Implement `src/agents/calling_agent.py` handling DTMF `1/2/3`, invalid keys (e.g. `7`), unanswered calls, DNC check, and PostgreSQL/MongoDB logging.
   - Unit test valid, invalid, no-answer, and DNC cases.
4. **Milestone 4: Bilingual Detail Agent & JSONL Examples (`feat: add bilingual detail extraction`)**
   - Implement `src/agents/detail_agent.py` with Gemini structured output, Hindi/English/Hinglish support, contradiction detection, safety/burning smell detection, and `data/hindi_english_examples.jsonl` (10 examples).
   - Unit test bilingual extraction and edge cases.
5. **Milestone 5: Decision Agent & Transactional Scheduling (`feat: implement technician scheduling`)**
   - Implement `src/agents/decision_agent.py` and `src/agents/human_handoff.py` with `SERIALIZABLE` transactions, waitlist backfill, and one-line reasons.
   - Unit test double-booking prevention, waitlist promotion, and escalations.
6. **Milestone 6: LangGraph Workflow & LangSmith Tracing (`feat: integrate LangGraph workflow`)**
   - Wire `src/graph/workflow.py` with `StateGraph`, conditional routing, and LangSmith tracing.
7. **Milestone 7: All 8 Required Test Cases & Demo (`test: cover all eight assignment scenarios`)**
   - Implement `tests/test_eight_scenarios.py`, `scripts/run_test_cases.py`, and `scripts/run_demo.py`.
   - Execute all 8 test cases and capture one successful and one failed LangSmith trace.
8. **Milestone 8: Complete Documentation & Deliverables (`docs: complete assignment documentation`)**
   - Finalize `README.md`, `docs/langgraph_flow.md`, `docs/booking_integration_design.md`, and `docs/langsmith_traces.md`.

---

## 9. Environment Variables & External API Requirements

| Variable | Purpose | Required |
|---|---|---|
| `GEMINI_API_KEY` | Google Gemini API authentication for LLM & embeddings | Yes |
| `GEMINI_MODEL` | Configurable Gemini model (e.g., `gemini-2.5-flash`) | Yes |
| `GEMINI_EMBEDDING_MODEL` | Embedding model for RAG (e.g., `models/text-embedding-004`) | Yes |
| `LANGSMITH_TRACING` | Set to `true` to enable LangSmith tracing | Yes |
| `LANGSMITH_API_KEY` | LangSmith API key for trace capture | Yes |
| `LANGSMITH_PROJECT` | LangSmith project name (e.g., `shramii-voice-ai-agent`) | Yes |
| `POSTGRES_URI` | PostgreSQL connection string (`postgresql://...`) | Yes |
| `MONGODB_URI` | MongoDB connection string (`mongodb://...`) | Yes |
| `MONGODB_DB_NAME` | MongoDB database name (`shramii_voice_ai`) | Yes |

---

## 10. Failure Cases & Mitigation

1. **Double Booking Under Concurrency:** Prevented via PostgreSQL `UNIQUE (technician_id, scheduled_date, time_slot)` constraint and `SERIALIZABLE` transaction with `SELECT ... FOR UPDATE`.
2. **Gemini API Rate Limit / Transient Failure:** Handled with bounded exponential backoff retries and graceful fallback to `ESCALATED` if LLM extraction fails.
3. **Malformed or Hallucinated LLM Output:** Mitigated via Pydantic v2 `with_structured_output`, strict system prompt ("never invent missing information"), and validation checks.
4. **Contradictory Customer Responses:** Never overwrite prior turns; append all turns to `transcript` in MongoDB and flag `contradicts_confirmation = True` for human escalation.
5. **Ambiguous Time Expressions ("after lunch, maybe"):** Detail Agent sets `preferred_time_slot = None` and `ambiguous_slot = True`; Decision Agent never auto-confirms and routes to `ESCALATED`.
6. **Persistent Do-Not-Call Violation:** Calling Agent checks `customers.do_not_call` before every call; Detail/Decision Agents persist `do_not_call = TRUE` immediately when requested.
7. **Unknown Repair Cost in RAG:** If customer asks for a price and RAG similarity/match does not cover that repair, `rag_cost_found = False` triggers `ESCALATED` rather than guessing a price.
8. **Database Unavailability:** Fail fast with clear connection diagnostics during startup (`scripts/init_db.py`) and never silently drop audit logs.
