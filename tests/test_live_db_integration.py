"""Tests for live-database mode wiring, fail-fast diagnostics, and PostgreSQL/MongoDB persistence."""

from __future__ import annotations

from typing import Any
from fastapi.testclient import TestClient

from src.api.app import create_app
from src.api.state_service import DispatchStateService
from src.db import mongo as mongo_db
from src.db import postgres as pg_db


def test_live_mode_health_reports_actual_db_failure_without_fallback(
    monkeypatch: Any,
) -> None:
    """When USE_LIVE_DB=true and DBs are unreachable, /api/health reports degraded and /api/overview returns 503."""
    monkeypatch.setenv("USE_LIVE_DB", "true")
    monkeypatch.setenv("USE_MOCK_LLM", "true")

    def fail_pg(*_: Any, **__: Any) -> dict:
        raise pg_db.DatabaseConnectionError("PostgreSQL unreachable in test")

    def fail_mongo(*_: Any, **__: Any) -> dict:
        raise pg_db.DatabaseConnectionError("MongoDB unreachable in test")

    monkeypatch.setattr(pg_db, "check_postgres_connection", fail_pg)
    monkeypatch.setattr(mongo_db, "check_mongo_connection", fail_mongo)
    monkeypatch.setattr(pg_db, "fetch_visits_overview", fail_pg)
    monkeypatch.setattr(pg_db, "fetch_dashboard_snapshot", fail_pg)

    service = DispatchStateService(use_live_db=True)
    assert service.store is None  # Never falls back to DemoStateStore

    client = TestClient(create_app(service))
    health = client.get("/api/health")
    assert health.status_code == 200
    body = health.json()
    assert body["mode"] == "live_database"
    assert body["live_db_connected"] is False
    assert body["workflow_ready"] is False
    assert "PostgreSQL unreachable" in body["postgres_status"]
    assert "MongoDB unreachable" in body["mongodb_status"]

    overview = client.get("/api/overview")
    assert overview.status_code == 503
    assert "PostgreSQL unreachable" in overview.json()["detail"]


def test_live_mode_startup_never_resets_or_reseeds(monkeypatch: Any) -> None:
    """Initializing DispatchStateService(use_live_db=true) must not truncate or reseed live DBs."""
    called = {"reset": False}

    def forbid_reset(*_: Any, **__: Any) -> None:
        called["reset"] = True
        raise AssertionError("Startup must not reset or reseed live database")

    monkeypatch.setenv("USE_MOCK_LLM", "true")
    monkeypatch.setattr("data.mock_seed.reset_and_seed_database", forbid_reset)
    service = DispatchStateService(use_live_db=True)
    assert service.use_live_db is True
    assert called["reset"] is False


