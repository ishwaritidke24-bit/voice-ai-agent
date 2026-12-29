"""FastAPI backend tests verifying overview, call simulation, 8 scenarios, and reset."""

from __future__ import annotations

from fastapi.testclient import TestClient

from src.api.app import create_app
from src.api.state_service import DispatchStateService


def _client() -> TestClient:
    return TestClient(create_app(DispatchStateService(use_live_db=False)))


def test_health_and_initial_overview() -> None:
    """Initial overview returns 10 visits, 3 technicians, and 4 waiting-list customers."""
    client = _client()
    health = client.get("/api/health")
    assert health.status_code == 200
    assert health.json()["mode"] == "offline_simulation"

    res = client.get("/api/overview")
    assert res.status_code == 200
    data = res.json()
    assert data["summary"]["total_visits"] == 10
    assert data["summary"]["available_technicians"] == 3
    assert data["summary"]["waiting_list_count"] == 4
    assert len(data["visits"]) == 10
    assert len(data["technicians"]) == 3
    assert len(data["waiting_list"]) == 4


def test_simulate_call_cancellation_promotes_waitlist() -> None:
    """Cancelling Visit 4 via API releases 11:00-13:00 and promotes waitlist customer."""
    client = _client()
    res = client.post(
        "/api/simulate-call",
        json={"visit_id": 4, "call_answered": True, "dtmf_inputs": ["2"], "customer_utterances": []},
    )
    assert res.status_code == 200
    body = res.json()
    assert body["run"]["result"]["booking_status"] == "CANCELLED"
    assert body["run"]["result"]["waitlist_promoted_visit_id"] == 100
    assert body["overview"]["summary"]["waiting_list_count"] == 3
    assert any(e["event_type"] == "WAITLIST_PROMOTED" for e in body["overview"]["activity_log"])


def test_preset_eight_scenarios_via_api() -> None:
    """All 8 assignment scenarios execute cleanly via /api/scenarios/{key}."""
    client = _client()
    expected_statuses = {
        "1": "ESCALATED",
        "2": "NO_ANSWER",
        "3": "ESCALATED",
        "4": "ESCALATED",
        "5": "ESCALATED",
        "6": "ESCALATED",
        "7": "ESCALATED",
        "8": "DO_NOT_CALL",
    }
    for key, expected_status in expected_statuses.items():
        res = client.post(f"/api/scenarios/{key}")
        assert res.status_code == 200
        body = res.json()
        assert body["run"]["result"]["booking_status"] == expected_status
        if key == "8":
            assert body["follow_up_run"]["result"]["call_outcome"] == "DO_NOT_CALL"


def test_unknown_visit_and_reset() -> None:
    """Unknown visit returns 404 and /api/reset restores 10-visit seed."""
    client = _client()
    res_404 = client.post(
        "/api/simulate-call",
        json={"visit_id": 999, "call_answered": True, "dtmf_inputs": ["1"], "customer_utterances": []},
    )
    assert res_404.status_code == 404

    client.post("/api/scenarios/backfill")
    res_reset = client.post("/api/reset")
    assert res_reset.status_code == 200
    assert res_reset.json()["overview"]["summary"]["waiting_list_count"] == 4


def test_overview_refresh_reflects_latest_state() -> None:
    """Subsequent GET /api/overview calls return updated visits, technicians, and waiting list."""
    client = _client()
    initial = client.get("/api/overview").json()
    assert initial["summary"]["waiting_list_count"] == 4

    # Cancel Visit 4 -> promotes waitlist customer into 11:00-13:00
    client.post(
        "/api/simulate-call",
        json={"visit_id": 4, "call_answered": True, "dtmf_inputs": ["2"], "customer_utterances": []},
    )

    refreshed = client.get("/api/overview").json()
    assert refreshed["summary"]["waiting_list_count"] == 3
    assert refreshed["summary"]["cancelled"] == 1
    assert any(w["status"] == "PROMOTED" for w in refreshed["waiting_list"])
    assert any(v["is_from_waitlist"] for v in refreshed["visits"])
    tech1_11 = next(
        s for s in refreshed["technicians"][0]["slots"] if s["time_slot"] == "11:00-13:00"
    )
    assert tech1_11["occupied"] is True
    assert tech1_11["visit"]["is_from_waitlist"] is True


def test_mock_dataset_exact_counts_tomorrow_date_and_no_double_booking() -> None:
    """Offline mock state has 10 visits for tomorrow, 3 technicians, 4 waitlist, and no double-bookings."""
    from data.mock_seed import get_tomorrow_date

    expected_date = str(get_tomorrow_date())

    # Simulate backend restart by creating two fresh service instances
    for _ in range(2):
        client = TestClient(create_app(DispatchStateService(use_live_db=False)))
        health = client.get("/api/health").json()
        assert health["mode"] == "offline_simulation"
        assert health["live_db_connected"] is False

        overview = client.get("/api/overview").json()
        assert overview["mode"] == "offline_simulation"
        assert overview["scheduled_date"] == expected_date
        assert overview["summary"]["total_visits"] == 10
        assert overview["summary"]["available_technicians"] == 3
        assert overview["summary"]["waiting_list_count"] == 4
        assert len(overview["visits"]) == 10
        assert len(overview["technicians"]) == 3
        assert len(overview["waiting_list"]) == 4

        # Every visit has tomorrow's date and no technician double-booking exists
        seen_assignments: set[tuple[int, str, str]] = set()
        for visit in overview["visits"]:
            assert visit["scheduled_date"] == expected_date
            assignment = (
                visit["assigned_technician_id"],
                visit["scheduled_date"],
                visit["service_window"],
            )
            assert assignment not in seen_assignments
            seen_assignments.add(assignment)

        # Technician schedule slots match the exact same 10 visits
        slot_visit_ids = [
            slot["visit"]["visit_id"]
            for tech in overview["technicians"]
            for slot in tech["slots"]
            if slot["occupied"] and slot["visit"] is not None
        ]
        assert sorted(slot_visit_ids) == sorted(v["visit_id"] for v in overview["visits"])
