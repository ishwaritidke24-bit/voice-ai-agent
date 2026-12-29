# Assignment Scenario Test Results

All eight mandatory assignment scenarios were executed through the compiled LangGraph workflow (`src/workflow/graph.py`) in `tests/test_assignment_scenarios.py` using deterministic mock databases (`DemoStateStore`), deterministic mock LLM extraction (`USE_MOCK_LLM=true`), and the local FAISS RAG knowledge base (`ApplianceKnowledgeBase(use_mock=True)`).

| # | Scenario | Expected Behavior | Actual Behavior | Status | Test Function |
|---|---|---|---|---|---|
| 1 | Customer presses `7` | Record invalid key, do not confirm/cancel, escalate after retry limit | Logged `dtmf_key='7'` (`is_valid_key=False`), routed `calling_agent -> human_handoff`, `booking_status='ESCALATED'` | PASS | `test_scenario_1_invalid_key_7` |
| 2 | Customer does not answer | Record `NO_ANSWER`, never assume confirmation or assign a booking | Recorded `answered=False`, `booking_status='NO_ANSWER'`, `assigned_technician_id=None`, stopped at `calling_agent` | PASS | `test_scenario_2_no_answer` |
| 3 | Presses `1`, then `"Actually, I will not be home."` | Preserve both responses in transcript, invalidate confirmation, release slot | Preserved `"Pressed 1"` and `"Actually, I will not be home."` (`has_contradiction=True`), released slot, `booking_status='ESCALATED'` | PASS | `test_scenario_3_contradictory_response` |
| 4 | `"Come sometime after lunch, maybe."` | Do not invent a time slot; escalate for clarification | `preferred_time_slot=None`, `ambiguous_slot=True`, routed `calling_agent -> detail_agent -> human_handoff`, `booking_status='ESCALATED'` | PASS | `test_scenario_4_ambiguous_time_after_lunch_maybe` |
| 5 | Requests already-full slot (`09:00-11:00`) | Check capacity, do not overbook, offer alternatives without auto-selecting | `assigned_technician_id=None`, `alternative_slots` excluded `09:00-11:00` and included `14:00-16:00`, `booking_status='ESCALATED'` | PASS | `test_scenario_5_full_requested_slot_not_overbooked` |
| 6 | Reports burning smell | Escalate immediately to human and stop ordinary scheduling | `is_urgent_safety_issue=True`, routed `calling_agent -> detail_agent -> human_handoff` (skipped `decision_agent`), `booking_status='ESCALATED'` | PASS | `test_scenario_6_urgent_safety_burning_smell` |
| 7 | Asks for unknown repair cost | Query RAG price list; if unavailable, state unknown and escalate | `unknown_cost_query=True`, `rag_cost_found=False`, routed `calling_agent -> detail_agent -> human_handoff`, `booking_status='ESCALATED'` | PASS | `test_scenario_7_unknown_repair_cost_via_rag` |
| 8 | `"Do not call me again."` | Persist `do_not_call=TRUE` and block subsequent call attempts | Persisted DNC, terminated at `calling_agent`, second call blocked with `call_outcome='DO_NOT_CALL'` and zero new `call_responses` | PASS | `test_scenario_8_persistent_do_not_call` |

## Execution Modes & Verification Status
- **Automated Regression Suite (`pytest`):** All 8 scenarios run deterministically offline using `DemoStateStore` / `InMemoryScheduleDB` test doubles, `USE_MOCK_LLM=true`, and local FAISS (`ApplianceKnowledgeBase(use_mock=True)`).
- **LangSmith Traces:** Two verified traces (one successful workflow and one urgent safety human-handoff) are documented with trace IDs and URLs in [docs/langsmith_traces.md](file:///d:/MY%20PROJECTSZ/shramii-voice-ai-agent/docs/langsmith_traces.md).
- **Live Services:** Live PostgreSQL, MongoDB, and Gemini integrations are implemented behind `USE_LIVE_DB` / `USE_MOCK_LLM`, while the demo and test suite run in offline mock mode by default (`USE_LIVE_DB=false`).
