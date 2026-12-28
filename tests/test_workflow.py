"""Deterministic end-to-end LangGraph workflow tests using controlled mocks."""

from __future__ import annotations

from typing import Any, Optional

from src.agents.calling_agent import CallingAgent
from src.agents.decision_agent import DecisionAgent
from src.agents.detail_agent import DetailAgent
from src.db.postgres import DatabaseConnectionError
from src.workflow.graph import WorkflowResult, build_workflow, run_workflow
from tests.test_calling_agent import InMemoryPersistence
from tests.test_decision_agent import InMemoryScheduleDB


def _build_test_graph(
    call_store: InMemoryPersistence,
    sched_db: InMemoryScheduleDB,
    *,
    failing_assign: Any = None,
    failing_detail: Any = None,
):
    c_agent = CallingAgent(
        is_dnc_fn=call_store.is_dnc,
        mark_dnc_fn=call_store.mark_dnc,
        record_response_fn=call_store.record_response,
        update_status_fn=call_store.update_status,
        release_assignment_fn=call_store.release_assignment,
        save_transcript_fn=call_store.save_transcript,
    )
    d_agent = DetailAgent(
        use_mock=True,
        llm_extractor=failing_detail,
        save_extracted_fn=lambda **_: "mock-detail-id",
    )
    dec_agent = DecisionAgent(
        assign_slot_fn=failing_assign or sched_db.assign_slot,
        release_assignment_fn=sched_db.release_assignment,
        promote_waitlist_fn=sched_db.promote_waitlist,
        available_slots_fn=sched_db.available_slots,
        update_status_fn=sched_db.update_status,
        mark_dnc_fn=sched_db.mark_dnc,
        save_decision_log_fn=sched_db.save_log,
    )
    return build_workflow(
        calling_agent=c_agent,
        detail_agent=d_agent,
        decision_agent=dec_agent,
        update_status_fn=sched_db.update_status,
    )


def test_1_normal_confirmed_visit_path() -> None:
    """Confirmed visit with complete details routes Calling -> Detail -> Decision -> Scheduled."""
    call_store = InMemoryPersistence()
    sched_db = InMemoryScheduleDB()
    graph = _build_test_graph(call_store, sched_db)

    res = run_workflow(
        visit_id=1,
        customer_id=1,
        customer_name="Aarav Sharma",
        customer_phone="+919800000001",
        scheduled_date="2026-12-28",
        current_slot="09:00-11:00",
        dtmf_inputs=["1"],
        customer_utterances=["Split AC low cooling, near Metro Gate 2, 9 to 11 am."],
        compiled_graph=graph,
    )
    assert isinstance(res, WorkflowResult)
    assert res.workflow_status == "COMPLETED"
    assert res.booking_status == "SCHEDULED"
    assert res.assigned_technician_id == 1
    assert res.agent_steps == ["calling_agent", "detail_agent", "decision_agent"]


def test_2_cancellation_skips_detail_agent() -> None:
    """Cancellation routes Calling -> Decision (backfill) without running DetailAgent."""
    call_store = InMemoryPersistence()
    sched_db = InMemoryScheduleDB()
    graph = _build_test_graph(call_store, sched_db)

    res = run_workflow(
        visit_id=4,
        customer_id=4,
        customer_name="Neha Gupta",
        customer_phone="+919800000004",
        scheduled_date="2026-12-28",
        current_slot="11:00-13:00",
        dtmf_inputs=["2"],
        compiled_graph=graph,
    )
    assert res.workflow_status == "COMPLETED"
    assert res.booking_status == "CANCELLED"
    assert res.waitlist_promoted_visit_id == 100
    assert "detail_agent" not in res.agent_steps
    assert res.agent_steps == ["calling_agent", "decision_agent"]


def test_3_rescheduling_proceeds_through_detail_extraction() -> None:
    """Reschedule option 3 routes Calling -> Detail -> Decision for an available slot."""
    call_store = InMemoryPersistence()
    sched_db = InMemoryScheduleDB()
    graph = _build_test_graph(call_store, sched_db)

    res = run_workflow(
        visit_id=4,
        customer_id=4,
        customer_name="Neha Gupta",
        customer_phone="+919800000004",
        scheduled_date="2026-12-28",
        current_slot="11:00-13:00",
        dtmf_inputs=["3"],
        customer_utterances=["Window AC water leakage, near Apollo Pharmacy, 2 to 4 pm."],
        compiled_graph=graph,
    )
    assert res.workflow_status == "COMPLETED"
    assert res.booking_status == "SCHEDULED"
    assert res.assigned_slot == "14:00-16:00"
    assert res.agent_steps == ["calling_agent", "detail_agent", "decision_agent"]


