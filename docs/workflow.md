# LangGraph Workflow & LangSmith Tracing

## 1. Workflow Graph & Conditional Routing

The compiled `StateGraph` in `src/workflow/graph.py` connects four nodes using deterministic routing functions in `src/workflow/routing.py`:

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

## 2. Error Handling
- Every node wraps agent execution in a `try / except Exception` boundary.
- Exceptions set `workflow_status = "FAILED"`, `escalation_required = True`, `booking_status = "ESCALATED"`, and `error_message` while preserving partial state.
- Failed nodes route to `human_handoff` -> `END` and never trigger a booking.

## 3. LangSmith Tracing Setup & Verification
1. Set these variables in `.env` (never commit `.env`):
   ```env
   LANGSMITH_TRACING=true
   LANGSMITH_API_KEY=your_langsmith_api_key
   LANGSMITH_PROJECT=shramii-voice-ai-agent
   ```
2. `configure_langsmith()` automatically maps `LANGSMITH_*` and `LANGCHAIN_TRACING_V2` when enabled, and safely no-ops when disabled.
3. Each `run_workflow()` invocation attaches `run_name` (`visit-<id>-workflow`) and metadata (`customer_id`, `visit_id`, `scheduled_date`, `workflow_stage`).
4. To verify a live trace, run a workflow with `LANGSMITH_TRACING=true` and inspect the `shramii-voice-ai-agent` project in the LangSmith UI.
