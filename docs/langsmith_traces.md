# Verified LangSmith Execution Traces

- **Project:** `shramii-voice-ai-agent` (`0a078db7-4da8-4d3c-a6e6-45fd663af664`)
- **Workspace ID:** `1df3053d-6d67-4f0e-b137-e0fd1c0b544c`
- **Data Isolation:** Both traces were captured using isolated synthetic data (`DemoStateStore` + `build_demo_graph`) without modifying live PostgreSQL or MongoDB records.

## 1. Successful Workflow Trace (`visit-8-workflow`)
- **Trace ID:** `01a2c086-8f8a-73c3-ba80-c7809123b165`
- **Workflow Path:** `calling_agent -> detail_agent -> decision_agent`
- **Outcome:** `workflow_status=COMPLETED`, `booking_status=SCHEDULED`
- **LangSmith URL:** https://smith.langchain.com/o/1df3053d-6d67-4f0e-b137-e0fd1c0b544c/projects/p/0a078db7-4da8-4d3c-a6e6-45fd663af664/r/01a2c086-8f8a-73c3-ba80-c7809123b165?poll=true

## 2. Human-Handoff / Escalation Trace (`visit-6-workflow`)
- **Trace ID:** `01a2c086-93d4-7fa6-898a-660e324a5368`
- **Workflow Path:** `calling_agent -> detail_agent -> human_handoff`
- **Outcome:** `workflow_status=ESCALATED`, `booking_status=ESCALATED`
- **Escalation Reason:** `Urgent safety hazard reported (burning smell, smoke, sparks, or electrical/gas issue).`
- **LangSmith URL:** https://smith.langchain.com/o/1df3053d-6d67-4f0e-b137-e0fd1c0b544c/projects/p/0a078db7-4da8-4d3c-a6e6-45fd663af664/r/01a2c086-93d4-7fa6-898a-660e324a5368?poll=true
