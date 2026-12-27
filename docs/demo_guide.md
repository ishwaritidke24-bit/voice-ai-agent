# Shramii Voice AI Agent — Demo & Setup Guide

## 1. Installation & Environment Setup
```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
```
For the offline mock demo, no API keys or running databases are required.
For live execution with PostgreSQL, MongoDB, Gemini, and LangSmith, populate `.env` with valid `POSTGRES_URI`, `MONGODB_URI`, `GEMINI_API_KEY`, and `LANGSMITH_API_KEY`, then run:
```powershell
.\.venv\Scripts\python.exe scripts/init_db.py
```

## 2. Running the Offline Demo
- **Run all scenarios (happy path, waitlist backfill, and all 8 assignment test cases):**
  ```powershell
  .\.venv\Scripts\python.exe scripts/demo.py --scenario all
  ```
- **List available scenarios:**
  ```powershell
  .\.venv\Scripts\python.exe scripts/demo.py --list
  ```
- **Run an individual scenario (e.g., `confirm`, `backfill`, or `1`..`8`):**
  ```powershell
  .\.venv\Scripts\python.exe scripts/demo.py --scenario 6
  ```

## 3. Suggested 3-Minute Demo Sequence
1. **0:00–0:45 — Architecture & Seed Data:** Explain the 10 visits, 3 technicians, 4 waiting-list customers, and LangGraph state machine (`CallingAgent -> DetailAgent -> DecisionAgent -> HumanHandoff`).
2. **0:45–1:30 — Happy Path & Waitlist Backfill:** Run `--scenario confirm` (Hinglish extraction + technician assignment) and `--scenario backfill` (option `2` cancellation releasing `11:00-13:00` and promoting priority-1 waiting-list customer).
3. **1:30–2:30 — Edge Cases & Safety:** Run `--scenario 3` (contradictory confirmation invalidated), `--scenario 4` (vague *"after lunch, maybe"* not converted), `--scenario 6` (burning smell urgent escalation), and `--scenario 7` (RAG unknown repair cost escalation).
4. **2:30–3:00 — DNC & Test Suite:** Run `--scenario 8` (persistent `do_not_call` blocking follow-up calls) and `pytest -v tests/` showing all deterministic tests passing.

## 4. LangSmith Trace Verification (When Credentials Are Available)
1. Set `LANGSMITH_TRACING=true`, `LANGSMITH_API_KEY=...`, and `LANGSMITH_PROJECT=shramii-voice-ai-agent` in `.env`.
2. Run a successful workflow (`USE_MOCK_LLM=false` with valid `GEMINI_API_KEY` and `POSTGRES_URI`/`MONGODB_URI`) and a deliberately failing/escalated workflow (e.g., invalid DB URI or burning smell).
3. Open LangSmith -> `shramii-voice-ai-agent` project and verify both the successful trace and the failed/escalated trace appear with `customer_id`, `visit_id`, and `workflow_stage` metadata.
*(Live trace verification is currently pending because `LANGSMITH_API_KEY` and `GEMINI_API_KEY` are not configured in this environment.)*
