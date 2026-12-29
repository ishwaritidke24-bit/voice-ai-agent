"""Operational state service connecting FastAPI to offline simulation or live PostgreSQL + MongoDB."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from typing import Any, Optional

from data.mock_seed import (
    CUSTOMERS,
    INITIAL_VISITS,
    TECHNICIANS,
    WAITING_LIST_ENTRIES,
    get_tomorrow_date,
    seed_if_empty,
)
from scripts.demo import DemoStateStore, SCENARIOS, build_demo_graph
from src.agents.calling_agent import CallingAgent
from src.agents.decision_agent import DecisionAgent
from src.agents.detail_agent import DetailAgent
from src.config import get_settings
from src.db import mongo as mongo_db
from src.db import postgres as pg_db
from src.rag.knowledge_base import ApplianceKnowledgeBase
from src.schemas import VALID_TIME_SLOTS
from src.workflow.graph import WorkflowResult, build_workflow, run_workflow


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


class DispatchStateService:
    """Manages dispatch state and executes the compiled LangGraph workflow."""

    def __init__(self, use_live_db: Optional[bool] = None) -> None:
        settings = get_settings()
        self.use_live_db = settings.use_live_db if use_live_db is None else use_live_db
        self.use_mock_llm = settings.use_mock_llm
        self._kb: Optional[ApplianceKnowledgeBase] = None
        self.escalations: list[dict[str, Any]] = []
        self.activity_log: list[dict[str, Any]] = []
        self.workflow_runs: list[dict[str, Any]] = []

        if self.use_live_db:
            # Never reset or reseed an existing live database during startup; lazy-load KB on first workflow call
            self._live_graph = None
            self.store: Optional[DemoStateStore] = None
        else:
            self.reset()

    @property
    def kb(self) -> ApplianceKnowledgeBase:
        if self._kb is None:
            self._kb = ApplianceKnowledgeBase(
                use_mock=True if not self.use_live_db else self.use_mock_llm
            )
        return self._kb

    def _get_live_graph(self):
        if self._live_graph is None:
            self._live_graph = build_workflow(
                calling_agent=CallingAgent(),
                detail_agent=DetailAgent(use_mock=self.use_mock_llm, knowledge_base=self.kb),
                decision_agent=DecisionAgent(),
            )
        return self._live_graph

    def get_health(self) -> dict[str, Any]:
        """Return actual operating mode, real DB connection statuses, and workflow readiness."""
        if not self.use_live_db:
            return {
                "status": "ok",
                "mode": "offline_simulation",
                "live_db_connected": False,
                "postgres_status": "disabled (offline_simulation)",
                "mongodb_status": "disabled (offline_simulation)",
                "live_llm_enabled": False,
                "workflow_ready": True,
            }

        pg_ok = False
        mongo_ok = False
        try:
            pg_db.check_postgres_connection()
            pg_status = "connected"
            pg_ok = True
        except pg_db.DatabaseConnectionError as exc:
            pg_status = f"error: {exc}"

        try:
            mongo_db.check_mongo_connection()
            mongo_status = "connected"
            mongo_ok = True
        except pg_db.DatabaseConnectionError as exc:
            mongo_status = f"error: {exc}"

        ready = pg_ok and mongo_ok
        return {
            "status": "ok" if ready else "degraded",
            "mode": "live_database",
            "live_db_connected": ready,
            "postgres_status": pg_status,
            "mongodb_status": mongo_status,
            "live_llm_enabled": not self.use_mock_llm,
            "workflow_ready": ready,
        }

    def reset(self) -> None:
        """Reset offline simulation seed, or initialize live DB safely only if empty."""
        if self.use_live_db:
            seed_if_empty()
            self.escalations = []
            self.activity_log = []
            self.workflow_runs = []
            return

        self.store = DemoStateStore()
        self.graph = build_demo_graph(self.store, self.kb)
        for idx, v in enumerate(INITIAL_VISITS, start=1):
            cust = CUSTOMERS[v["customer_idx"]]
            self.store.visits[idx].update(
                {
                    "customer_name": cust["name"],
                    "customer_phone": cust["phone"],
                    "landmark": cust["landmark"],
                    "appliance_type": v["appliance_type"],
                    "issue_description": v["issue_description"],
                    "is_from_waitlist": False,
                }
            )
        self.escalations = []
        self.activity_log = []
        self.workflow_runs = []

    def _record_events(self, res: WorkflowResult, utterances: list[str], cust_name: str, visit_slot: str) -> None:
        ts = _utc_now()
        self.activity_log.insert(
            0,
            {
                "timestamp": ts,
                "event_type": "CALL_RESPONSE",
                "visit_id": res.visit_id,
                "customer_name": cust_name,
                "summary": f"Call outcome: {res.call_outcome} (Path: {' -> '.join(res.agent_steps)})",
            },
        )

        if res.detail_result:
            self.activity_log.insert(
                0,
                {
                    "timestamp": ts,
                    "event_type": "DETAILS_EXTRACTED",
                    "visit_id": res.visit_id,
                    "customer_name": cust_name,
                    "summary": (
                        f"Extracted problem={res.detail_result.get('appliance_problem') or 'None'}, "
                        f"landmark={res.detail_result.get('address_landmark') or 'None'}, "
                        f"slot={res.detail_result.get('preferred_time_slot') or 'None'}"
                    ),
                },
            )

        if res.booking_status == "SCHEDULED" and res.assigned_technician_id:
            self.activity_log.insert(
                0,
                {
                    "timestamp": ts,
                    "event_type": "APPOINTMENT_CONFIRMED",
                    "visit_id": res.visit_id,
                    "customer_name": cust_name,
                    "summary": f"Confirmed with Tech-{res.assigned_technician_id} for {res.assigned_slot}.",
                },
            )

        if res.booking_status == "CANCELLED":
            self.activity_log.insert(
                0,
                {
                    "timestamp": ts,
                    "event_type": "SLOT_RELEASED",
                    "visit_id": res.visit_id,
                    "customer_name": cust_name,
                    "summary": f"Visit {res.visit_id} cancelled; slot released.",
                },
            )

        if res.waitlist_promoted_visit_id and not self.use_live_db and self.store is not None:
            promo_visit = self.store.visits.get(res.waitlist_promoted_visit_id, {})
            promo_cust_id = promo_visit.get("customer_id")
            promo_cust = (
                CUSTOMERS[promo_cust_id - 1]["name"]
                if isinstance(promo_cust_id, int) and 1 <= promo_cust_id <= len(CUSTOMERS)
                else f"Customer-{promo_cust_id}"
            )
            if promo_cust_id and 1 <= promo_cust_id <= len(CUSTOMERS):
                c_info = CUSTOMERS[promo_cust_id - 1]
                wl_match = next(
                    (w for w in WAITING_LIST_ENTRIES if w["customer_idx"] + 1 == promo_cust_id),
                    None,
                )
                promo_visit.update(
                    {
                        "customer_name": c_info["name"],
                        "customer_phone": c_info["phone"],
                        "landmark": c_info["landmark"],
                        "appliance_type": wl_match["appliance_type"] if wl_match else "Appliance",
                        "issue_description": wl_match["issue_description"] if wl_match else "Waitlist repair",
                        "is_from_waitlist": True,
                    }
                )
            self.activity_log.insert(
                0,
                {
                    "timestamp": ts,
                    "event_type": "WAITLIST_PROMOTED",
                    "visit_id": res.waitlist_promoted_visit_id,
                    "customer_name": promo_cust,
                    "summary": f"Promoted {promo_cust} (Visit #{res.waitlist_promoted_visit_id}) into freed {promo_visit.get('slot', visit_slot)} slot.",
                },
            )

        if res.escalation_required:
            is_urgent = bool((res.detail_result or {}).get("is_urgent_safety_issue"))
            urgency = "URGENT" if is_urgent else "STANDARD"
            self.escalations = [e for e in self.escalations if e["visit_id"] != res.visit_id]
            self.escalations.insert(
                0,
                {
                    "visit_id": res.visit_id,
                    "customer_id": res.customer_id,
                    "customer_name": cust_name,
                    "reason": res.escalation_reason or res.decision_reason,
                    "original_response": " | ".join(utterances) if utterances else f"Outcome: {res.call_outcome}",
                    "urgency": urgency,
                    "workflow_stage": res.agent_steps[-1] if res.agent_steps else "calling_agent",
                    "status": res.booking_status,
                    "timestamp": ts,
                },
            )
            self.activity_log.insert(
                0,
                {
                    "timestamp": ts,
                    "event_type": "HUMAN_ESCALATION",
                    "visit_id": res.visit_id,
                    "customer_name": cust_name,
                    "summary": f"[{urgency}] {res.escalation_reason or res.decision_reason}",
                },
            )

    def run_call(
        self,
        *,
        visit_id: int,
        call_answered: bool = True,
        dtmf_inputs: Optional[list[str]] = None,
        customer_utterances: Optional[list[str]] = None,
    ) -> dict[str, Any]:
        """Execute the compiled LangGraph workflow for a visit in live or offline mode."""
        utterances = [u for u in (customer_utterances or []) if u.strip()]
        keys = dtmf_inputs or []

        if self.use_live_db:
            visits = pg_db.fetch_visits_overview()
            visit = next((v for v in visits if v["visit_id"] == visit_id), None)
            if visit is None:
                raise KeyError(f"Visit {visit_id} not found in PostgreSQL.")
            cust_id = int(visit["customer_id"])
            cust_name = visit["customer_name"]
            cust_phone = visit["customer_phone"]
            sched_date = visit["scheduled_date"]
            current_slot = visit["service_window"]
        else:
            assert self.store is not None
            if visit_id not in self.store.visits:
                raise KeyError(f"Visit {visit_id} not found.")
            visit = self.store.visits[visit_id]
            cust_id = visit["customer_id"]
            cust_name = visit.get("customer_name", f"Customer-{cust_id}")
            cust_phone = visit.get("customer_phone", "")
            sched_date = visit["date"]
            current_slot = visit["slot"]

        res = run_workflow(
            visit_id=visit_id,
            customer_id=cust_id,
            customer_name=cust_name,
            customer_phone=cust_phone,
            scheduled_date=sched_date,
            current_slot=current_slot,
            call_answered=call_answered,
            dtmf_inputs=keys,
            customer_utterances=utterances,
            compiled_graph=self._get_live_graph() if self.use_live_db else self.graph,
            disable_tracing=not self.use_live_db,
        )

        if self.use_live_db:
            if res.detail_result:
                pg_db.update_visit_details(
                    visit_id,
                    issue_description=res.detail_result.get("appliance_problem"),
                    landmark=res.detail_result.get("address_landmark"),
                    requested_slot=res.assigned_slot,
                )
        else:
            if res.detail_result:
                if res.detail_result.get("appliance_problem"):
                    visit["issue_description"] = res.detail_result["appliance_problem"]
                if res.detail_result.get("address_landmark"):
                    visit["landmark"] = res.detail_result["address_landmark"]
            if res.assigned_slot:
                visit["slot"] = res.assigned_slot

        run_record = {
            "timestamp": _utc_now(),
            "dtmf_inputs": keys,
            "customer_utterances": utterances,
            "result": res.model_dump(),
        }
        self.workflow_runs.insert(0, run_record)
        self._record_events(res, utterances, cust_name, current_slot)
        return {"run": run_record, "overview": self.get_overview()}

    def run_preset_scenario(self, scenario_key: str) -> dict[str, Any]:
        """Run one of the preset scenarios ('confirm', 'backfill', '1'..'8')."""
        if scenario_key not in SCENARIOS:
            raise KeyError(f"Unknown scenario '{scenario_key}'.")
        if not self.use_live_db:
            self.reset()
        cfg = SCENARIOS[scenario_key]
        output = self.run_call(
            visit_id=cfg["visit_id"],
            call_answered=cfg["call_answered"],
            dtmf_inputs=cfg["dtmf_inputs"],
            customer_utterances=cfg["customer_utterances"],
        )
        if cfg.get("follow_up_blocked_check"):
            follow_up = self.run_call(
                visit_id=cfg["visit_id"],
                call_answered=True,
                dtmf_inputs=["1"],
                customer_utterances=[],
            )
            output["follow_up_run"] = follow_up["run"]
            output["overview"] = follow_up["overview"]
        return output

    def get_overview(self) -> dict[str, Any]:
        """Build the full operational dashboard payload from live DBs or offline store."""
        if self.use_live_db:
            with ThreadPoolExecutor(max_workers=2) as pool:
                pg_future = pool.submit(pg_db.fetch_dashboard_snapshot)
                mongo_future = pool.submit(mongo_db.fetch_recent_decision_logs, 50)
                snapshot = pg_future.result()
                mongo_logs = mongo_future.result()

            visits_list = snapshot["visits"]
            sched_date = visits_list[0]["scheduled_date"] if visits_list else str(get_tomorrow_date())
            tech_lanes = snapshot["technicians"]
            waiting_list_view = snapshot["waiting_list"]
            activity = [
                {
                    "timestamp": log.get("timestamp", ""),
                    "event_type": log.get("action", "DECISION"),
                    "visit_id": log.get("visit_id", 0),
                    "customer_name": f"Visit #{log.get('visit_id', '?')}",
                    "summary": log.get("reason", ""),
                }
                for log in mongo_logs
            ]
            escalations = [
                {
                    "visit_id": v["visit_id"],
                    "customer_id": v["customer_id"],
                    "customer_name": v["customer_name"],
                    "reason": next(
                        (l.get("reason", "") for l in mongo_logs if l.get("visit_id") == v["visit_id"]),
                        "Escalated in PostgreSQL",
                    ),
                    "original_response": v.get("issue_description", ""),
                    "urgency": "STANDARD",
                    "workflow_stage": "decision_agent",
                    "status": v["status"],
                    "timestamp": "",
                }
                for v in visits_list
                if v["status"] == "ESCALATED"
            ]
            mode = "live_database"
            mode_label = "Live PostgreSQL + MongoDB"
        else:
            assert self.store is not None
            sched_date = self.store.tomorrow
            visits_list = []
            for v_id in sorted(self.store.visits.keys()):
                v = self.store.visits[v_id]
                sched = self.store.final_schedule.get(v_id)
                tech_id = sched[0] if sched else None
                tech_name = (
                    TECHNICIANS[tech_id - 1]["name"]
                    if tech_id and 1 <= tech_id <= len(TECHNICIANS)
                    else "Unassigned"
                )
                visits_list.append(
                    {
                        "visit_id": v_id,
                        "customer_id": v["customer_id"],
                        "customer_name": v.get("customer_name", f"Customer-{v['customer_id']}"),
                        "customer_phone": v.get("customer_phone", ""),
                        "appliance_type": v.get("appliance_type", "Appliance"),
                        "issue_description": v.get("issue_description", ""),
                        "landmark": v.get("landmark", ""),
                        "service_window": sched[2] if sched else v["slot"],
                        "scheduled_date": v["date"],
                        "assigned_technician_id": tech_id,
                        "assigned_technician_name": tech_name,
                        "status": v["status"],
                        "is_from_waitlist": bool(v.get("is_from_waitlist", False)),
                        "do_not_call": v["customer_id"] in self.store.dnc_customers,
                    }
                )

            tech_lanes = []
            for idx, tech in enumerate(TECHNICIANS, start=1):
                slots = []
                for slot in VALID_TIME_SLOTS:
                    assigned_visit = next(
                        (
                            item
                            for item in visits_list
                            if item["assigned_technician_id"] == idx
                            and item["service_window"] == slot
                        ),
                        None,
                    )
                    slots.append(
                        {"time_slot": slot, "occupied": assigned_visit is not None, "visit": assigned_visit}
                    )
                tech_lanes.append(
                    {
                        "technician_id": idx,
                        "name": tech["name"],
                        "specialty": tech["specialty"],
                        "slots": slots,
                    }
                )

            waiting_list_view = []
            for w in self.store.waiting_list:
                c_idx = w["customer_id"] - 1
                cust = (
                    CUSTOMERS[c_idx]
                    if 0 <= c_idx < len(CUSTOMERS)
                    else {"name": f"Customer-{w['customer_id']}", "landmark": ""}
                )
                waiting_list_view.append(
                    {
                        "waitlist_id": w["waitlist_id"],
                        "customer_id": w["customer_id"],
                        "customer_name": cust["name"],
                        "landmark": cust.get("landmark", ""),
                        "preferred_slot": w["preferred_slot"],
                        "priority": w["priority"],
                        "issue_description": w["issue_description"],
                        "status": w["status"],
                    }
                )
            activity = self.activity_log
            escalations = self.escalations
            mode = "offline_simulation"
            mode_label = "Offline Deterministic Simulation (Mock DB & Mock LLM)"

        statuses = [v["status"] for v in visits_list]
        return {
            "mode": mode,
            "mode_label": mode_label,
            "scheduled_date": sched_date,
            "summary": {
                "total_visits": len(visits_list),
                "available_technicians": len(tech_lanes),
                "waiting_list_count": sum(1 for w in waiting_list_view if w["status"] == "WAITING"),
                "confirmed_or_scheduled": sum(1 for s in statuses if s in ("CONFIRMED", "SCHEDULED")),
                "cancelled": sum(1 for s in statuses if s == "CANCELLED"),
                "pending": sum(1 for s in statuses if s == "PENDING"),
                "escalated_or_attention": len(escalations)
                + sum(1 for s in statuses if s == "NO_ANSWER"),
            },
            "visits": visits_list,
            "technicians": tech_lanes,
            "waiting_list": waiting_list_view,
            "escalations": escalations,
            "activity_log": activity,
            "workflow_runs": self.workflow_runs,
            "scenarios": [
                {"key": k, "title": cfg["title"], "visit_id": cfg["visit_id"]}
                for k, cfg in SCENARIOS.items()
            ],
        }
