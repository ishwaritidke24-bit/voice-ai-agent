"""Calling Agent: simulates outbound confirmation calls with DTMF, retries, DNC, and contradictions."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Callable, Optional
from pydantic import BaseModel, Field

from src.db import mongo as mongo_db
from src.db import postgres as pg_db
from src.schemas import AgentState, BookingStatus, CallOutcome, TranscriptTurnModel

VALID_DTMF_KEYS = {"1", "2", "3"}

DNC_PHRASES: tuple[str, ...] = (
    "do not call me again",
    "don't call me again",
    "dont call me again",
    "stop calling",
    "never call me",
    "remove my number",
    "mujhe call mat karo",
    "dobara call mat karna",
)

CONTRADICTION_PHRASES: tuple[str, ...] = (
    "will not be home",
    "won't be home",
    "wont be home",
    "not at home",
    "not be available",
    "won't be available",
    "cannot make it",
    "can't make it",
    "ghar par nahi",
    "ghar pe nahi",
)

IVR_GREETING = (
    "Hello {customer_name}, this is Shramii Home Appliance Repair calling to confirm "
    "your visit tomorrow ({scheduled_date}) at {current_slot}. "
    "Press 1 to confirm, 2 to cancel, or 3 to reschedule."
)


class CallingAgentResult(BaseModel):
    """Structured Pydantic output from the Calling Agent."""

    customer_id: int
    visit_id: int
    call_status: CallOutcome
    customer_response: Optional[str] = None
    appointment_status: BookingStatus
    requires_follow_up: bool
    do_not_call: bool = False
    contradiction_detected: bool = False
    freed_assignment: Optional[dict[str, Any]] = None
    transcript: list[TranscriptTurnModel] = Field(default_factory=list)
    reason: str

    def to_state_update(self) -> dict[str, Any]:
        """Convert result into a LangGraph AgentState partial update dictionary."""
        return {
            "call_outcome": self.call_status,
            "booking_status": self.appointment_status,
            "escalation_required": self.appointment_status == "ESCALATED"
            or self.contradiction_detected,
            "escalation_reason": self.reason
            if (self.appointment_status == "ESCALATED" or self.contradiction_detected)
            else None,
            "decision_reason": self.reason,
            "transcript": [turn.model_dump() for turn in self.transcript],
            "agent_steps": ["calling_agent"],
        }


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _turn(
    speaker: str, text: str, dtmf_key: Optional[str] = None
) -> TranscriptTurnModel:
    return TranscriptTurnModel(
        speaker=speaker,  # type: ignore[arg-type]
        text=text,
        dtmf_key=dtmf_key,
        timestamp=_now_iso(),
    )


def _is_dnc_utterance(utterances: list[str]) -> bool:
    combined = " ".join(utterances).lower()
    return any(phrase in combined for phrase in DNC_PHRASES)


def _is_contradiction_utterance(utterances: list[str]) -> bool:
    combined = " ".join(utterances).lower()
    return any(phrase in combined for phrase in CONTRADICTION_PHRASES)


class CallingAgent:
    """Simulates an outbound customer confirmation call with strict DB persistence."""

    def __init__(
        self,
        is_dnc_fn: Optional[Callable[[int], bool]] = None,
        mark_dnc_fn: Optional[Callable[[int, int], Optional[dict]]] = None,
        record_response_fn: Optional[Callable[..., int]] = None,
        update_status_fn: Optional[Callable[[int, str], None]] = None,
        release_assignment_fn: Optional[Callable[[int, str], Optional[dict]]] = None,
        save_transcript_fn: Optional[Callable[..., str]] = None,
        max_invalid_retries: int = 2,
    ) -> None:
        self.is_dnc_fn = is_dnc_fn or pg_db.is_customer_do_not_call
        self.mark_dnc_fn = mark_dnc_fn or pg_db.mark_customer_do_not_call
        self.record_response_fn = record_response_fn or pg_db.record_call_response
        self.update_status_fn = update_status_fn or pg_db.update_visit_status
        self.release_assignment_fn = release_assignment_fn or pg_db.release_visit_assignment
        self.save_transcript_fn = save_transcript_fn or mongo_db.save_call_transcript
        self.max_invalid_retries = max_invalid_retries

    def run(
        self,
        *,
        visit_id: int,
        customer_id: int,
        customer_name: str,
        scheduled_date: str,
        current_slot: str,
        call_answered: bool = True,
        dtmf_inputs: Optional[list[str]] = None,
        customer_utterances: Optional[list[str]] = None,
    ) -> CallingAgentResult:
        """Execute simulated outbound call, persist responses & transcript, and return result."""
        transcript: list[TranscriptTurnModel] = []
        utterances = customer_utterances or []
        keys = dtmf_inputs or []

        # 1. Persistent Do-Not-Call guard before placing any call
        if self.is_dnc_fn(customer_id):
            transcript.append(
                _turn("system", f"Call blocked: customer {customer_id} has do_not_call=TRUE.")
            )
            self.save_transcript_fn(
                visit_id=visit_id,
                customer_id=customer_id,
                scheduled_date=scheduled_date,
                turns=[t.model_dump() for t in transcript],
                has_contradiction=False,
            )
            return CallingAgentResult(
                customer_id=customer_id,
                visit_id=visit_id,
                call_status="DO_NOT_CALL",
                customer_response=None,
                appointment_status="DO_NOT_CALL",
                requires_follow_up=False,
                do_not_call=True,
                transcript=transcript,
                reason="Customer has persistent do_not_call flag; outbound call blocked.",
            )

        # 2. Greet customer
        transcript.append(
            _turn(
                "agent",
                IVR_GREETING.format(
                    customer_name=customer_name,
                    scheduled_date=scheduled_date,
                    current_slot=current_slot,
                ),
            )
        )

        # 3. Unanswered call
        if not call_answered:
            transcript.append(_turn("system", "Call unanswered by customer."))
            self.record_response_fn(
                visit_id=visit_id,
                customer_id=customer_id,
                answered=False,
                dtmf_key=None,
                is_valid_key=False,
                outcome="NO_ANSWER",
            )
            self.update_status_fn(visit_id, "NO_ANSWER")
            self.save_transcript_fn(
                visit_id=visit_id,
                customer_id=customer_id,
                scheduled_date=scheduled_date,
                turns=[t.model_dump() for t in transcript],
                has_contradiction=False,
            )
            return CallingAgentResult(
                customer_id=customer_id,
                visit_id=visit_id,
                call_status="NO_ANSWER",
                customer_response=None,
                appointment_status="NO_ANSWER",
                requires_follow_up=True,
                do_not_call=False,
                transcript=transcript,
                reason="Customer did not answer the confirmation call.",
            )

        # 4. Process DTMF inputs (handling invalid keys & retries)
        selected_key: Optional[str] = None
        invalid_attempts = 0
        for key in keys:
            if key in VALID_DTMF_KEYS:
                selected_key = key
                transcript.append(_turn("customer", f"Pressed {key}", dtmf_key=key))
                break

            invalid_attempts += 1
            transcript.append(_turn("customer", f"Pressed {key}", dtmf_key=key))
            self.record_response_fn(
                visit_id=visit_id,
                customer_id=customer_id,
                answered=True,
                dtmf_key=key,
                is_valid_key=False,
                outcome="INVALID_KEY",
            )
            if invalid_attempts <= self.max_invalid_retries:
                transcript.append(
                    _turn(
                        "agent",
                        f"Invalid input '{key}'. Please press 1 to confirm, 2 to cancel, or 3 to reschedule.",
                    )
                )

        # 5. Check explicit Do-Not-Call opt-out utterances (preserve in transcript & persist immediately)
        for utt in utterances:
            transcript.append(_turn("customer", utt))

        if _is_dnc_utterance(utterances):
            self.record_response_fn(
                visit_id=visit_id,
                customer_id=customer_id,
                answered=True,
                dtmf_key=selected_key,
                is_valid_key=selected_key in VALID_DTMF_KEYS if selected_key else False,
                outcome="DO_NOT_CALL",
            )
            self.mark_dnc_fn(customer_id, visit_id)
            transcript.append(
                _turn("system", "Customer opted out (do_not_call=TRUE persisted). Call terminated.")
            )
            self.save_transcript_fn(
                visit_id=visit_id,
                customer_id=customer_id,
                scheduled_date=scheduled_date,
                turns=[t.model_dump() for t in transcript],
                has_contradiction=False,
            )
            return CallingAgentResult(
                customer_id=customer_id,
                visit_id=visit_id,
                call_status="DO_NOT_CALL",
                customer_response="; ".join(utterances),
                appointment_status="DO_NOT_CALL",
                requires_follow_up=False,
                do_not_call=True,
                transcript=transcript,
                reason="Customer requested not to be called again; do_not_call persisted.",
            )

        # 6. Exhausted retries or no valid DTMF key pressed
        if selected_key is None:
            self.update_status_fn(visit_id, "ESCALATED")
            self.save_transcript_fn(
                visit_id=visit_id,
                customer_id=customer_id,
                scheduled_date=scheduled_date,
                turns=[t.model_dump() for t in transcript],
                has_contradiction=False,
            )
            return CallingAgentResult(
                customer_id=customer_id,
                visit_id=visit_id,
                call_status="INVALID_MAX_RETRIES",
                customer_response=keys[-1] if keys else None,
                appointment_status="ESCALATED",
                requires_follow_up=True,
                do_not_call=False,
                transcript=transcript,
                reason="Customer provided only invalid keypad inputs; escalated for human follow-up.",
            )

        # 7. Valid key 1 (Confirm) — check for contradictory unavailability
        if selected_key == "1":
            if _is_contradiction_utterance(utterances):
                self.record_response_fn(
                    visit_id=visit_id,
                    customer_id=customer_id,
                    answered=True,
                    dtmf_key="1",
                    is_valid_key=True,
                    outcome="CONTRADICTION_RESCHEDULE",
                )
                self.release_assignment_fn(visit_id, "RESCHEDULE_REQUESTED")
                self.save_transcript_fn(
                    visit_id=visit_id,
                    customer_id=customer_id,
                    scheduled_date=scheduled_date,
                    turns=[t.model_dump() for t in transcript],
                    has_contradiction=True,
                )
                return CallingAgentResult(
                    customer_id=customer_id,
                    visit_id=visit_id,
                    call_status="RESCHEDULE_REQUESTED",
                    customer_response=f"1; {'; '.join(utterances)}",
                    appointment_status="RESCHEDULE_REQUESTED",
                    requires_follow_up=True,
                    do_not_call=False,
                    contradiction_detected=True,
                    transcript=transcript,
                    reason=(
                        "Customer pressed 1 to confirm but then stated they will not be home; "
                        "confirmation invalidated and old slot released."
                    ),
                )

            self.record_response_fn(
                visit_id=visit_id,
                customer_id=customer_id,
                answered=True,
                dtmf_key="1",
                is_valid_key=True,
                outcome="CONFIRMED",
            )
            self.update_status_fn(visit_id, "CONFIRMED")
            self.save_transcript_fn(
                visit_id=visit_id,
                customer_id=customer_id,
                scheduled_date=scheduled_date,
                turns=[t.model_dump() for t in transcript],
                has_contradiction=False,
            )
            return CallingAgentResult(
                customer_id=customer_id,
                visit_id=visit_id,
                call_status="CONFIRMED",
                customer_response="1",
                appointment_status="CONFIRMED",
                requires_follow_up=True,
                do_not_call=False,
                transcript=transcript,
                reason="Customer confirmed appointment via keypad option 1.",
            )

        # 8. Valid key 2 (Cancel) — release slot for waitlist backfill
        if selected_key == "2":
            self.record_response_fn(
                visit_id=visit_id,
                customer_id=customer_id,
                answered=True,
                dtmf_key="2",
                is_valid_key=True,
                outcome="CANCELLED",
            )
            freed = self.release_assignment_fn(visit_id, "CANCELLED")
            self.save_transcript_fn(
                visit_id=visit_id,
                customer_id=customer_id,
                scheduled_date=scheduled_date,
                turns=[t.model_dump() for t in transcript],
                has_contradiction=False,
            )
            return CallingAgentResult(
                customer_id=customer_id,
                visit_id=visit_id,
                call_status="CANCELLED",
                customer_response="2",
                appointment_status="CANCELLED",
                requires_follow_up=False,
                do_not_call=False,
                freed_assignment=freed,
                transcript=transcript,
                reason="Customer cancelled appointment via keypad option 2; slot released.",
            )

        # 9. Valid key 3 (Reschedule) — do not pick a new time arbitrarily
        self.record_response_fn(
            visit_id=visit_id,
            customer_id=customer_id,
            answered=True,
            dtmf_key="3",
            is_valid_key=True,
            outcome="RESCHEDULE_REQUESTED",
        )
        self.release_assignment_fn(visit_id, "RESCHEDULE_REQUESTED")
        self.save_transcript_fn(
            visit_id=visit_id,
            customer_id=customer_id,
            scheduled_date=scheduled_date,
            turns=[t.model_dump() for t in transcript],
            has_contradiction=False,
        )
        return CallingAgentResult(
            customer_id=customer_id,
            visit_id=visit_id,
            call_status="RESCHEDULE_REQUESTED",
            customer_response="3",
            appointment_status="RESCHEDULE_REQUESTED",
            requires_follow_up=True,
            do_not_call=False,
            transcript=transcript,
            reason="Customer requested reschedule via keypad option 3; awaiting preferred slot.",
        )


def calling_agent_node(state: AgentState) -> dict[str, Any]:
    """LangGraph-compatible node wrapper for CallingAgent."""
    agent = CallingAgent()
    result = agent.run(
        visit_id=state["visit_id"],
        customer_id=state["customer_id"],
        customer_name=state["customer_name"],
        scheduled_date=state["scheduled_date"],
        current_slot=state["current_slot"],
        call_answered=state.get("call_answered", True),
        dtmf_inputs=state.get("dtmf_inputs", []),
        customer_utterances=state.get("customer_utterances", []),
    )
    return result.to_state_update()