def test_live_mode_persistence_and_dashboard_reads_with_test_doubles(
    monkeypatch: Any,
) -> None:
    """Verify live-mode service calls real postgres.py and mongo.py functions and reads back from them."""
    monkeypatch.setenv("USE_MOCK_LLM", "true")
    recorded: dict[str, list[Any]] = {
        "call_responses": [],
        "transcripts": [],
        "extracted": [],
        "decision_logs": [],
        "details_updates": [],
    }

    visits_state = [
        {
            "visit_id": 4,
            "customer_id": 4,
            "customer_name": "Neha Gupta",
            "customer_phone": "+919800000004",
            "appliance_type": "Window AC",
            "issue_description": "Water leakage",
            "landmark": "Near Apollo Pharmacy",
            "service_window": "11:00-13:00",
            "scheduled_date": "2026-12-29",
            "assigned_technician_id": 1,
            "assigned_technician_name": "Rajesh Kumar",
            "status": "PENDING",
            "is_from_waitlist": False,
            "do_not_call": False,
        }
    ]
    waitlist_state = [
        {
            "waitlist_id": 1,
            "customer_id": 11,
            "customer_name": "Manish Tiwari",
            "landmark": "Near Fortis Hospital",
            "preferred_slot": "11:00-13:00",
            "priority": 1,
            "issue_description": "Compressor trip",
            "status": "WAITING",
        }
    ]

    monkeypatch.setattr(pg_db, "check_postgres_connection", lambda *a, **k: {"status": "ok"})
    monkeypatch.setattr(mongo_db, "check_mongo_connection", lambda *a, **k: {"status": "ok"})
    monkeypatch.setattr(pg_db, "is_customer_do_not_call", lambda cid: False)
    monkeypatch.setattr(
        pg_db,
        "record_call_response",
        lambda **kw: recorded["call_responses"].append(kw) or 1,
    )
    monkeypatch.setattr(
        pg_db,
        "update_visit_status",
        lambda vid, st: visits_state[0].update({"status": st}),
    )
    monkeypatch.setattr(
        pg_db,
        "release_visit_assignment",
        lambda vid, st: (
            visits_state[0].update({"status": st, "assigned_technician_id": None})
            or {"technician_id": 1, "scheduled_date": "2026-12-29", "time_slot": "11:00-13:00"}
        ),
    )
    monkeypatch.setattr(
        pg_db,
        "assign_technician_slot",
        lambda vid, sd, slot: 1,
    )
    monkeypatch.setattr(
        pg_db,
        "promote_from_waitlist",
        lambda tid, sd, slot: waitlist_state[0].update({"status": "PROMOTED"}) or 100,
    )
    monkeypatch.setattr(
        pg_db,
        "update_visit_details",
        lambda vid, **kw: recorded["details_updates"].append((vid, kw)),
    )
    monkeypatch.setattr(pg_db, "fetch_visits_overview", lambda **kw: list(visits_state))
    monkeypatch.setattr(
        pg_db,
        "fetch_technician_lanes",
        lambda sd: [
            {"technician_id": 1, "name": "Rajesh Kumar", "specialty": "AC", "slots": []}
        ],
    )
    monkeypatch.setattr(pg_db, "fetch_waiting_list", lambda: list(waitlist_state))
    monkeypatch.setattr(
        pg_db,
        "fetch_dashboard_snapshot",
        lambda *a, **k: {
            "visits": list(visits_state),
            "technicians": [
                {"technician_id": 1, "name": "Rajesh Kumar", "specialty": "AC", "slots": []}
            ],
            "waiting_list": list(waitlist_state),
        },
    )
    monkeypatch.setattr(
        mongo_db,
        "save_call_transcript",
        lambda **kw: recorded["transcripts"].append(kw) or "tr-1",
    )
    monkeypatch.setattr(
        mongo_db,
        "save_extracted_details",
        lambda **kw: recorded["extracted"].append(kw) or "ex-1",
    )
    monkeypatch.setattr(
        mongo_db,
        "save_decision_log",
        lambda **kw: recorded["decision_logs"].append(kw) or "dl-1",
    )
    monkeypatch.setattr(
        mongo_db,
        "fetch_recent_decision_logs",
        lambda limit=50: list(reversed(recorded["decision_logs"])),
    )

    client = TestClient(create_app(DispatchStateService(use_live_db=True)))
    health = client.get("/api/health").json()
    assert health["mode"] == "live_database"
    assert health["live_db_connected"] is True
    assert health["workflow_ready"] is True

    # 1. Confirm with bilingual text -> persists transcript, extracted details, and decision log
    res_confirm = client.post(
        "/api/simulate-call",
        json={
            "visit_id": 4,
            "call_answered": True,
            "dtmf_inputs": ["1"],
            "customer_utterances": ["Window AC water leakage, near Apollo Pharmacy, 11 to 1 pm."],
        },
    )
    assert res_confirm.status_code == 200
    assert len(recorded["call_responses"]) == 1
    assert len(recorded["transcripts"]) == 1
    assert len(recorded["extracted"]) == 1
    assert len(recorded["details_updates"]) == 1
    assert len(recorded["decision_logs"]) == 1

    # 2. Cancel -> triggers waitlist promotion and decision log in MongoDB
    res_cancel = client.post(
        "/api/simulate-call",
        json={"visit_id": 4, "call_answered": True, "dtmf_inputs": ["2"], "customer_utterances": []},
    )
    assert res_cancel.status_code == 200
    assert res_cancel.json()["run"]["result"]["waitlist_promoted_visit_id"] == 100
    assert waitlist_state[0]["status"] == "PROMOTED"
    assert res_cancel.json()["overview"]["mode"] == "live_database"
    assert len(res_cancel.json()["overview"]["activity_log"]) == 2
