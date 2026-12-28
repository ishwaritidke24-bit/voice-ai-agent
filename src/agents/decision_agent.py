"""Decision Agent: transactional technician scheduling, waitlist backfill, and escalation."""

from __future__ import annotations

from typing import Any, Callable, Literal, Optional
import psycopg
from pydantic import BaseModel, Field

from src.db import mongo as mongo_db
from src.db import postgres as pg_db
from src.schemas import AgentState, BookingStatus, CallOutcome


class DecisionAgentResult(BaseModel):
    """Structured Pydantic output from the Decision Agent."""

    action: Literal[
        "SCHEDULE", "BACKFILL", "CANCEL", "ESCALATE", "DO_NOT_CALL", "NO_ANSWER"
    ]
    visit_id: int
    customer_id: int
    assigned_technician_id: Optional[int] = None
    scheduled_date: Optional[str] = None
    time_slot: Optional[str] = None
    alternative_slots: list[str] = Field(default_factory=list)
    waitlist_promoted_visit_id: Optional[int] = None
    booking_status: BookingStatus
    escalation_required: bool = False
    escalation_reason: Optional[str] = None
    decision_reason: str = Field(..., min_length=1)
    success: bool = True

    def to_state_update(self) -> dict[str, Any]:
        """Convert result into a LangGraph AgentState partial update dictionary."""
        return {
            "assigned_technician_id": self.assigned_technician_id,
            "assigned_slot": self.time_slot,
            "booking_status": self.booking_status,
            "waitlist_promoted_visit_id": self.waitlist_promoted_visit_id,
            "escalation_required": self.escalation_required,
            "escalation_reason": self.escalation_reason,
            "decision_reason": self.decision_reason,
            "error_message": None if self.success else self.decision_reason,
            "agent_steps": ["decision_agent"],
        }


