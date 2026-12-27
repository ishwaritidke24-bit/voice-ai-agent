# One-Page Booking Platform Integration Design

## 1. Multi-Agent Responsibilities & LangGraph Orchestration
- **Calling Agent (`src/agents/calling_agent.py`):** Simulates outbound IVR (`1` confirm, `2` cancel, `3` reschedule), enforces pre-call `do_not_call` blocking, handles invalid keys and unanswered calls, and invalidates contradictory confirmations.
- **Detail Agent (`src/agents/detail_agent.py`):** Extracts `appliance_problem`, `address_landmark`, and `preferred_time_slot` from English, Hindi, and Hinglish responses using Gemini structured output (`ExtractedDetailsModel`), never inventing missing fields.
- **Decision Agent (`src/agents/decision_agent.py`):** Allocates 3 technicians across 4 daily slots (`09:00-11:00`, `11:00-13:00`, `14:00-16:00`, `16:00-18:00`), backfills cancellations from the 4-customer waiting list, prevents double booking, and logs a one-line `decision_reason`.
- **LangGraph (`src/workflow/graph.py` & `routing.py`):** Connects all nodes over shared `AgentState` with deterministic conditional routing and `try/except` error boundaries routing failures safely to `human_handoff`.

## 2. Telephony & Booking Platform APIs / Webhooks
| Integration Point | Direction | Purpose |
|---|---|---|
| `POST /api/v1/calls/outbound` | Platform -> Telephony | Trigger confirmation call with `visit_id`, `customer_id`, and `callback_url` |
| `POST /webhooks/telephony/dtmf` | Telephony -> CallingAgent | Deliver `call_answered`, `dtmf_key`, and `call_sid` idempotency key |
| `POST /webhooks/telephony/transcript` | Telephony -> DetailAgent | Deliver ASR speech transcript (EN/HI/Hinglish) for structured extraction |
| `POST /api/v1/escalations` | Workflow -> CRM/Ops | Push urgent safety, unknown-cost, or ambiguous-slot tickets to human agents |

## 3. Data Architecture & Concurrency Protection
- **PostgreSQL (Source of Truth):** `customers` (`do_not_call` flag), `technicians`, `visits`, `waiting_list`, `call_responses`, and `final_schedule` with `UNIQUE (technician_id, scheduled_date, time_slot)`. Slot assignment and waitlist promotion execute in `SERIALIZABLE` transactions with `SELECT ... FOR UPDATE`.
- **MongoDB (Audit & Unstructured Logs):** `call_transcripts` (append-only, preserving contradictions), `extracted_details`, and `agent_decision_logs`.
- **RAG (`src/rag/knowledge_base.py`):** Separate local FAISS stores for `data/faq_kb.json` and `data/repair_price_list.json` (estimates only; unknown costs escalate).

## 4. Observability, Idempotency & Failure Handling
- **LangSmith:** Captures end-to-end graph runs tagged with `visit_id`, `customer_id`, and `workflow_stage`.
- **Idempotency & Retries:** Repeated workflow runs for an already-scheduled `visit_id` retain the existing assignment without duplicate bookings; `UniqueViolation` or DB outages roll back cleanly and return `workflow_status="FAILED"` with human escalation.
