# Calling Agent Documentation

## Overview
`CallingAgent` (`src/agents/calling_agent.py`) simulates an outbound customer confirmation call for tomorrow's scheduled home appliance repair visit.

### Supported Options & Outcomes
| Input / Condition | `call_status` | `appointment_status` | `requires_follow_up` | Database Action |
|---|---|---|---|---|
| Pre-call `do_not_call=TRUE` | `DO_NOT_CALL` | `DO_NOT_CALL` | `False` | Call blocked; transcript logged to MongoDB |
| Unanswered call | `NO_ANSWER` | `NO_ANSWER` | `True` | `call_responses` row + `visits.status='NO_ANSWER'` |
| Invalid key (e.g. `7`) | `INVALID_MAX_RETRIES` (if exhausted) | `ESCALATED` | `True` | Each invalid key logged; re-prompts up to `max_invalid_retries` |
| Key `1` (Confirm) | `CONFIRMED` | `CONFIRMED` | `True` | `call_responses` + `visits.status='CONFIRMED'` |
| Key `1` + *"will not be home"* | `RESCHEDULE_REQUESTED` | `RESCHEDULE_REQUESTED` | `True` | Invalidates confirmation, releases `final_schedule` slot, preserves both statements in MongoDB (`has_contradiction=True`) |
| Key `2` (Cancel) | `CANCELLED` | `CANCELLED` | `False` | Releases `final_schedule` slot for waitlist backfill |
| Key `3` (Reschedule) | `RESCHEDULE_REQUESTED` | `RESCHEDULE_REQUESTED` | `True` | Releases old `final_schedule` slot; awaits preferred slot |
| *"Do not call me again"* | `DO_NOT_CALL` | `DO_NOT_CALL` | `False` | Sets `customers.do_not_call=TRUE`, releases slot, terminates |

## Structured Output (`CallingAgentResult`)
Fields: `customer_id`, `visit_id`, `call_status`, `customer_response`, `appointment_status`, `requires_follow_up`, `do_not_call`, `contradiction_detected`, `transcript`, `reason`.
`to_state_update()` converts `CallingAgentResult` into a partial `AgentState` dictionary for `calling_agent_node(state)` in LangGraph.
