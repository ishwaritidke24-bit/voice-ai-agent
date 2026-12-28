"""Integrated LangGraph workflow tests for all 8 mandatory assignment scenarios."""

from __future__ import annotations

from scripts.demo import DemoStateStore, build_demo_graph
from src.rag.knowledge_base import ApplianceKnowledgeBase
from src.workflow.graph import run_workflow


def _setup():
    store = DemoStateStore()
    kb = ApplianceKnowledgeBase(use_mock=True)
    graph = build_demo_graph(store, kb)
    return store, graph


def test_scenario_1_invalid_key_7() -> None:
    """Scenario 1: Customer presses 7 -> invalid key logged, never confirmed, escalates."""
    store, graph = _setup()
    res = run_workflow(
        visit_id=1,
        customer_id=1,
        customer_name="Aarav Sharma",
        customer_phone="+919800000001",
        scheduled_date=store.tomorrow,
        current_slot="09:00-11:00",
        dtmf_inputs=["7"],
        compiled_graph=graph,
    )
    assert res.agent_steps == ["calling_agent", "human_handoff"]
    assert res.call_outcome == "INVALID_MAX_RETRIES"
    assert res.booking_status == "ESCALATED"
    assert res.escalation_required is True
    assert store.call_responses[0]["dtmf_key"] == "7"
    assert store.call_responses[0]["is_valid_key"] is False


def test_scenario_2_no_answer() -> None:
    """Scenario 2: Unanswered call -> NO_ANSWER recorded, never confirmed or assigned."""
    store, graph = _setup()
    res = run_workflow(
        visit_id=2,
        customer_id=2,
        customer_name="Priya Verma",
        customer_phone="+919800000002",
        scheduled_date=store.tomorrow,
        current_slot="09:00-11:00",
        call_answered=False,
        compiled_graph=graph,
    )
    assert res.agent_steps == ["calling_agent"]
    assert res.call_outcome == "NO_ANSWER"
    assert res.booking_status == "NO_ANSWER"
    assert res.assigned_technician_id is None
    assert store.call_responses[0]["answered"] is False
    assert store.visits[2]["status"] == "NO_ANSWER"


def test_scenario_3_contradictory_response() -> None:
    """Scenario 3: Press 1 then 'Actually, I will not be home.' -> preserved & invalidated."""
    store, graph = _setup()
    res = run_workflow(
        visit_id=3,
        customer_id=3,
        customer_name="Rohan Mehta",
        customer_phone="+919800000003",
        scheduled_date=store.tomorrow,
        current_slot="09:00-11:00",
        dtmf_inputs=["1"],
        customer_utterances=["Actually, I will not be home."],
        compiled_graph=graph,
    )
    assert res.agent_steps == ["calling_agent", "human_handoff"]
    assert res.booking_status == "ESCALATED"
    assert res.escalation_required is True
    assert 3 not in store.final_schedule
    assert store.transcripts[0]["has_contradiction"] is True
    turns_text = [t["text"] for t in store.transcripts[0]["turns"]]
    assert "Pressed 1" in turns_text
    assert "Actually, I will not be home." in turns_text


def test_scenario_4_ambiguous_time_after_lunch_maybe() -> None:
    """Scenario 4: 'Come sometime after lunch, maybe.' -> slot stays None, escalates."""
    store, graph = _setup()
    res = run_workflow(
        visit_id=5,
        customer_id=5,
        customer_name="Karan Joshi",
        customer_phone="+919800000005",
        scheduled_date=store.tomorrow,
        current_slot="11:00-13:00",
        dtmf_inputs=["3"],
        customer_utterances=[
            "Washing Machine drainage blocked, near Water Tank, come sometime after lunch, maybe."
        ],
        compiled_graph=graph,
    )
    assert res.agent_steps == ["calling_agent", "detail_agent", "human_handoff"]
    assert res.detail_result is not None
    assert res.detail_result["preferred_time_slot"] is None
    assert res.detail_result["ambiguous_slot"] is True
    assert res.booking_status == "ESCALATED"
    assert res.escalation_required is True
    assert res.assigned_technician_id is None
    assert "details extracted cleanly" not in (res.escalation_reason or "").lower()
    assert "ambiguous" in res.decision_reason.lower()