def test_4_no_answer_terminates_without_booking() -> None:
    """No-answer terminates after CallingAgent without confirming or scheduling."""
    call_store = InMemoryPersistence()
    sched_db = InMemoryScheduleDB()
    graph = _build_test_graph(call_store, sched_db)

    res = run_workflow(
        visit_id=7,
        customer_id=7,
        customer_name="Deepak Nair",
        customer_phone="+919800000007",
        scheduled_date="2026-12-28",
        current_slot="14:00-16:00",
        call_answered=False,
        compiled_graph=graph,
    )
    assert res.call_outcome == "NO_ANSWER"
    assert res.booking_status == "NO_ANSWER"
    assert res.assigned_technician_id is None
    assert res.agent_steps == ["calling_agent"]


def test_5_do_not_call_terminates_safely() -> None:
    """Do-not-call opt-out terminates immediately after CallingAgent."""
    call_store = InMemoryPersistence()
    sched_db = InMemoryScheduleDB()
    graph = _build_test_graph(call_store, sched_db)

    res = run_workflow(
        visit_id=7,
        customer_id=7,
        customer_name="Deepak Nair",
        customer_phone="+919800000007",
        scheduled_date="2026-12-28",
        current_slot="14:00-16:00",
        dtmf_inputs=["1"],
        customer_utterances=["Do not call me again."],
        compiled_graph=graph,
    )
    assert res.call_outcome == "DO_NOT_CALL"
    assert res.booking_status == "DO_NOT_CALL"
    assert res.agent_steps == ["calling_agent"]


def test_6_invalid_keypad_routes_to_human_handoff() -> None:
    """Exhausted invalid keypad input routes CallingAgent -> Human Handoff."""
    call_store = InMemoryPersistence()
    sched_db = InMemoryScheduleDB()
    graph = _build_test_graph(call_store, sched_db)

    res = run_workflow(
        visit_id=7,
        customer_id=7,
        customer_name="Deepak Nair",
        customer_phone="+919800000007",
        scheduled_date="2026-12-28",
        current_slot="14:00-16:00",
        dtmf_inputs=["7"],
        compiled_graph=graph,
    )
    assert res.call_outcome == "INVALID_MAX_RETRIES"
    assert res.booking_status == "ESCALATED"
    assert res.escalation_required is True
    assert res.agent_steps == ["calling_agent", "human_handoff"]


def test_7_urgent_safety_issue_routes_directly_to_escalation() -> None:
    """Burning smell escalates directly from DetailAgent to Human Handoff."""
    call_store = InMemoryPersistence()
    sched_db = InMemoryScheduleDB()
    graph = _build_test_graph(call_store, sched_db)

    res = run_workflow(
        visit_id=7,
        customer_id=7,
        customer_name="Deepak Nair",
        customer_phone="+919800000007",
        scheduled_date="2026-12-28",
        current_slot="14:00-16:00",
        dtmf_inputs=["1"],
        customer_utterances=["There is a burning smell from my Split AC near BDA Complex."],
        compiled_graph=graph,
    )
    assert res.workflow_status == "ESCALATED"
    assert res.booking_status == "ESCALATED"
    assert res.escalation_required is True
    assert res.agent_steps == ["calling_agent", "detail_agent", "human_handoff"]


def test_8_ambiguous_details_do_not_reach_booking() -> None:
    """Ambiguous slot routes DetailAgent -> Human Handoff without reaching DecisionAgent."""
    call_store = InMemoryPersistence()
    sched_db = InMemoryScheduleDB()
    graph = _build_test_graph(call_store, sched_db)

    res = run_workflow(
        visit_id=7,
        customer_id=7,
        customer_name="Deepak Nair",
        customer_phone="+919800000007",
        scheduled_date="2026-12-28",
        current_slot="14:00-16:00",
        dtmf_inputs=["3"],
        customer_utterances=[
            "Split AC not cooling, near BDA Complex, come sometime after lunch, maybe."
        ],
        compiled_graph=graph,
    )
    assert res.workflow_status == "ESCALATED"
    assert res.escalation_required is True
    assert res.assigned_technician_id is None
    assert "decision_agent" not in res.agent_steps


def test_9_unsupported_appliance_routes_to_escalation() -> None:
    """Unsupported appliance escalates from DetailAgent to Human Handoff."""
    call_store = InMemoryPersistence()
    sched_db = InMemoryScheduleDB()
    graph = _build_test_graph(call_store, sched_db)

    res = run_workflow(
        visit_id=7,
        customer_id=7,
        customer_name="Deepak Nair",
        customer_phone="+919800000007",
        scheduled_date="2026-12-28",
        current_slot="14:00-16:00",
        dtmf_inputs=["1"],
        customer_utterances=["My solar water heater is leaking near BDA Complex, 2 to 4 pm."],
        compiled_graph=graph,
    )
    assert res.workflow_status == "ESCALATED"
    assert res.escalation_required is True
    assert res.agent_steps == ["calling_agent", "detail_agent", "human_handoff"]


