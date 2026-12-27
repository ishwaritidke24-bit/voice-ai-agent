# Decision Agent & Transactional Scheduling

## 1. Decision Flow & Scheduling Rules
`DecisionAgent` (`src/agents/decision_agent.py`) consumes `AgentState` (outputs from `CallingAgent` and `DetailAgent`) and enforces:
1. **Urgent Safety Issues** (`is_urgent_safety_issue`): Immediately escalate to human and release any existing slot.
2. **Do Not Call** (`DO_NOT_CALL` / `do_not_call_requested`): Persist `do_not_call = TRUE`, release slot, terminate.
3. **No Answer / Exhausted Invalid Keys**: Never mark confirmed or assigned; flag for human follow-up.
4. **Cancelled Visit**: Release `final_schedule` row and attempt waiting-list backfill.
5. **Unsupported Appliance / Unknown Cost / Contradictions / Ambiguous or Missing Details**: Escalate for clarification or human review without inventing slots or details.
6. **Confirmed / Rescheduled Visit**: Assign an available technician via `assign_technician_slot()` inside a PostgreSQL `SERIALIZABLE` transaction.
7. **Full Slot**: Never overbook; query `get_available_slots()` and return real available alternatives for clarification.

## 2. Transaction & Concurrency Protection
- PostgreSQL is the sole source of truth for bookings (`visits`, `final_schedule`, `waiting_list`).
- `final_schedule` enforces `CONSTRAINT uq_tech_date_slot UNIQUE (technician_id, scheduled_date, time_slot)` and `visit_id UNIQUE`.
- `assign_technician_slot()` and `promote_from_waitlist()` run under `BEGIN ISOLATION LEVEL SERIALIZABLE` with `SELECT ... FOR UPDATE`.
- On `UniqueViolation`, `SerializationFailure`, or `DatabaseConnectionError`, `DecisionAgent` rolls back and returns `DecisionAgentResult(success=False, action="ESCALATE", assigned_technician_id=None)`.

## 3. Waiting-List Eligibility & Promotion Policy
- Ordered by `priority ASC, created_at ASC`.
- Eligible only if `status = 'WAITING'`, `customers.do_not_call = FALSE`, `issue_description` is non-empty, `preferred_slot` matches the freed slot or `'ANY'`, and the customer has no existing booking on `scheduled_date`.
- Only **one** customer is promoted per released slot (`LIMIT 1`), marked `PROMOTED` atomically, and logged to MongoDB `agent_decision_logs`.

## 4. Limitations
- Automated unit tests (`tests/test_decision_agent.py`) run against `InMemoryScheduleDB` fakes because live PostgreSQL and MongoDB services are not running in the current environment.
