# Development Log

## Milestone 1: Project Architecture & Database Layer
- **Status:** Completed
- **Commit:** `85b6788` (`chore: initialize project architecture`)
- **Scope:**
  - Initialized Git repository on `main` with `origin` pointing to `https://github.com/ishwaritidke24-bit/voice-ai-agent.git`.
  - Added `.gitignore`, `.env.example`, `requirements.txt`, `src/config.py`, and `src/schemas.py`.
  - Implemented PostgreSQL schema & transactional helpers (`src/db/postgres.py`) with `SERIALIZABLE` isolation and `UNIQUE (technician_id, scheduled_date, time_slot)` double-booking prevention.
  - Implemented MongoDB persistence utilities (`src/db/mongo.py`) with fail-fast diagnostics.
  - Created deterministic mock seed (`data/mock_seed.py`: 10 visits, 3 technicians, 4 waiting-list customers) and `scripts/init_db.py`.
- **Tests:**
  - `tests/test_milestone1_setup.py`: 5 passed in 5.34s (config validation, Pydantic models, deterministic mock seed counts/constraints, explicit DB connection failure diagnostics).
  - Live DB seeding (`scripts/init_db.py`) and live MongoDB check: could not run against live services because PostgreSQL (`localhost:5432`) and MongoDB (`localhost:27017`) are not running in the current environment; both raised `DatabaseConnectionError` with clear diagnostics as designed.

## Milestone 2: RAG FAQ and Repair Price List
- **Status:** Completed
- **Scope:**
  - Created `data/faq_kb.json` (10 entries covering supported appliances, common issues, safe checks, service policies, and urgent safety escalation) and `data/repair_price_list.json` (8 repair price estimates in INR, clearly labeled as estimates only).
  - Implemented modular FAISS-backed RAG in `src/rag/embeddings.py`, `src/rag/loader.py`, and `src/rag/knowledge_base.py` with separate `faq_store`/`faq_retriever` and `price_store`/`price_retriever`, deterministic mock embeddings (`USE_MOCK_LLM=true`), strict live Gemini embeddings (`USE_MOCK_LLM=false`), safety hazard escalation, and Pydantic response models (`RAGQueryResult`, `RetrievedSource`).
  - Documented the RAG system in `docs/rag_knowledge_base.md`.
- **Tests:**
  - `tests/test_milestone1_setup.py` + `tests/test_rag.py`: **18 passed in 7.13s** (5 Milestone 1 + 13 Milestone 2 tests, including paraphrased retrieval-quality tests and case-insensitive safety variations, all deterministic without live API calls).
  - RAG Quality Audit: Added domain synonym canonicalization & stopword filtering in `DeterministicMockEmbeddings` (`src/rag/embeddings.py`) and calibrated `max_l2_distance=1.85` (`src/rag/knowledge_base.py`) so paraphrased queries (e.g., `fridge`/`cold` -> `refrigerator`/`cooling`, `washer`/`drain` -> `washing machine`/`drainage`) retrieve accurately offline.
  - Live Gemini embedding calls: not executed in automated tests (kept strictly configurable for final demo).

## Milestone 3: Calling Agent
- **Status:** Completed
- **Scope:**
  - Added `update_visit_status` to `src/db/postgres.py` (transactional visit status updates).
  - Implemented `CallingAgent`, `CallingAgentResult` (Pydantic), and `calling_agent_node` in `src/agents/calling_agent.py` supporting DTMF options `1`/`2`/`3`, invalid key retries (e.g. `7`), unanswered calls, contradictory confirmation invalidation, persistent DNC opt-out/blocking, and strict PostgreSQL/MongoDB error propagation.
  - Added `docs/calling_agent.md` and `tests/test_calling_agent.py` (10 deterministic tests).
- **Tests:**
  - `tests/test_milestone1_setup.py` + `tests/test_rag.py` + `tests/test_calling_agent.py`: **28 passed in 7.73s** (using controlled in-memory persistence mocks for Calling Agent tests; live DB services not running in current environment).