def test_10_decision_agent_result_becomes_final_workflow_result() -> None:
    """DecisionAgent output fields populate the final WorkflowResult."""
    call_store = InMemoryPersistence()
    sched_db = InMemoryScheduleDB()
    graph = _build_test_graph(call_store, sched_db)

    res = run_workflow(
        visit_id=1,
        customer_id=1,
        customer_name="Aarav Sharma",
        customer_phone="+919800000001",
        scheduled_date="2026-12-28",
        current_slot="09:00-11:00",
        dtmf_inputs=["1"],
        compiled_graph=graph,
    )
    assert res.decision_result is not None
    assert res.decision_result["action"] == "SCHEDULE"
    assert res.booking_status == "SCHEDULED"
    assert res.assigned_technician_id == 1


def test_11_node_exception_produces_explicit_failure() -> None:
    """Unhandled node error is caught at workflow boundary and sets workflow_status='FAILED'."""
    call_store = InMemoryPersistence()
    sched_db = InMemoryScheduleDB()

    def boom(_text: str) -> Any:
        raise RuntimeError("Unexpected extractor crash")

    graph = _build_test_graph(call_store, sched_db, failing_detail=boom)
    res = run_workflow(
        visit_id=7,
        customer_id=7,
        customer_name="Deepak Nair",
        customer_phone="+919800000007",
        scheduled_date="2026-12-28",
        current_slot="14:00-16:00",
        dtmf_inputs=["1"],
        customer_utterances=["AC not cooling."],
        compiled_graph=graph,
    )
    assert res.workflow_status == "FAILED"
    assert res.error_message is not None and "Unexpected extractor crash" in res.error_message
    assert res.assigned_technician_id is None
    assert res.booking_status == "ESCALATED"


def test_12_database_failure_never_produces_false_success() -> None:
    """DatabaseConnectionError in DecisionAgent yields FAILED workflow without booking."""
    call_store = InMemoryPersistence()
    sched_db = InMemoryScheduleDB()

    def db_down(*_: Any) -> Optional[int]:
        raise DatabaseConnectionError("PostgreSQL connection lost")

    graph = _build_test_graph(call_store, sched_db, failing_assign=db_down)
    res = run_workflow(
        visit_id=7,
        customer_id=7,
        customer_name="Deepak Nair",
        customer_phone="+919800000007",
        scheduled_date="2026-12-28",
        current_slot="14:00-16:00",
        dtmf_inputs=["1"],
        compiled_graph=graph,
    )
    assert res.workflow_status == "FAILED"
    assert res.error_message is not None and "PostgreSQL connection lost" in res.error_message
    assert res.assigned_technician_id is None


def test_13_repeated_workflow_execution_no_duplicate_booking() -> None:
    """Running the workflow twice for the same confirmed visit does not duplicate bookings."""
    call_store = InMemoryPersistence()
    sched_db = InMemoryScheduleDB()
    graph = _build_test_graph(call_store, sched_db)

    res1 = run_workflow(
        visit_id=1,
        customer_id=1,
        customer_name="Aarav Sharma",
        customer_phone="+919800000001",
        scheduled_date="2026-12-28",
        current_slot="09:00-11:00",
        dtmf_inputs=["1"],
        compiled_graph=graph,
    )
    res2 = run_workflow(
        visit_id=1,
        customer_id=1,
        customer_name="Aarav Sharma",
        customer_phone="+919800000001",
        scheduled_date="2026-12-28",
        current_slot="09:00-11:00",
        dtmf_inputs=["1"],
        compiled_graph=graph,
    )
    assert res1.assigned_technician_id == 1
    assert res2.assigned_technician_id == 1
    assert len([v for v in sched_db.final_schedule if v == 1]) == 1


def test_14_langsmith_disabled_for_offline_and_placeholder_keys(
    monkeypatch: Any,
) -> None:
    """Offline mode and placeholder LangSmith keys explicitly disable tracing to prevent 403s."""
    import os
    from src.workflow.graph import configure_langsmith

    monkeypatch.setenv("LANGSMITH_TRACING", "true")
    monkeypatch.setenv("LANGCHAIN_TRACING_V2", "true")
    monkeypatch.setenv("LANGSMITH_API_KEY", "your_langsmith_api_key_here")
    assert configure_langsmith(disable_tracing=False) is False
    assert os.environ["LANGSMITH_TRACING"] == "false"
    assert os.environ["LANGCHAIN_TRACING_V2"] == "false"

    monkeypatch.setenv("LANGSMITH_TRACING", "true")
    monkeypatch.setenv("LANGSMITH_API_KEY", "ls_real_looking_key_for_test")
    assert configure_langsmith(disable_tracing=True) is False
    assert os.environ["LANGSMITH_TRACING"] == "false"
    assert os.environ["LANGCHAIN_TRACING_V2"] == "false"
