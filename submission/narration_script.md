# Shramii Voice AI Agent — Final Demo Narration Script (~3:00)

## [0:00–0:25] Introduction
Welcome to the Shramii Voice AI Agent demo. Home appliance repair teams lose technician hours when customers are unavailable or unprepared at the door. Tomorrow's dispatch has ten scheduled visits, three technicians, and four waiting-list customers. This system automates confirmation calls, extracts repair details, schedules technicians safely, and escalates edge cases to humans.

## [0:25–0:55] Architecture
The workflow connects three LangGraph agents over shared state. The Calling Agent handles IVR keypad options, retries, unanswered calls, contradictions, and do-not-call opt-outs. The Detail Agent extracts the appliance problem, landmark, and preferred time in English, Hindi, or Hinglish without inventing missing data. The Decision Agent schedules across three technicians, backfills cancellations, and enforces human escalation. PostgreSQL stores transactional schedules with a unique slot constraint, while MongoDB stores transcripts and decision logs.

## [0:55–1:17] Dashboard — Overview & Technician Schedule
Here is the live offline operations dashboard. On the Overview screen, we see Tomorrow's Dispatch with ten scheduled visits, three technicians, and four waiting-list customers. Switching to Technician Schedule shows Rajesh Kumar, Suresh Patel, and Vikram Singh across four time windows, with zero double-bookings.

## [1:17–1:35] Dashboard — Workflow Monitor & Needs Attention
The Workflow Monitor displays each step in plain English, from contacting the customer to confirming the appointment or requesting human help. The Needs Attention queue surfaces urgent or ambiguous cases for human operators.

## [1:35–2:03] Customer Scenarios — Interactive Simulation
In the interactive Call Simulator, let us trigger Scenario Six, where a customer reports a burning smell. The Detail Agent flags an urgent safety hazard, bypasses scheduling, and immediately routes to human escalation. Next, when Visit Four is cancelled, the Decision Agent frees the eleven-to-one slot and automatically promotes the priority-one waiting-list customer into the schedule.

## [2:03–2:20] Customer Scenarios — All Eight Verified Outcomes
All eight mandatory assignment scenarios pass end-to-end: invalid key seven retries and escalates, unanswered calls stay unconfirmed, contradictions invalidate prior confirmation, ambiguous times are never guessed, full slots offer alternatives, burning smells escalate, unknown RAG repair prices escalate, and do-not-call requests block future calls.

## [2:20–2:45] LangSmith Observability
Two verified LangSmith traces are recorded in the project: a complete successful workflow for Visit Eight moving through Calling, Detail, and Decision agents, and a human-handoff trace for Visit Six showing immediate escalation on a burning smell.

## [2:45–3:00] Closing
Shramii Voice AI Agent reduces wasted technician trips, protects customer safety, prevents duplicate bookings, and escalates cleanly when human judgment is needed. Thank you for watching.
