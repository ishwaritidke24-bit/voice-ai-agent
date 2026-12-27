"""Deterministic unit tests for CallingAgent using controlled persistence mocks."""

from __future__ import annotations

from typing import Any, Optional
import pytest

from src.agents.calling_agent import CallingAgent, CallingAgentResult
from src.db.postgres import DatabaseConnectionError


class InMemoryPersistence:
    """Controlled mock persistence simulating PostgreSQL and MongoDB state."""

    def __init__(self) -> None:
        self.dnc_customers: set[int] = set()
        self.visit_status: dict[int, str] = {1: "PENDING"}
        self.assigned_slots: dict[int, str] = {1: "09:00-11:00"}
        self.call_responses: list[dict[str, Any]] = []
        self.transcripts: list[dict[str, Any]] = []

    def is_dnc(self, customer_id: int) -> bool:
        return customer_id in self.dnc_customers

    def mark_dnc(self, customer_id: int, visit_id: int) -> Optional[dict]:
        self.dnc_customers.add(customer_id)
        self.visit_status[visit_id] = "DO_NOT_CALL"
        freed = self.assigned_slots.pop(visit_id, None)
        return {"time_slot": freed} if freed else None

    def record_response(
        self,
        *,
        visit_id: int,
        customer_id: int,
        answered: bool,
        dtmf_key: Optional[str],
        is_valid_key: bool,
        outcome: str,
    ) -> int:
        self.call_responses.append(
            {
                "visit_id": visit_id,
                "customer_id": customer_id,
                "answered": answered,
                "dtmf_key": dtmf_key,
                "is_valid_key": is_valid_key,
                "outcome": outcome,
            }
        )
        return len(self.call_responses)

    def update_status(self, visit_id: int, new_status: str) -> None:
        self.visit_status[visit_id] = new_status

    def release_assignment(self, visit_id: int, new_status: str) -> Optional[dict]:
        self.visit_status[visit_id] = new_status
        freed = self.assigned_slots.pop(visit_id, None)
        return {"time_slot": freed} if freed else None

    def save_transcript(
        self,
        *,
        visit_id: int,
        customer_id: int,
        scheduled_date: str,
        turns: list[dict[str, Any]],
        has_contradiction: bool = False,
    ) -> str:
        self.transcripts.append(
            {
                "visit_id": visit_id,
                "customer_id": customer_id,
                "scheduled_date": scheduled_date,
                "turns": turns,
                "has_contradiction": has_contradiction,
            }
        )
        return f"mock-mongo-{len(self.transcripts)}"


def _make_agent(store: InMemoryPersistence) -> CallingAgent:
    return CallingAgent(
        is_dnc_fn=store.is_dnc,
        mark_dnc_fn=store.mark_dnc,
        record_response_fn=store.record_response,
        update_status_fn=store.update_status,
        release_assignment_fn=store.release_assignment,
        save_transcript_fn=store.save_transcript,
    )


def test_1_valid_confirmation() -> None:
    """Option 1 confirms the visit, records response, and preserves transcript."""
    store = InMemoryPersistence()
    res = _make_agent(store).run(
        visit_id=1,
        customer_id=101,
        customer_name="Aarav Sharma",
        scheduled_date="2026-12-28",
        current_slot="09:00-11:00",
        dtmf_inputs=["1"],
    )
    assert isinstance(res, CallingAgentResult)
    assert res.call_status == "CONFIRMED"
    assert res.appointment_status == "CONFIRMED"
    assert res.requires_follow_up is True
    assert store.visit_status[1] == "CONFIRMED"
    assert store.call_responses[-1]["dtmf_key"] == "1"
    assert len(store.transcripts) == 1
    assert any(t.dtmf_key == "1" for t in res.transcript)


def test_2_cancellation_releases_slot() -> None:
    """Option 2 cancels the visit and releases the assigned slot."""
    store = InMemoryPersistence()
    res = _make_agent(store).run(
        visit_id=1,
        customer_id=101,
        customer_name="Aarav Sharma",
        scheduled_date="2026-12-28",
        current_slot="09:00-11:00",
        dtmf_inputs=["2"],
    )
    assert res.call_status == "CANCELLED"
    assert res.appointment_status == "CANCELLED"
    assert res.requires_follow_up is False
    assert store.visit_status[1] == "CANCELLED"
    assert 1 not in store.assigned_slots


def test_3_reschedule_request_does_not_invent_slot() -> None:
    """Option 3 marks visit RESCHEDULE_REQUESTED and requires follow-up."""
    store = InMemoryPersistence()
    res = _make_agent(store).run(
        visit_id=1,
        customer_id=101,
        customer_name="Aarav Sharma",
        scheduled_date="2026-12-28",
        current_slot="09:00-11:00",
        dtmf_inputs=["3"],
    )
    assert res.call_status == "RESCHEDULE_REQUESTED"
    assert res.appointment_status == "RESCHEDULE_REQUESTED"
    assert res.requires_follow_up is True
    assert store.visit_status[1] == "RESCHEDULE_REQUESTED"


