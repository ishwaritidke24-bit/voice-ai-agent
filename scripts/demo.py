"""Deterministic 3-minute CLI demo runner for the Shramii Voice AI Agent."""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path
from typing import Any, Optional

if sys.platform == "win32":
    os.environ.setdefault("FAISS_NO_AVX2", "1")

# Explicitly disable LangSmith trace uploads in offline demo mode
os.environ["LANGSMITH_TRACING"] = "false"
os.environ["LANGCHAIN_TRACING_V2"] = "false"

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from data.mock_seed import CUSTOMERS, INITIAL_VISITS, WAITING_LIST_ENTRIES, get_tomorrow_date
from src.agents.calling_agent import CallingAgent
from src.agents.decision_agent import DecisionAgent
from src.agents.detail_agent import DetailAgent
from src.rag.knowledge_base import ApplianceKnowledgeBase
from src.schemas import VALID_TIME_SLOTS
from src.workflow.graph import WorkflowResult, build_workflow, run_workflow


class DemoStateStore:
    """In-memory deterministic simulation of PostgreSQL + MongoDB for offline demos."""

    def __init__(self) -> None:
        self.tomorrow = str(get_tomorrow_date())
        self.technicians = [1, 2, 3]
        self.dnc_customers: set[int] = set()
        self.visits: dict[int, dict[str, Any]] = {}
        self.final_schedule: dict[int, tuple[int, str, str]] = {}
        for idx, v in enumerate(INITIAL_VISITS, start=1):
            cust_id = v["customer_idx"] + 1
            self.visits[idx] = {
                "customer_id": cust_id,
                "status": "PENDING",
                "date": self.tomorrow,
                "slot": v["slot"],
            }
            self.final_schedule[idx] = (v["tech_idx"] + 1, self.tomorrow, v["slot"])

        self.waiting_list = [
            {
                "waitlist_id": idx,
                "customer_id": w["customer_idx"] + 1,
                "preferred_slot": w["preferred_slot"],
                "priority": w["priority"],
                "issue_description": w["issue_description"],
                "status": "WAITING",
            }
            for idx, w in enumerate(WAITING_LIST_ENTRIES, start=1)
        ]
        self.call_responses: list[dict[str, Any]] = []
        self.transcripts: list[dict[str, Any]] = []
        self.extracted_docs: list[dict[str, Any]] = []
        self.decision_logs: list[dict[str, Any]] = []
        self.next_visit_id = 100

    def is_dnc(self, customer_id: int) -> bool:
        return customer_id in self.dnc_customers

    def mark_dnc(self, customer_id: int, visit_id: int) -> Optional[dict]:
        self.dnc_customers.add(customer_id)
        return self.release_assignment(visit_id, "DO_NOT_CALL")

    def record_response(self, **kwargs: Any) -> int:
        self.call_responses.append(kwargs)
        return len(self.call_responses)

    def update_status(self, visit_id: int, new_status: str) -> None:
        if visit_id in self.visits:
            self.visits[visit_id]["status"] = new_status

    def release_assignment(self, visit_id: int, new_status: str) -> Optional[dict]:
        self.update_status(visit_id, new_status)
        existing = self.final_schedule.pop(visit_id, None)
        if not existing:
            return None
        return {
            "technician_id": existing[0],
            "scheduled_date": existing[1],
            "time_slot": existing[2],
        }

    def assign_slot(self, visit_id: int, scheduled_date: str, time_slot: str) -> Optional[int]:
        existing = self.final_schedule.get(visit_id)
        if existing and existing[2] == time_slot:
            self.update_status(visit_id, "SCHEDULED")
            return existing[0]
        if existing:
            del self.final_schedule[visit_id]

        occupied = {
            t for (t, d, s) in self.final_schedule.values() if d == scheduled_date and s == time_slot
        }
        for tech_id in self.technicians:
            if tech_id not in occupied:
                self.final_schedule[visit_id] = (tech_id, scheduled_date, time_slot)
                self.update_status(visit_id, "SCHEDULED")
                return tech_id
        return None

    def promote_waitlist(
        self, freed_technician_id: int, scheduled_date: str, freed_slot: str
    ) -> Optional[int]:
        already = {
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
                and w["customer_id"] not in already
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
        return [
            slot
            for slot in VALID_TIME_SLOTS
            if sum(1 for (_, d, s) in self.final_schedule.values() if d == scheduled_date and s == slot)
            < len(self.technicians)
        ]

    def save_transcript(self, **kwargs: Any) -> str:
        self.transcripts.append(kwargs)
        return f"demo-transcript-{len(self.transcripts)}"

    def save_extracted(self, **kwargs: Any) -> str:
        self.extracted_docs.append(kwargs)
        return f"demo-extracted-{len(self.extracted_docs)}"

    def save_decision_log(self, **kwargs: Any) -> str:
        self.decision_logs.append(kwargs)
        return f"demo-decision-{len(self.decision_logs)}"


def build_demo_graph(store: DemoStateStore, kb: ApplianceKnowledgeBase):
    """Assemble the LangGraph workflow wired to the demo store and mock RAG/LLM."""
    c_agent = CallingAgent(
        is_dnc_fn=store.is_dnc,
        mark_dnc_fn=store.mark_dnc,
        record_response_fn=store.record_response,
        update_status_fn=store.update_status,
        release_assignment_fn=store.release_assignment,
        save_transcript_fn=store.save_transcript,
    )
    d_agent = DetailAgent(
        use_mock=True,
        knowledge_base=kb,
        save_extracted_fn=store.save_extracted,
    )
    dec_agent = DecisionAgent(
        assign_slot_fn=store.assign_slot,
        release_assignment_fn=store.release_assignment,
        promote_waitlist_fn=store.promote_waitlist,
        available_slots_fn=store.available_slots,
        update_status_fn=store.update_status,
        mark_dnc_fn=store.mark_dnc,
        save_decision_log_fn=store.save_decision_log,
    )
    return build_workflow(
        calling_agent=c_agent,
        detail_agent=d_agent,
        decision_agent=dec_agent,
        update_status_fn=store.update_status,
    )


SCENARIOS: dict[str, dict[str, Any]] = {
    "confirm": {
        "title": "Happy Path: Bilingual Confirmation (Hinglish)",
        "visit_id": 7,
        "call_answered": True,
        "dtmf_inputs": ["1"],
        "customer_utterances": ["Split AC mein cooling problem hai, near BDA Complex, 2 to 4 pm."],
    },
    "backfill": {
        "title": "Cancellation + Waiting-List Backfill (11:00-13:00)",
        "visit_id": 4,
        "call_answered": True,
        "dtmf_inputs": ["2"],
        "customer_utterances": [],
    },
    "1": {
        "title": "Test Case 1: Invalid Key (Customer presses 7)",
        "visit_id": 1,
        "call_answered": True,
        "dtmf_inputs": ["7"],
        "customer_utterances": [],
    },
    "2": {
        "title": "Test Case 2: Customer Does Not Answer",
        "visit_id": 2,
        "call_answered": False,
        "dtmf_inputs": [],
        "customer_utterances": [],
    },
    "3": {
        "title": "Test Case 3: Contradictory Response (Press 1 then 'Actually, I will not be home.')",
        "visit_id": 3,
        "call_answered": True,
        "dtmf_inputs": ["1"],
        "customer_utterances": ["Actually, I will not be home."],
    },
    "4": {
        "title": "Test Case 4: Ambiguous Time ('Come sometime after lunch, maybe.')",
        "visit_id": 5,
        "call_answered": True,
        "dtmf_inputs": ["3"],
        "customer_utterances": ["Washing Machine drainage blocked, near Water Tank, come sometime after lunch, maybe."],
    },
    "5": {
        "title": "Test Case 5: Requested Slot Already Full (09:00-11:00) - Reject Overbooking & Suggest Alternatives",
        "visit_id": 8,
        "call_answered": True,
        "dtmf_inputs": ["3"],
        "customer_utterances": ["Washing Machine door lock stuck, near Cool Joint, 9 to 11 am."],
    },
    "6": {
        "title": "Test Case 6: Urgent Safety Issue (Burning Smell)",
        "visit_id": 6,
        "call_answered": True,
        "dtmf_inputs": ["1"],
        "customer_utterances": ["There is a burning smell coming from my Microwave near Sony Signal."],
    },
    "7": {
        "title": "Test Case 7: Unknown Repair Cost via RAG",
        "visit_id": 9,
        "call_answered": True,
        "dtmf_inputs": ["1"],
        "customer_utterances": ["How much does Split AC inverter PCB board replacement cost? Near Balewadi High Street, 4 to 6 pm."],
    },
    "8": {
        "title": "Test Case 8: Persistent Do-Not-Call ('Do not call me again.')",
        "visit_id": 10,
        "call_answered": True,
        "dtmf_inputs": ["1"],
        "customer_utterances": ["Do not call me again."],
        "follow_up_blocked_check": True,
    },
}


def _print_result(key: str, cfg: dict[str, Any], res: WorkflowResult) -> None:
    lines = [
        "=" * 76,
        f"[{key}] {cfg['title']}",
        f"  Visit ID        : {res.visit_id} | Customer ID: {res.customer_id}",
        f"  Customer Input  : DTMF={cfg['dtmf_inputs']} | Utterances={cfg['customer_utterances']}",
        f"  Agent Path      : {' -> '.join(res.agent_steps)}",
        f"  Workflow Status : {res.workflow_status}",
        f"  Booking Status  : {res.booking_status}",
    ]
    if res.assigned_technician_id:
        lines.append(
            f"  Tech Assigned   : Tech-{res.assigned_technician_id} ({res.assigned_slot})"
        )
    if res.waitlist_promoted_visit_id:
        lines.append(
            f"  Waitlist Promo  : Promoted New Visit ID {res.waitlist_promoted_visit_id}"
        )
    alt_slots = (res.decision_result or {}).get("alternative_slots") or []
    if alt_slots:
        lines.append(f"  Alternatives    : {', '.join(alt_slots)}")
    if res.escalation_required:
        lines.append("  Human Escalation: YES")
        lines.append(f"  Escalation Why  : {res.escalation_reason}")
    else:
        lines.append("  Human Escalation: NO")
    lines.append(f"  Final Decision  : {res.decision_reason}")
    print("\n".join(lines), flush=True)


def run_demo(selected: str) -> int:
    """Run one or all demo scenarios using deterministic mock mode."""
    kb = ApplianceKnowledgeBase(use_mock=True)
    seed_preview = DemoStateStore()

    print("Shramii Voice AI Agent — Deterministic Offline Demo", flush=True)
    print(
        f"Seeded: {len(seed_preview.technicians)} technicians, "
        f"{len(INITIAL_VISITS)} visits, {len(seed_preview.waiting_list)} waiting-list customers",
        flush=True,
    )
    print(
        "Mode: Deterministic mock DB & mock LLM (LangSmith tracing disabled for offline demo).\n",
        flush=True,
    )

    keys = list(SCENARIOS.keys()) if selected == "all" else [selected]
    for key in keys:
        if key not in SCENARIOS:
            print(f"Unknown scenario '{key}'. Use --list to see valid options.", flush=True)
            return 1
        # Use a fresh deterministic store per scenario so prior cancellations do not alter slot capacity
        store = DemoStateStore()
        graph = build_demo_graph(store, kb)
        cfg = SCENARIOS[key]
        visit = INITIAL_VISITS[cfg["visit_id"] - 1]
        cust = CUSTOMERS[visit["customer_idx"]]
        res = run_workflow(
            visit_id=cfg["visit_id"],
            customer_id=visit["customer_idx"] + 1,
            customer_name=cust["name"],
            customer_phone=cust["phone"],
            scheduled_date=store.tomorrow,
            current_slot=visit["slot"],
            call_answered=cfg["call_answered"],
            dtmf_inputs=cfg["dtmf_inputs"],
            customer_utterances=cfg["customer_utterances"],
            compiled_graph=graph,
            disable_tracing=True,
        )
        _print_result(key, cfg, res)

        if cfg.get("follow_up_blocked_check"):
            res_blocked = run_workflow(
                visit_id=cfg["visit_id"],
                customer_id=visit["customer_idx"] + 1,
                customer_name=cust["name"],
                customer_phone=cust["phone"],
                scheduled_date=store.tomorrow,
                current_slot=visit["slot"],
                dtmf_inputs=["1"],
                compiled_graph=graph,
                disable_tracing=True,
            )
            print(
                f"  [Follow-up Call]: Blocked (call_outcome={res_blocked.call_outcome}, "
                f"booking_status={res_blocked.booking_status}, steps={res_blocked.agent_steps})",
                flush=True,
            )

    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Run Shramii Voice AI Agent demo.")
    parser.add_argument(
        "--scenario",
        default="all",
        help="Scenario key to run ('all', 'confirm', 'backfill', or '1'..'8').",
    )
    parser.add_argument("--list", action="store_true", help="List available scenarios.")
    args = parser.parse_args()

    if args.list:
        print("Available scenarios:")
        for key, cfg in SCENARIOS.items():
            print(f"  {key:10s} - {cfg['title']}")
        return 0

    return run_demo(args.scenario)


if __name__ == "__main__":
    raise SystemExit(main())