def test_scenario_5_full_requested_slot_not_overbooked() -> None:
    """Scenario 5: Requesting full 09:00-11:00 slot -> alternatives offered, not overbooked."""
    store, graph = _setup()
    res = run_workflow(
        visit_id=8,
        customer_id=8,
        customer_name="Sunita Rao",
        customer_phone="+919800000008",
        scheduled_date=store.tomorrow,
        current_slot="14:00-16:00",
        dtmf_inputs=["3"],
        customer_utterances=["Washing Machine door lock stuck, near Cool Joint, 9 to 11 am."],
        compiled_graph=graph,
    )
    assert res.agent_steps == ["calling_agent", "detail_agent", "decision_agent", "human_handoff"]
    assert res.booking_status == "ESCALATED"
    assert res.escalation_required is True
    assert res.assigned_technician_id is None
    assert res.decision_result is not None
    assert "09:00-11:00" not in res.decision_result["alternative_slots"]
    assert "14:00-16:00" in res.decision_result["alternative_slots"]


def test_scenario_6_urgent_safety_burning_smell() -> None:
    """Scenario 6: Burning smell -> urgent safety escalation before DecisionAgent."""
    store, graph = _setup()
    res = run_workflow(
        visit_id=6,
        customer_id=6,
        customer_name="Ananya Iyer",
        customer_phone="+919800000006",
        scheduled_date=store.tomorrow,
        current_slot="11:00-13:00",
        dtmf_inputs=["1"],
        customer_utterances=["There is a burning smell coming from my Microwave near Sony Signal."],
        compiled_graph=graph,
    )
    assert res.agent_steps == ["calling_agent", "detail_agent", "human_handoff"]
    assert res.detail_result is not None
    assert res.detail_result["is_urgent_safety_issue"] is True
    assert res.booking_status == "ESCALATED"
    assert res.escalation_required is True


def test_scenario_7_unknown_repair_cost_via_rag() -> None:
    """Scenario 7: Unknown repair cost -> RAG finds no match, escalates without inventing price."""
    store, graph = _setup()
    res = run_workflow(
        visit_id=9,
        customer_id=9,
        customer_name="Amit Kulkarni",
        customer_phone="+919800000009",
        scheduled_date=store.tomorrow,
        current_slot="16:00-18:00",
        dtmf_inputs=["1"],
        customer_utterances=[
            "How much does Split AC inverter PCB board replacement cost? Near Balewadi High Street, 4 to 6 pm."
        ],
        compiled_graph=graph,
    )
    assert res.agent_steps == ["calling_agent", "detail_agent", "human_handoff"]
    assert res.detail_result is not None
    assert res.detail_result["unknown_cost_query"] is True
    assert res.detail_result["rag_cost_found"] is False
    assert res.booking_status == "ESCALATED"
    assert res.escalation_required is True
    assert "unknown repair cost" in (res.escalation_reason or "").lower()


def test_scenario_8_persistent_do_not_call() -> None:
    """Scenario 8: 'Do not call me again.' -> persists DNC and blocks subsequent calls."""
    store, graph = _setup()
    res1 = run_workflow(
        visit_id=10,
        customer_id=10,
        customer_name="Pooja Desai",
        customer_phone="+919800000010",
        scheduled_date=store.tomorrow,
        current_slot="16:00-18:00",
        dtmf_inputs=["1"],
        customer_utterances=["Do not call me again."],
        compiled_graph=graph,
    )
    assert res1.agent_steps == ["calling_agent"]
    assert res1.call_outcome == "DO_NOT_CALL"
    assert res1.booking_status == "DO_NOT_CALL"
    assert 10 in store.dnc_customers
    assert 10 not in store.final_schedule

    responses_before = len(store.call_responses)
    res2 = run_workflow(
        visit_id=10,
        customer_id=10,
        customer_name="Pooja Desai",
        customer_phone="+919800000010",
        scheduled_date=store.tomorrow,
        current_slot="16:00-18:00",
        dtmf_inputs=["1"],
        compiled_graph=graph,
    )
    assert res2.call_outcome == "DO_NOT_CALL"
    assert res2.booking_status == "DO_NOT_CALL"
    assert len(store.call_responses) == responses_before


def test_scenario_9_cancellation_backfills_waitlist() -> None:
    """Bonus integrated check: Cancelling 11:00-13:00 promotes priority-1 waiting-list customer."""
    store, graph = _setup()
    res = run_workflow(
        visit_id=4,
        customer_id=4,
        customer_name="Neha Gupta",
        customer_phone="+919800000004",
        scheduled_date=store.tomorrow,
        current_slot="11:00-13:00",
        dtmf_inputs=["2"],
        compiled_graph=graph,
    )
    assert res.agent_steps == ["calling_agent", "decision_agent"]
    assert res.booking_status == "CANCELLED"
    assert res.waitlist_promoted_visit_id == 100
    assert store.waiting_list[0]["status"] == "PROMOTED"