def test_4_invalid_keypad_input_saves_attempts_and_escalates() -> None:
    """Pressing 7 records invalid attempt, re-prompts, and never confirms/cancels."""
    store = InMemoryPersistence()
    res = _make_agent(store).run(
        visit_id=1,
        customer_id=101,
        customer_name="Aarav Sharma",
        scheduled_date="2026-12-28",
        current_slot="09:00-11:00",
        dtmf_inputs=["7"],
    )
    assert res.call_status == "INVALID_MAX_RETRIES"
    assert res.appointment_status == "ESCALATED"
    assert store.visit_status[1] == "ESCALATED"
    assert store.call_responses[0]["dtmf_key"] == "7"
    assert store.call_responses[0]["is_valid_key"] is False
    assert any("Invalid input '7'" in t.text for t in res.transcript)


def test_5_no_answer_recorded_without_confirmation() -> None:
    """Unanswered call records NO_ANSWER and never assumes confirmation."""
    store = InMemoryPersistence()
    res = _make_agent(store).run(
        visit_id=1,
        customer_id=101,
        customer_name="Aarav Sharma",
        scheduled_date="2026-12-28",
        current_slot="09:00-11:00",
        call_answered=False,
    )
    assert res.call_status == "NO_ANSWER"
    assert res.appointment_status == "NO_ANSWER"
    assert store.visit_status[1] == "NO_ANSWER"
    assert store.call_responses[0]["answered"] is False


def test_6_contradictory_confirmation_invalidated_and_preserved() -> None:
    """Pressing 1 then saying 'Actually, I will not be home.' invalidates confirmation."""
    store = InMemoryPersistence()
    res = _make_agent(store).run(
        visit_id=1,
        customer_id=101,
        customer_name="Aarav Sharma",
        scheduled_date="2026-12-28",
        current_slot="09:00-11:00",
        dtmf_inputs=["1"],
        customer_utterances=["Actually, I will not be home."],
    )
    assert res.contradiction_detected is True
    assert res.appointment_status == "RESCHEDULE_REQUESTED"
    assert res.requires_follow_up is True
    assert store.visit_status[1] == "RESCHEDULE_REQUESTED"
    assert 1 not in store.assigned_slots
    assert store.transcripts[0]["has_contradiction"] is True
    texts = [t.text for t in res.transcript]
    assert "Pressed 1" in texts
    assert "Actually, I will not be home." in texts


def test_7_do_not_call_opt_out_persists_immediately() -> None:
    """'Do not call me again' immediately persists DNC and terminates workflow."""
    store = InMemoryPersistence()
    res = _make_agent(store).run(
        visit_id=1,
        customer_id=101,
        customer_name="Aarav Sharma",
        scheduled_date="2026-12-28",
        current_slot="09:00-11:00",
        dtmf_inputs=["1"],
        customer_utterances=["Do not call me again."],
    )
    assert res.call_status == "DO_NOT_CALL"
    assert res.appointment_status == "DO_NOT_CALL"
    assert res.do_not_call is True
    assert res.requires_follow_up is False
    assert 101 in store.dnc_customers
    assert store.visit_status[1] == "DO_NOT_CALL"
    assert any("Do not call me again." in t.text for t in res.transcript)


def test_8_future_call_blocked_after_opt_out() -> None:
    """Once customer has do_not_call=TRUE, subsequent call attempts are blocked."""
    store = InMemoryPersistence()
    store.dnc_customers.add(101)
    res = _make_agent(store).run(
        visit_id=1,
        customer_id=101,
        customer_name="Aarav Sharma",
        scheduled_date="2026-12-28",
        current_slot="09:00-11:00",
        dtmf_inputs=["1"],
    )
    assert res.call_status == "DO_NOT_CALL"
    assert res.do_not_call is True
    assert res.requires_follow_up is False
    assert len(store.call_responses) == 0


def test_9_postgres_persistence_failure_propagates() -> None:
    """PostgreSQL write errors must raise explicitly and never be silently ignored."""
    store = InMemoryPersistence()

    def failing_record(**_: Any) -> int:
        raise DatabaseConnectionError("PostgreSQL connection lost")

    agent = CallingAgent(
        is_dnc_fn=store.is_dnc,
        mark_dnc_fn=store.mark_dnc,
        record_response_fn=failing_record,
        update_status_fn=store.update_status,
        release_assignment_fn=store.release_assignment,
        save_transcript_fn=store.save_transcript,
    )
    with pytest.raises(DatabaseConnectionError, match="PostgreSQL connection lost"):
        agent.run(
            visit_id=1,
            customer_id=101,
            customer_name="Aarav Sharma",
            scheduled_date="2026-12-28",
            current_slot="09:00-11:00",
            dtmf_inputs=["1"],
        )


def test_10_mongo_transcript_failure_propagates() -> None:
    """MongoDB transcript write errors must raise explicitly and never be silently ignored."""
    store = InMemoryPersistence()

    def failing_mongo(**_: Any) -> str:
        raise DatabaseConnectionError("MongoDB write failed")

    agent = CallingAgent(
        is_dnc_fn=store.is_dnc,
        mark_dnc_fn=store.mark_dnc,
        record_response_fn=store.record_response,
        update_status_fn=store.update_status,
        release_assignment_fn=store.release_assignment,
        save_transcript_fn=failing_mongo,
    )
    with pytest.raises(DatabaseConnectionError, match="MongoDB write failed"):
        agent.run(
            visit_id=1,
            customer_id=101,
            customer_name="Aarav Sharma",
            scheduled_date="2026-12-28",
            current_slot="09:00-11:00",
            dtmf_inputs=["1"],
        )