class DecisionAgent:
    """Makes transactional scheduling, waitlist backfill, and escalation decisions."""

    def __init__(
        self,
        assign_slot_fn: Optional[Callable[[int, str, str], Optional[int]]] = None,
        release_assignment_fn: Optional[Callable[[int, str], Optional[dict]]] = None,
        promote_waitlist_fn: Optional[Callable[[int, str, str], Optional[int]]] = None,
        available_slots_fn: Optional[Callable[[str], list[str]]] = None,
        update_status_fn: Optional[Callable[[int, str], None]] = None,
        mark_dnc_fn: Optional[Callable[[int, int], Optional[dict]]] = None,
        save_decision_log_fn: Optional[Callable[..., str]] = None,
    ) -> None:
        self.assign_slot_fn = assign_slot_fn or pg_db.assign_technician_slot
        self.release_assignment_fn = release_assignment_fn or pg_db.release_visit_assignment
        self.promote_waitlist_fn = promote_waitlist_fn or pg_db.promote_from_waitlist
        self.available_slots_fn = available_slots_fn or pg_db.get_available_slots
        self.update_status_fn = update_status_fn or pg_db.update_visit_status
        self.mark_dnc_fn = mark_dnc_fn or pg_db.mark_customer_do_not_call
        self.save_decision_log_fn = save_decision_log_fn or mongo_db.save_decision_log

    def _persist_log(self, result: DecisionAgentResult) -> None:
        self.save_decision_log_fn(
            visit_id=result.visit_id,
            agent_name="decision_agent",
            action=result.action,
            reason=result.decision_reason,
            booking_status=result.booking_status,
            technician_id=result.assigned_technician_id,
            time_slot=result.time_slot,
            waitlist_promoted_visit_id=result.waitlist_promoted_visit_id,
        )

    def _escalate(
        self,
        *,
        visit_id: int,
        customer_id: int,
        scheduled_date: str,
        reason: str,
        release_slot: bool = False,
        alternative_slots: Optional[list[str]] = None,
        success: bool = True,
    ) -> DecisionAgentResult:
        try:
            if release_slot:
                self.release_assignment_fn(visit_id, "ESCALATED")
            else:
                self.update_status_fn(visit_id, "ESCALATED")
        except (pg_db.DatabaseConnectionError, psycopg.Error) as exc:
            return DecisionAgentResult(
                action="ESCALATE",
                visit_id=visit_id,
                customer_id=customer_id,
                scheduled_date=scheduled_date,
                booking_status="ESCALATED",
                escalation_required=True,
                escalation_reason=f"Database error during escalation: {exc}",
                decision_reason=f"Database error during escalation: {exc}",
                success=False,
            )

        res = DecisionAgentResult(
            action="ESCALATE",
            visit_id=visit_id,
            customer_id=customer_id,
            scheduled_date=scheduled_date,
            alternative_slots=alternative_slots or [],
            booking_status="ESCALATED",
            escalation_required=True,
            escalation_reason=reason,
            decision_reason=reason,
            success=success,
        )
        self._persist_log(res)
        return res

    def run(
        self,
        *,
        visit_id: int,
        customer_id: int,
        scheduled_date: str,
        current_slot: str,
        call_outcome: CallOutcome,
        extracted_details: Optional[dict[str, Any]] = None,
        rag_cost_found: Optional[bool] = None,
        escalation_required: bool = False,
        escalation_reason: Optional[str] = None,
        freed_assignment: Optional[dict[str, Any]] = None,
    ) -> DecisionAgentResult:
        """Evaluate state and execute transactional scheduling or escalation."""
        details = extracted_details or {}

        # 1. Urgent safety issue always takes highest precedence
        if details.get("is_urgent_safety_issue"):
            return self._escalate(
                visit_id=visit_id,
                customer_id=customer_id,
                scheduled_date=scheduled_date,
                reason="Urgent safety hazard reported; escalated to human immediately.",
                release_slot=True,
            )

        # 2. Persistent Do-Not-Call
        if call_outcome == "DO_NOT_CALL" or details.get("do_not_call_requested"):
            try:
                self.mark_dnc_fn(customer_id, visit_id)
            except (pg_db.DatabaseConnectionError, psycopg.Error) as exc:
                return DecisionAgentResult(
                    action="ESCALATE",
                    visit_id=visit_id,
                    customer_id=customer_id,
                    scheduled_date=scheduled_date,
                    booking_status="ESCALATED",
                    escalation_required=True,
                    escalation_reason=f"Failed to persist do_not_call: {exc}",
                    decision_reason=f"Failed to persist do_not_call: {exc}",
                    success=False,
                )
            res = DecisionAgentResult(
                action="DO_NOT_CALL",
                visit_id=visit_id,
                customer_id=customer_id,
                scheduled_date=scheduled_date,
                booking_status="DO_NOT_CALL",
                escalation_required=False,
                decision_reason="Customer opted out (do_not_call); slot released and future calls blocked.",
            )
            self._persist_log(res)
            return res

        # 3. Unanswered call or exhausted invalid keypad retries
        if call_outcome == "NO_ANSWER":
            try:
                self.update_status_fn(visit_id, "NO_ANSWER")
            except (pg_db.DatabaseConnectionError, psycopg.Error) as exc:
                return DecisionAgentResult(
                    action="ESCALATE",
                    visit_id=visit_id,
                    customer_id=customer_id,
                    scheduled_date=scheduled_date,
                    booking_status="ESCALATED",
                    escalation_required=True,
                    escalation_reason=f"Database error on NO_ANSWER: {exc}",
                    decision_reason=f"Database error on NO_ANSWER: {exc}",
                    success=False,
                )
            res = DecisionAgentResult(
                action="NO_ANSWER",
                visit_id=visit_id,
                customer_id=customer_id,
                scheduled_date=scheduled_date,
                booking_status="NO_ANSWER",
                escalation_required=True,
                escalation_reason="Customer did not answer confirmation call; requires human follow-up.",
                decision_reason="Visit not confirmed due to no answer; flagged for follow-up.",
            )
            self._persist_log(res)
            return res

        if call_outcome == "INVALID_MAX_RETRIES":
            return self._escalate(
                visit_id=visit_id,
                customer_id=customer_id,
                scheduled_date=scheduled_date,
                reason="Invalid keypad inputs exhausted retries; escalated to human.",
            )

        # 4. Cancelled visit -> release slot and backfill from waiting list if eligible
        if call_outcome == "CANCELLED":
            try:
                freed = self.release_assignment_fn(visit_id, "CANCELLED") or freed_assignment
                promoted_id: Optional[int] = None
                if freed and freed.get("technician_id") is not None:
                    promoted_id = self.promote_waitlist_fn(
                        int(freed["technician_id"]),
                        str(freed.get("scheduled_date", scheduled_date)),
                        str(freed.get("time_slot", current_slot)),
                    )
            except (pg_db.DatabaseConnectionError, psycopg.Error) as exc:
                return DecisionAgentResult(
                    action="ESCALATE",
                    visit_id=visit_id,
                    customer_id=customer_id,
                    scheduled_date=scheduled_date,
                    booking_status="ESCALATED",
                    escalation_required=True,
                    escalation_reason=f"Database error during cancellation/backfill: {exc}",
                    decision_reason=f"Database error during cancellation/backfill: {exc}",
                    success=False,
                )

            if promoted_id is not None:
                res = DecisionAgentResult(
                    action="BACKFILL",
                    visit_id=visit_id,
                    customer_id=customer_id,
                    scheduled_date=scheduled_date,
                    time_slot=freed.get("time_slot") if freed else None,
                    waitlist_promoted_visit_id=promoted_id,
                    booking_status="CANCELLED",
                    escalation_required=False,
                    decision_reason=(
                        f"Visit cancelled; freed slot backfilled by waiting-list visit {promoted_id}."
                    ),
                )
            else:
                res = DecisionAgentResult(
                    action="CANCEL",
                    visit_id=visit_id,
                    customer_id=customer_id,
                    scheduled_date=scheduled_date,
                    booking_status="CANCELLED",
                    escalation_required=False,
                    decision_reason="Visit cancelled and slot released; no eligible waiting-list customer matched.",
                )
            self._persist_log(res)
            return res

        # 5. Unsupported appliance, unknown cost, contradiction, or upstream escalation
        if details.get("is_unsupported_appliance"):
            return self._escalate(
                visit_id=visit_id,
                customer_id=customer_id,
                scheduled_date=scheduled_date,
                reason="Unsupported appliance reported; escalated to human specialist.",
                release_slot=True,
            )

        if details.get("unknown_cost_query") and rag_cost_found is False:
            return self._escalate(
                visit_id=visit_id,
                customer_id=customer_id,
                scheduled_date=scheduled_date,
                reason="Requested repair cost not found in price list; escalated to human.",
            )

        if details.get("contradicts_confirmation") or (
            escalation_required and escalation_reason
        ):
            return self._escalate(
                visit_id=visit_id,
                customer_id=customer_id,
                scheduled_date=scheduled_date,
                reason=escalation_reason
                or "Customer contradicted confirmation or requires human review.",
                release_slot=True,
            )

        # 6. Missing or ambiguous details check
        missing = details.get("missing_fields") or []
        if details.get("ambiguous_slot"):
            return self._escalate(
                visit_id=visit_id,
                customer_id=customer_id,
                scheduled_date=scheduled_date,
                reason="Customer gave an ambiguous time preference; clarification required.",
            )

        if call_outcome == "RESCHEDULE_REQUESTED" and not details.get("preferred_time_slot"):
            return self._escalate(
                visit_id=visit_id,
                customer_id=customer_id,
                scheduled_date=scheduled_date,
                reason="Reschedule requested without a clear time slot; clarification required.",
                release_slot=True,
            )

        if details and ("appliance_problem" in missing or "address_landmark" in missing):
            return self._escalate(
                visit_id=visit_id,
                customer_id=customer_id,
                scheduled_date=scheduled_date,
                reason=f"Missing required details ({', '.join(missing)}); clarification required.",
            )

        # 7. Schedule / confirm target slot transactionally
        target_slot = details.get("preferred_time_slot") or current_slot
        try:
            tech_id = self.assign_slot_fn(visit_id, scheduled_date, target_slot)
        except (pg_db.DatabaseConnectionError, psycopg.Error) as exc:
            return DecisionAgentResult(
                action="ESCALATE",
                visit_id=visit_id,
                customer_id=customer_id,
                scheduled_date=scheduled_date,
                booking_status="ESCALATED",
                escalation_required=True,
                escalation_reason=f"Concurrency or database error during scheduling: {exc}",
                decision_reason=f"Scheduling rolled back due to database/concurrency conflict: {exc}",
                success=False,
            )

        if tech_id is None:
            try:
                alternatives = self.available_slots_fn(scheduled_date)
                self.update_status_fn(visit_id, "ESCALATED")
            except (pg_db.DatabaseConnectionError, psycopg.Error) as exc:
                return DecisionAgentResult(
                    action="ESCALATE",
                    visit_id=visit_id,
                    customer_id=customer_id,
                    scheduled_date=scheduled_date,
                    booking_status="ESCALATED",
                    escalation_required=True,
                    escalation_reason=f"Failed to check alternative slots: {exc}",
                    decision_reason=f"Failed to check alternative slots: {exc}",
                    success=False,
                )

            alt_text = ", ".join(alternatives) if alternatives else "none available"
            res = DecisionAgentResult(
                action="ESCALATE",
                visit_id=visit_id,
                customer_id=customer_id,
                scheduled_date=scheduled_date,
                alternative_slots=alternatives,
                booking_status="ESCALATED",
                escalation_required=True,
                escalation_reason=(
                    f"Requested slot {target_slot} is full across all technicians; "
                    f"available alternatives: {alt_text}."
                ),
                decision_reason=(
                    f"Slot {target_slot} is full; alternatives ({alt_text}) returned for clarification."
                ),
            )
            self._persist_log(res)
            return res

        res = DecisionAgentResult(
            action="SCHEDULE",
            visit_id=visit_id,
            customer_id=customer_id,
            assigned_technician_id=tech_id,
            scheduled_date=scheduled_date,
            time_slot=target_slot,
            booking_status="SCHEDULED",
            escalation_required=False,
            decision_reason=f"Assigned technician {tech_id} for {scheduled_date} ({target_slot}).",
        )
        self._persist_log(res)
        return res


def decision_agent_node(state: AgentState) -> dict[str, Any]:
    """LangGraph-compatible node wrapper for DecisionAgent."""
    agent = DecisionAgent()
    result = agent.run(
        visit_id=state["visit_id"],
        customer_id=state["customer_id"],
        scheduled_date=state["scheduled_date"],
        current_slot=state["current_slot"],
        call_outcome=state["call_outcome"],
        extracted_details=state.get("extracted_details"),
        rag_cost_found=state.get("rag_cost_found"),
        escalation_required=state.get("escalation_required", False),
        escalation_reason=state.get("escalation_reason"),
    )
    return result.to_state_update()
