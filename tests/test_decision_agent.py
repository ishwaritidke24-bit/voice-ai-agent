"""Deterministic tests for DecisionAgent using controlled PostgreSQL/MongoDB fakes."""

from __future__ import annotations

from typing import Any, Optional
import psycopg

from src.agents.decision_agent import DecisionAgent, DecisionAgentResult
from src.db.postgres import DatabaseConnectionError
from src.schemas import VALID_TIME_SLOTS


class InMemoryScheduleDB:
    """Controlled transactional fake enforcing unique (technician_id, date, slot)."""

    def __init__(self) -> None:
        self.technicians = [1, 2, 3]
        self.visits: dict[int, dict[str, Any]] = {
            1: {"customer_id": 1, "status": "PENDING", "date": "2026-12-28", "slot": "09:00-11:00"},
            2: {"customer_id": 2, "status": "PENDING", "date": "2026-12-28", "slot": "09:00-11:00"},
            3: {"customer_id": 3, "status": "PENDING", "date": "2026-12-28", "slot": "09:00-11:00"},
            4: {"customer_id": 4, "status": "PENDING", "date": "2026-12-28", "slot": "11:00-13:00"},
            7: {"customer_id": 7, "status": "PENDING", "date": "2026-12-28", "slot": "14:00-16:00"},
        }
        # final_schedule: visit_id -> (technician_id, date, time_slot)
        self.final_schedule: dict[int, tuple[int, str, str]] = {
            1: (1, "2026-12-28", "09:00-11:00"),
            2: (2, "2026-12-28", "09:00-11:00"),
            3: (3, "2026-12-28", "09:00-11:00"),
            4: (1, "2026-12-28", "11:00-13:00"),
            7: (1, "2026-12-28", "14:00-16:00"),
        }
        self.waiting_list: list[dict[str, Any]] = [
            {
                "waitlist_id": 1,
                "customer_id": 11,
                "preferred_slot": "11:00-13:00",
                "priority": 1,
                "issue_description": "Compressor trip",
                "status": "WAITING",
            },
            {
                "waitlist_id": 2,
                "customer_id": 12,
                "preferred_slot": "ANY",
                "priority": 2,
                "issue_description": "Vibration issue",
                "status": "WAITING",
            },
        ]
        self.dnc_customers: set[int] = set()
        self.decision_logs: list[dict[str, Any]] = []
        self.next_visit_id = 100

    def assign_slot(self, visit_id: int, scheduled_date: str, time_slot: str) -> Optional[int]:
        existing = self.final_schedule.get(visit_id)
        if existing and existing[2] == time_slot:
            self.visits[visit_id]["status"] = "SCHEDULED"
            return existing[0]

        if existing:
            del self.final_schedule[visit_id]

        occupied_techs = {
            tech_id
            for (tech_id, d, s) in self.final_schedule.values()
            if d == scheduled_date and s == time_slot
        }
        for tech_id in self.technicians:
            if tech_id not in occupied_techs:
                self.final_schedule[visit_id] = (tech_id, scheduled_date, time_slot)
                self.visits[visit_id]["status"] = "SCHEDULED"
                self.visits[visit_id]["slot"] = time_slot
                return tech_id
        return None

    def release_assignment(self, visit_id: int, new_status: str) -> Optional[dict]:
        self.visits[visit_id]["status"] = new_status
        existing = self.final_schedule.pop(visit_id, None)
        if not existing:
            return None
        return {
            "technician_id": existing[0],
            "scheduled_date": existing[1],
            "time_slot": existing[2],
        }

    def promote_waitlist(
        self, freed_technician_id: int, scheduled_date: str, freed_slot: str
    ) -> Optional[int]:
        already_scheduled_customers = {
            self.visits[v_id]["customer_id"]
            for v_id in self.final_schedule
            if v_id in self.visits
        }
        eligible = sorted(
            [
                w
                for w in self.waiting_list
                if w["status"] == "WAITING"
                and w["customer_id"] not in self.dnc_customers
                and w["customer_id"] not in already_scheduled_customers
                and bool(w.get("issue_description"))
                and (w["preferred_slot"] == freed_slot or w["preferred_slot"] == "ANY")
            ],
            key=lambda w: w["priority"],
        )
        if not eligible:
            return None
        chosen = eligible[0]
        chosen["status"] = "PROMOTED"
        new_id = self.next_visit_id
        self.next_visit_id += 1
        self.visits[new_id] = {
            "customer_id": chosen["customer_id"],
            "status": "SCHEDULED",
            "date": scheduled_date,
            "slot": freed_slot,
        }
        self.final_schedule[new_id] = (freed_technician_id, scheduled_date, freed_slot)
        return new_id

    def available_slots(self, scheduled_date: str) -> list[str]:
        result: list[str] = []
        for slot in VALID_TIME_SLOTS:
            booked = sum(
                1 for (_, d, s) in self.final_schedule.values() if d == scheduled_date and s == slot
            )
            if booked < len(self.technicians):
                result.append(slot)
        return result

    def update_status(self, visit_id: int, new_status: str) -> None:
        self.visits[visit_id]["status"] = new_status

    def mark_dnc(self, customer_id: int, visit_id: int) -> Optional[dict]:
        self.dnc_customers.add(customer_id)
        return self.release_assignment(visit_id, "DO_NOT_CALL")

    def save_log(self, **kwargs: Any) -> str:
        self.decision_logs.append(kwargs)
        return f"mock-log-{len(self.decision_logs)}"


