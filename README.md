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

## Database Design & Live Setup
- **PostgreSQL ([src/db/postgres.py](file:///d:/MY%20PROJECTSZ/shramii-voice-ai-agent/src/db/postgres.py)):** `customers`, `technicians`, `visits`, `waiting_list`, `call_responses`, and `final_schedule` (`UNIQUE (technician_id, scheduled_date, time_slot)`).
- **MongoDB ([src/db/mongo.py](file:///d:/MY%20PROJECTSZ/shramii-voice-ai-agent/src/db/mongo.py)):** `call_transcripts`, `extracted_details`, and `agent_decision_logs`.
- Configure `POSTGRES_URI`, `MONGODB_URI`, `GEMINI_API_KEY`, and `LANGSMITH_API_KEY` in `.env`, then run `.\.venv\Scripts\python.exe scripts/init_db.py` to initialize and seed 10 visits, 3 technicians, and 4 waiting-list customers.

## Documentation
- [Implementation Plan](file:///d:/MY%20PROJECTSZ/shramii-voice-ai-agent/IMPLEMENTATION_PLAN.md)
- [Assignment Test Results (All 8 Scenarios)](file:///d:/MY%20PROJECTSZ/shramii-voice-ai-agent/docs/assignment_test_results.md)
- [Demo Guide](file:///d:/MY%20PROJECTSZ/shramii-voice-ai-agent/docs/demo_guide.md)
- [One-Page Integration Design](file:///d:/MY%20PROJECTSZ/shramii-voice-ai-agent/docs/integration_design.md)
- [LangGraph Workflow & LangSmith Setup](file:///d:/MY%20PROJECTSZ/shramii-voice-ai-agent/docs/workflow.md)