## Milestone 4: Bilingual Detail Agent & 10 JSONL Examples
- **Status:** Completed
- **Scope:**
  - Implemented `DetailAgent`, `DetailAgentResult`, `DetailExtractionError`, and `detail_agent_node` in `src/agents/detail_agent.py` supporting English, Hindi, and Hinglish extraction, strict no-invention rules, ambiguous time slot protection, urgent safety escalation, unsupported appliance detection, RAG cost checking, and strict Gemini/Pydantic error handling.
  - Created `data/extraction_examples.jsonl` with 10 valid JSONL extraction examples.
  - Added `docs/detail_agent.md` and `tests/test_detail_agent.py` (11 tests).
- **Tests:**
  - `tests/test_milestone1_setup.py` + `tests/test_rag.py` + `tests/test_calling_agent.py` + `tests/test_detail_agent.py`: **39 passed in 7.90s** in deterministic mock mode (`FAISS_NO_AVX2=1` on Windows; live Gemini API extraction not executed in automated tests).

## Milestone 5: Decision Agent & Transactional Scheduling
- **Status:** Completed
- **Scope:**
  - Enhanced `src/db/postgres.py` (`promote_from_waitlist` duplicate-customer & detail checks, `get_available_slots`).
  - Implemented `DecisionAgent`, `DecisionAgentResult`, and `decision_agent_node` in `src/agents/decision_agent.py` enforcing all 10 scheduling, waitlist backfill, full-slot alternative suggestion, safety/ambiguity escalation, and transactional rollback rules.
  - Added `docs/decision_agent.md` and `tests/test_decision_agent.py` (12 test functions covering all 13 required scenarios).
- **Tests:**
  - `tests/test_decision_agent.py` + full suite (`tests/`): **51 passed in 7.75s** using controlled `InMemoryScheduleDB` fakes (`FAISS_NO_AVX2=1` on Windows; live PostgreSQL/MongoDB services not running in current environment).

## Milestone 6: LangGraph Workflow Integration & LangSmith Tracing
- **Status:** Completed
- **Scope:**
  - Extended `AgentState` in `src/schemas.py` with `calling_result`, `detail_result`, `decision_result`, and `workflow_status`.
  - Implemented deterministic routing (`src/workflow/routing.py`) and compiled `StateGraph` (`src/workflow/graph.py`) with node error boundaries, `human_handoff`, `WorkflowResult`, and configurable LangSmith tracing (`configure_langsmith`).
  - Added `docs/workflow.md` and `tests/test_workflow.py` (13 deterministic end-to-end workflow tests).
- **Tests:**
  - Full suite (`tests/`): **64 passed in 13.26s** (`FAISS_NO_AVX2=1` on Windows; deterministic mocks for DBs and LLM; live LangSmith trace capture not executed in automated tests).

## Milestone 7: Assignment Scenarios, Runnable Demo & Submission Readiness
- **Status:** Completed
- **Scope:**
  - Created `scripts/demo.py` (offline CLI demo supporting `--list`, `--scenario all`, `--scenario confirm|backfill|1..8`).
  - Added `tests/test_assignment_scenarios.py` (all 8 mandatory assignment scenarios + cancellation backfill through the compiled LangGraph workflow) and `tests/conftest.py` (FAISS preload on Windows).
  - Updated `CallingAgent`, `DecisionAgent`, and `src/workflow/graph.py` to propagate `freed_assignment` on cancellation so `CallingAgent` standalone release and `DecisionAgent` waitlist backfill both work seamlessly.
  - Created `README.md`, `docs/assignment_test_results.md`, `docs/demo_guide.md`, and `docs/integration_design.md`.