def _agent(db: InMemoryScheduleDB) -> DecisionAgent:
    return DecisionAgent(
        assign_slot_fn=db.assign_slot,
        release_assignment_fn=db.release_assignment,
        promote_waitlist_fn=db.promote_waitlist,
        available_slots_fn=db.available_slots,
        update_status_fn=db.update_status,
        mark_dnc_fn=db.mark_dnc,
        save_decision_log_fn=db.save_log,
    )


def test_1_confirmed_visit_retains_assignment_without_duplicate() -> None:
    """Confirmed visit keeps its existing technician/slot without duplicate booking."""
    db = InMemoryScheduleDB()
    res = _agent(db).run(
        visit_id=1,
        customer_id=1,
        scheduled_date="2026-12-28",
        current_slot="09:00-11:00",
        call_outcome="CONFIRMED",
    )
    assert isinstance(res, DecisionAgentResult)
    assert res.success is True
    assert res.action == "SCHEDULE"
    assert res.assigned_technician_id == 1
    assert res.booking_status == "SCHEDULED"
    assert len([v for v in db.final_schedule if v == 1]) == 1


def test_2_cancelled_visit_releases_slot() -> None:
    """Cancelled visit releases its slot from final_schedule."""
    db = InMemoryScheduleDB()
    db.waiting_list.clear()
    res = _agent(db).run(
        visit_id=4,
        customer_id=4,
        scheduled_date="2026-12-28",
        current_slot="11:00-13:00",
        call_outcome="CANCELLED",
    )
    assert res.action == "CANCEL"
    assert res.booking_status == "CANCELLED"
    assert 4 not in db.final_schedule


def test_3_released_slot_promotes_first_eligible_waitlist_customer() -> None:
    """Cancelled 11:00-13:00 slot promotes priority-1 matching waiting-list customer."""
    db = InMemoryScheduleDB()
    res = _agent(db).run(
        visit_id=4,
        customer_id=4,
        scheduled_date="2026-12-28",
        current_slot="11:00-13:00",
        call_outcome="CANCELLED",
    )
    assert res.action == "BACKFILL"
    assert res.waitlist_promoted_visit_id == 100
    assert db.waiting_list[0]["status"] == "PROMOTED"
    assert db.waiting_list[1]["status"] == "WAITING"
    assert db.final_schedule[100] == (1, "2026-12-28", "11:00-13:00")


def test_4_no_eligible_waitlist_leaves_slot_available() -> None:
    """If no waiting-list customer matches the freed slot, slot remains open."""
    db = InMemoryScheduleDB()
    db.waiting_list = [
        {
            "waitlist_id": 9,
            "customer_id": 19,
            "preferred_slot": "16:00-18:00",
            "priority": 1,
            "issue_description": "Noise",
            "status": "WAITING",
        }
    ]
    res = _agent(db).run(
        visit_id=4,
        customer_id=4,
        scheduled_date="2026-12-28",
        current_slot="11:00-13:00",
        call_outcome="CANCELLED",
    )
    assert res.action == "CANCEL"
    assert res.waitlist_promoted_visit_id is None
    assert "11:00-13:00" in db.available_slots("2026-12-28")


def test_5_and_6_full_slot_not_overbooked_and_alternatives_suggested() -> None:
    """Requesting full 09:00-11:00 slot does not overbook and suggests alternatives."""
    db = InMemoryScheduleDB()
    res = _agent(db).run(
        visit_id=7,
        customer_id=7,
        scheduled_date="2026-12-28",
        current_slot="14:00-16:00",
        call_outcome="RESCHEDULE_REQUESTED",
        extracted_details={
            "preferred_time_slot": "09:00-11:00",
            "missing_fields": [],
            "ambiguous_slot": False,
        },
    )
    assert res.action == "ESCALATE"
    assert res.booking_status == "ESCALATED"
    assert res.escalation_required is True
    assert res.assigned_technician_id is None
    assert res.time_slot is None
    assert "09:00-11:00" not in res.alternative_slots
    assert "14:00-16:00" in res.alternative_slots


