"""Unit and diagnostic tests for Milestone 1 (config, schemas, mock seed, DB diagnostics)."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from data.mock_seed import CUSTOMERS, INITIAL_VISITS, TECHNICIANS, WAITING_LIST_ENTRIES
from src.config import Settings
from src.db.mongo import check_mongo_connection
from src.db.postgres import DatabaseConnectionError, check_postgres_connection
from src.schemas import DecisionLogModel, ExtractedDetailsModel


def test_settings_mock_and_live_validation(monkeypatch: pytest.MonkeyPatch) -> None:
    """Verify Settings loads env vars and validates live Gemini key requirement."""
    monkeypatch.setenv("USE_MOCK_LLM", "true")
    monkeypatch.setenv("GEMINI_API_KEY", "")
    settings = Settings.from_env()
    settings.validate_for_live_llm()  # Should not raise in mock mode

    monkeypatch.setenv("USE_MOCK_LLM", "false")
    live_settings = Settings.from_env()
    with pytest.raises(ValueError, match="GEMINI_API_KEY is required"):
        live_settings.validate_for_live_llm()


def test_extracted_details_model_strict_slot_and_no_invention() -> None:
    """Invalid or vague time slots normalize to None; missing fields stay None."""
    model = ExtractedDetailsModel(
        appliance_problem="Cooling issue",
        preferred_time_slot="after lunch, maybe",
        raw_time_expression="after lunch, maybe",
        ambiguous_slot=True,
    )
    assert model.preferred_time_slot is None
    assert model.address_landmark is None
    assert model.ambiguous_slot is True

    valid = ExtractedDetailsModel(preferred_time_slot="14:00-16:00")
    assert valid.preferred_time_slot == "14:00-16:00"


def test_decision_log_requires_non_empty_reason() -> None:
    """DecisionLogModel rejects empty one-line reasons."""
    with pytest.raises(ValidationError):
        DecisionLogModel(
            visit_id=1,
            agent_name="decision_agent",
            action="SCHEDULE",
            reason="",
            booking_status="SCHEDULED",
        )


def test_deterministic_mock_seed_counts_and_constraints() -> None:
    """Verify exact 10 visits, 3 technicians, 4 waitlist customers, and full-slot design."""
    assert len(TECHNICIANS) == 3
    assert len(INITIAL_VISITS) == 10
    assert len(WAITING_LIST_ENTRIES) == 4
    assert len(CUSTOMERS) == 14

    slot_counts: dict[str, int] = {}
    for visit in INITIAL_VISITS:
        slot = visit["slot"]
        slot_counts[slot] = slot_counts.get(slot, 0) + 1

    # 09:00-11:00 and 11:00-13:00 are fully occupied (3/3 technicians)
    assert slot_counts["09:00-11:00"] == 3
    assert slot_counts["11:00-13:00"] == 3
    # 14:00-16:00 and 16:00-18:00 have 1 free technician each
    assert slot_counts["14:00-16:00"] == 2
    assert slot_counts["16:00-18:00"] == 2

    # Waitlist includes both specific slots and flexible 'ANY' preference
    prefs = {entry["preferred_slot"] for entry in WAITING_LIST_ENTRIES}
    assert "ANY" in prefs
    assert "11:00-13:00" in prefs


def test_database_diagnostics_fail_explicitly_on_bad_uri() -> None:
    """Unreachable DB URIs must raise DatabaseConnectionError instead of silently skipping."""
    with pytest.raises(DatabaseConnectionError, match="Cannot connect to PostgreSQL"):
        check_postgres_connection("postgresql://invalid:invalid@127.0.0.1:59999/nonexistent")

    with pytest.raises(DatabaseConnectionError, match="Cannot connect to MongoDB"):
        check_mongo_connection("mongodb://127.0.0.1:59999")