- **Tests:**
  - Full suite (`pytest -v tests/`): **73 passed in 9.24s** (all 8 assignment scenarios + 10 JSONL extraction examples + all unit/workflow tests).
  - Demo CLI (`scripts/demo.py --scenario all` and `--scenario backfill`): executed cleanly with deterministic mocks.
  - Live PostgreSQL, MongoDB, Gemini, and LangSmith trace verification remain pending (no `.env` / API keys / local DB services running in current environment).

## Operations Dashboard (FastAPI + React + TypeScript + Tailwind)
- **Status:** Completed
- **Scope:**
  - Added FastAPI backend (`src/api/app.py`, `src/api/state_service.py`) exposing `/api/health`, `/api/overview`, `/api/simulate-call`, `/api/scenarios/{key}`, and `/api/reset` wired to the existing LangGraph `run_workflow()` and `ApplianceKnowledgeBase`.
  - Built React + TypeScript + Tailwind CSS dispatch dashboard (`frontend/`) with 6 operational views: Today's Dispatch, Technician Allocation, Workflow Monitor, Demo Call Simulator, Human Escalations, and Dispatch Activity.
  - Added `tests/test_api.py` (4 endpoint tests covering overview, cancellation waitlist backfill, all 8 assignment scenarios, and reset).
- **Tests:**
  - `frontend`: `tsc -b && vite build` passed in 1.57s.
  - Backend full suite (`pytest -v tests/`): **78 passed** (74 existing + 4 API tests).

## Live Database Integration (`USE_LIVE_DB`)
- **Status:** Completed (Code & Contract Verified; Live DB Services Not Running in Current Environment)
- **Scope:**
  - Added `USE_LIVE_DB` (`false` default) to `src/config.py` and `.env.example`.
  - Added PostgreSQL read/update helpers (`update_visit_details`, `fetch_visits_overview`, `fetch_technician_lanes`, `fetch_waiting_list`) in `src/db/postgres.py`, `seed_if_empty()` in `data/mock_seed.py`, and MongoDB read helpers (`fetch_recent_decision_logs`, `fetch_latest_transcript`, `fetch_latest_extracted_details`) in `src/db/mongo.py`.
  - Updated `DispatchStateService` (`src/api/state_service.py`) and `src/api/app.py` (`/api/health` and `HTTP 503` fail-fast) to connect `CallingAgent`, `DetailAgent`, and `DecisionAgent` to real PostgreSQL/MongoDB persistence via `build_workflow()` when `USE_LIVE_DB=true`, without resetting existing live DBs on startup or silently falling back to mocks.
  - Added `tests/test_live_db_integration.py` (3 tests covering fail-fast `503`/degraded health, no-reset startup, and live-mode read/write wiring via controlled test doubles).
- **Tests:**
  - Full suite (`pytest -v tests/`): **81 passed** (`FAISS_NO_AVX2=1`).
  - Live PostgreSQL (`localhost:5432`) connection check failed with `ConnectionTimeout` (no PostgreSQL service running in current environment). Live DB end-to-end execution remains pending until PostgreSQL and MongoDB services are started.

## LangSmith Trace Verification
- **Status:** Completed
- **Scope:**
  - Updated `run_workflow()` in `src/workflow/graph.py` to use `langchain_core.tracers.context.tracing_v2_enabled` with explicit `LangSmith` client flushing when `LANGSMITH_TRACING=true`.
  - Captured and verified 2 traces in LangSmith project `shramii-voice-ai-agent` (`0a078db7-4da8-4d3c-a6e6-45fd663af664`) using isolated synthetic `DemoStateStore` data:
    - Successful trace (`visit-8-workflow`): `01a2c086-8f8a-73c3-ba80-c7809123b165` (`calling_agent -> detail_agent -> decision_agent`)
    - Human-handoff trace (`visit-6-workflow`): `01a2c086-93d4-7fa6-898a-660e324a5368` (`calling_agent -> detail_agent -> human_handoff`)
  - Documented both traces in `docs/langsmith_traces.md`.