def test_7_urgent_safety_issue_immediately_escalates() -> None:
    """Burning smell immediately escalates and releases any existing slot."""
    db = InMemoryScheduleDB()
    res = _agent(db).run(
        visit_id=7,
        customer_id=7,
        scheduled_date="2026-12-28",
        current_slot="14:00-16:00",
        call_outcome="CONFIRMED",
        extracted_details={"is_urgent_safety_issue": True},
    )
    assert res.action == "ESCALATE"
    assert res.booking_status == "ESCALATED"
    assert res.escalation_required is True
    assert 7 not in db.final_schedule


def test_8_ambiguous_or_missing_time_requires_clarification() -> None:
    """Ambiguous time preference escalates for clarification without inventing a slot."""
    db = InMemoryScheduleDB()
    res = _agent(db).run(
        visit_id=7,
        customer_id=7,
        scheduled_date="2026-12-28",
        current_slot="14:00-16:00",
        call_outcome="RESCHEDULE_REQUESTED",
        extracted_details={
            "preferred_time_slot": None,
            "ambiguous_slot": True,
            "missing_fields": ["preferred_time_slot"],
        },
    )
    assert res.action == "ESCALATE"
    assert res.escalation_required is True
    assert res.time_slot is None
    assert "ambiguous" in res.decision_reason.lower()


def test_9_no_answer_visit_not_confirmed_or_assigned() -> None:
    """Unanswered call is never marked confirmed or assigned."""
    db = InMemoryScheduleDB()
    res = _agent(db).run(
        visit_id=7,
        customer_id=7,
        scheduled_date="2026-12-28",
        current_slot="14:00-16:00",
        call_outcome="NO_ANSWER",
    )
    assert res.action == "NO_ANSWER"
    assert res.booking_status == "NO_ANSWER"
    assert res.escalation_required is True
    assert res.assigned_technician_id is None


def test_10_unsupported_appliance_escalates() -> None:
    """Unsupported appliance escalates to a human specialist."""
    db = InMemoryScheduleDB()
    res = _agent(db).run(
        visit_id=7,
        customer_id=7,
        scheduled_date="2026-12-28",
        current_slot="14:00-16:00",
        call_outcome="CONFIRMED",
        extracted_details={"is_unsupported_appliance": True},
    )
    assert res.action == "ESCALATE"
    assert res.booking_status == "ESCALATED"
    assert res.escalation_required is True


def test_11_concurrent_assignment_conflict_handled_safely() -> None:
    """PostgreSQL UniqueViolation/SerializationFailure rolls back safely with success=False."""
    db = InMemoryScheduleDB()

    def conflict_assign(*_: Any) -> Optional[int]:
        raise psycopg.errors.UniqueViolation("duplicate key value violates unique constraint uq_tech_date_slot")

    agent = DecisionAgent(
        assign_slot_fn=conflict_assign,
        release_assignment_fn=db.release_assignment,
        promote_waitlist_fn=db.promote_waitlist,
        available_slots_fn=db.available_slots,
        update_status_fn=db.update_status,
        mark_dnc_fn=db.mark_dnc,
        save_decision_log_fn=db.save_log,
    )
    res = agent.run(
        visit_id=7,
        customer_id=7,
        scheduled_date="2026-12-28",
        current_slot="14:00-16:00",
        call_outcome="CONFIRMED",
    )
    assert res.success is False
    assert res.action == "ESCALATE"
    assert res.assigned_technician_id is None


def test_12_database_failure_does_not_produce_false_success() -> None:
    """DatabaseConnectionError returns success=False and never claims booking succeeded."""
    db = InMemoryScheduleDB()

    def db_down(*_: Any) -> Optional[int]:
        raise DatabaseConnectionError("PostgreSQL unreachable")

    agent = DecisionAgent(
        assign_slot_fn=db_down,
        release_assignment_fn=db.release_assignment,
        promote_waitlist_fn=db.promote_waitlist,
        available_slots_fn=db.available_slots,
        update_status_fn=db.update_status,
        mark_dnc_fn=db.mark_dnc,
        save_decision_log_fn=db.save_log,
    )
    res = agent.run(
        visit_id=7,
        customer_id=7,
        scheduled_date="2026-12-28",
        current_slot="14:00-16:00",
        call_outcome="CONFIRMED",
    )
    assert res.success is False
    assert res.escalation_required is True
    assert res.assigned_technician_id is None


