"""Deterministic tests for the Bilingual Detail Agent and 10 JSONL extraction examples."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any
import pytest

from src.agents.detail_agent import DetailAgent, DetailExtractionError


def _mock_save(**_: Any) -> str:
    return "mock-extracted-id"


def _agent(llm_extractor: Any = None) -> DetailAgent:
    return DetailAgent(
        use_mock=True,
        llm_extractor=llm_extractor,
        save_extracted_fn=_mock_save,
    )


def test_1_english_extraction() -> None:
    """Extracts English problem, landmark, and unambiguous slot without invention."""
    res = _agent().run(
        visit_id=1,
        customer_id=101,
        customer_utterances=[
            "My washing machine is leaking, near Metro Gate 2, come 2 to 4 pm."
        ],
    )
    assert res.language_detected == "en"
    assert res.appliance_problem is not None and "Washing Machine" in res.appliance_problem
    assert res.address_landmark == "Near Metro Gate 2"
    assert res.preferred_time_slot == "14:00-16:00"
    assert res.missing_fields == []
    assert res.requires_escalation is False


def test_2_hindi_extraction() -> None:
    """Extracts Hindi (Devanagari) problem and landmark while leaving missing time as None."""
    res = _agent().run(
        visit_id=2,
        customer_id=102,
        customer_utterances=["मेरा फ्रिज ठंडा नहीं हो रहा है, घर सिटी मॉल के पास है।"],
    )
    assert res.language_detected == "hi"
    assert res.appliance_problem is not None and "Refrigerator" in res.appliance_problem
    assert res.address_landmark is not None and "सिटी मॉल" in res.address_landmark
    assert res.preferred_time_slot is None
    assert "preferred_time_slot" in res.missing_fields


def test_3_hinglish_extraction() -> None:
    """Extracts Hinglish problem and landmark and flags vague afternoon time."""
    res = _agent().run(
        visit_id=3,
        customer_id=103,
        customer_utterances=[
            "AC mein cooling problem hai. Mera ghar City Centre ke paas hai. Kal afternoon mein aana."
        ],
    )
    assert res.language_detected == "hinglish"
    assert res.appliance_problem is not None and "AC" in res.appliance_problem
    assert res.address_landmark == "Near City Centre"
    assert res.preferred_time_slot is None
    assert res.ambiguous_slot is True
    assert res.clarification_question is not None


def test_4_missing_landmark() -> None:
    """Leaves missing landmark as None and requests clarification."""
    res = _agent().run(
        visit_id=4,
        customer_id=104,
        customer_utterances=["My washing machine is leaking, come 9 to 11 am."],
    )
    assert res.address_landmark is None
    assert res.missing_fields == ["address_landmark"]
    assert res.clarification_question is not None and "landmark" in res.clarification_question


def test_5_missing_preferred_time() -> None:
    """Leaves missing preferred time as None and requests clarification."""
    res = _agent().run(
        visit_id=5,
        customer_id=105,
        customer_utterances=["Fridge thanda nahi ho raha hai, near Apollo Pharmacy."],
    )
    assert res.preferred_time_slot is None
    assert res.missing_fields == ["preferred_time_slot"]
    assert res.clarification_question is not None


def test_6_ambiguous_preferred_time_not_converted() -> None:
    """'Come sometime after lunch, maybe.' must remain None with ambiguous_slot=True."""
    res = _agent().run(
        visit_id=6,
        customer_id=106,
        customer_utterances=[
            "My microwave is not heating, near City Mall, come sometime after lunch, maybe."
        ],
    )
    assert res.preferred_time_slot is None
    assert res.ambiguous_slot is True
    assert "preferred_time_slot" in res.missing_fields
    assert res.clarification_question is not None


def test_7_no_invention_of_missing_information() -> None:
    """Unclear utterance with no problem or landmark leaves both None."""
    res = _agent().run(
        visit_id=7,
        customer_id=107,
        customer_utterances=["Hello, please send someone tomorrow."],
    )
    assert res.appliance_problem is None
    assert res.address_landmark is None
    assert res.preferred_time_slot is None
    assert set(res.missing_fields) == {
        "appliance_problem",
        "address_landmark",
        "preferred_time_slot",
    }


def test_8_urgent_safety_escalation() -> None:
    """Burning smell triggers urgent safety escalation immediately."""
    res = _agent().run(
        visit_id=8,
        customer_id=108,
        customer_utterances=["There is a burning smell coming from my washing machine."],
    )
    assert res.is_urgent_safety_issue is True
    assert res.requires_escalation is True
    assert res.escalation_reason is not None


def test_9_unsupported_appliance_escalation() -> None:
    """Unsupported appliance triggers human review escalation."""
    res = _agent().run(
        visit_id=9,
        customer_id=109,
        customer_utterances=["My solar water heater is leaking near Park Street."],
    )
    assert res.is_unsupported_appliance is True
    assert res.requires_escalation is True
    assert res.escalation_reason is not None


def test_10_malformed_llm_output_handled_explicitly() -> None:
    """Malformed LLM output raises DetailExtractionError instead of fabricating success."""
    agent = _agent(llm_extractor=lambda _text: {"language_detected": 12345})
    with pytest.raises(DetailExtractionError, match="Malformed LLM output"):
        agent.run(
            visit_id=10,
            customer_id=110,
            customer_utterances=["My AC is not cooling."],
        )


def test_11_jsonl_examples_exact_count_and_validity() -> None:
    """data/extraction_examples.jsonl has exactly 10 valid JSONL records matching extractor."""
    jsonl_path = Path(__file__).resolve().parent.parent / "data" / "extraction_examples.jsonl"
    lines = [line for line in jsonl_path.read_text(encoding="utf-8").splitlines() if line.strip()]
    assert len(lines) == 10

    agent = _agent()
    for idx, line in enumerate(lines, start=1):
        record = json.loads(line)
        assert "customer_text" in record and "expected" in record
        res = agent.run(
            visit_id=idx,
            customer_id=200 + idx,
            customer_utterances=[record["customer_text"]],
        )
        expected = record["expected"]
        assert res.preferred_time_slot == expected["preferred_time_slot"]
        assert res.missing_fields == expected["missing_fields"]
        assert res.requires_escalation is expected["requires_escalation"]
        assert res.is_urgent_safety_issue is expected["is_urgent_safety_issue"]
        assert res.address_landmark == expected["address_landmark"]
        assert res.appliance_problem == expected["appliance_problem"]