def test_13_repeated_processing_no_duplicate_assignment_or_promotion() -> None:
    """Repeated DecisionAgent runs do not duplicate bookings or waiting-list promotions."""
    db = InMemoryScheduleDB()
    agent = _agent(db)

    res1 = agent.run(
        visit_id=4,
        customer_id=4,
        scheduled_date="2026-12-28",
        current_slot="11:00-13:00",
        call_outcome="CANCELLED",
    )
    res2 = agent.run(
        visit_id=4,
        customer_id=4,
        scheduled_date="2026-12-28",
        current_slot="11:00-13:00",
        call_outcome="CANCELLED",
    )
    assert res1.waitlist_promoted_visit_id == 100
    assert res2.waitlist_promoted_visit_id is None
    assert len([v for v in db.final_schedule.values() if v == (1, "2026-12-28", "11:00-13:00")]) == 1


def test_14_two_visits_requesting_same_single_technician_slot_no_double_booking() -> None:
    """Two visits requesting the same technician slot: first books, second gets alternatives without double-booking."""
    db = InMemoryScheduleDB()
    # Restrict to a single technician and clear 14:00-16:00 so Visit 7 and Visit 8 compete for Tech 1
    db.technicians = [1]
    db.final_schedule.pop(7, None)
    db.visits[8] = {"customer_id": 8, "status": "PENDING", "date": "2026-12-28", "slot": "16:00-18:00"}

    agent = _agent(db)
    first = agent.run(
        visit_id=7,
        customer_id=7,
        scheduled_date="2026-12-28",
        current_slot="14:00-16:00",
        call_outcome="RESCHEDULE_REQUESTED",
        extracted_details={"preferred_time_slot": "14:00-16:00", "missing_fields": [], "ambiguous_slot": False},
    )
    second = agent.run(
        visit_id=8,
        customer_id=8,
        scheduled_date="2026-12-28",
        current_slot="16:00-18:00",
        call_outcome="RESCHEDULE_REQUESTED",
        extracted_details={"preferred_time_slot": "14:00-16:00", "missing_fields": [], "ambiguous_slot": False},
    )

    assert first.booking_status == "SCHEDULED"
    assert first.assigned_technician_id == 1
    assert second.booking_status == "ESCALATED"
    assert second.assigned_technician_id is None
    assert second.escalation_required is True
    assert "14:00-16:00" not in second.alternative_slots
    assert "16:00-18:00" in second.alternative_slots
    assert len([v for v in db.final_schedule.values() if v == (1, "2026-12-28", "14:00-16:00")]) == 1


def test_15_two_concurrent_booking_attempts_same_technician_slot() -> None:
    """Two concurrent booking attempts for the last slot allow at most one winner and zero double-bookings."""
    from concurrent.futures import ThreadPoolExecutor
    import threading

    db = InMemoryScheduleDB()
    db.technicians = [1]
    db.final_schedule.pop(7, None)
    db.visits[8] = {"customer_id": 8, "status": "PENDING", "date": "2026-12-28", "slot": "16:00-18:00"}

    lock = threading.Lock()
    orig_assign = db.assign_slot

    def thread_safe_assign(visit_id: int, scheduled_date: str, time_slot: str) -> Optional[int]:
        with lock:
            return orig_assign(visit_id, scheduled_date, time_slot)

    agent = DecisionAgent(
        assign_slot_fn=thread_safe_assign,
        release_assignment_fn=db.release_assignment,
        promote_waitlist_fn=db.promote_waitlist,
        available_slots_fn=db.available_slots,
        update_status_fn=db.update_status,
        mark_dnc_fn=db.mark_dnc,
        save_decision_log_fn=db.save_log,
    )

    def book(visit_id: int, customer_id: int) -> DecisionAgentResult:
        return agent.run(
            visit_id=visit_id,
            customer_id=customer_id,
            scheduled_date="2026-12-28",
            current_slot="14:00-16:00",
            call_outcome="RESCHEDULE_REQUESTED",
            extracted_details={"preferred_time_slot": "14:00-16:00", "missing_fields": [], "ambiguous_slot": False},
        )

    with ThreadPoolExecutor(max_workers=2) as pool:
        f1 = pool.submit(book, 7, 7)
        f2 = pool.submit(book, 8, 8)
        results = [f1.result(), f2.result()]

    scheduled = [r for r in results if r.booking_status == "SCHEDULED"]
    escalated = [r for r in results if r.booking_status == "ESCALATED"]
    assert len(scheduled) == 1
    assert len(escalated) == 1
    assert escalated[0].assigned_technician_id is None
    assert len([v for v in db.final_schedule.values() if v == (1, "2026-12-28", "14:00-16:00")]) == 1
