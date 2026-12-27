"""Deterministic tests for the FAISS-backed RAG FAQ and repair price list system."""

from __future__ import annotations

import pytest

from src.rag.embeddings import get_embeddings
from src.rag.knowledge_base import ApplianceKnowledgeBase


@pytest.fixture(scope="module")
def kb() -> ApplianceKnowledgeBase:
    """Build deterministic mock-mode knowledge base without Gemini credentials."""
    return ApplianceKnowledgeBase(use_mock=True)


def test_faq_retrieval_known_problem(kb: ApplianceKnowledgeBase) -> None:
    """FAQ retrieval returns grounded guidance and source metadata for a known problem."""
    result = kb.query_faq("Why is my Split AC blowing warm air and giving low cooling?")
    assert result.found is True
    assert result.query_type == "faq"
    assert result.requires_escalation is False
    assert result.is_urgent_safety_issue is False
    assert "Split AC" in result.answer
    assert len(result.sources) >= 1
    assert result.sources[0].source_type == "faq"
    assert result.sources[0].doc_id == "faq-002"
    assert "appliance" in result.sources[0].metadata


def test_price_retrieval_known_issue_is_estimate(kb: ApplianceKnowledgeBase) -> None:
    """Price retrieval returns an estimate (never a confirmed quote) with source metadata."""
    result = kb.query_price("What is the cost for Split AC gas refill and leak check?")
    assert result.found is True
    assert result.query_type == "price_list"
    assert result.is_estimate is True
    assert result.requires_escalation is False
    assert result.price_min == 2200
    assert result.price_max == 3000
    assert result.currency == "INR"
    assert "estimate only" in result.answer.lower()
    assert len(result.sources) >= 1
    assert result.sources[0].source_type == "price_list"
    assert result.sources[0].doc_id == "price-001"


def test_unknown_repair_price_returns_unavailable_and_escalates(
    kb: ApplianceKnowledgeBase,
) -> None:
    """Unknown repair cost must never be invented; it returns unavailable and escalates."""
    result = kb.query_price("How much does Split AC inverter PCB board replacement cost?")
    assert result.found is False
    assert result.is_estimate is False
    assert result.price_min is None
    assert result.price_max is None
    assert result.requires_escalation is True
    assert "unavailable" in result.answer.lower()
    assert result.sources == []


def test_unsupported_appliance_flagged_for_escalation(
    kb: ApplianceKnowledgeBase,
) -> None:
    """Unsupported appliances like solar water heaters are flagged for human escalation."""
    faq_res = kb.query_faq("My solar water heater is leaking on the roof")
    assert faq_res.found is False
    assert faq_res.requires_escalation is True

    price_res = kb.query_price("Cost to repair solar water heater")
    assert price_res.found is False
    assert price_res.requires_escalation is True


def test_burning_smell_triggers_urgent_safety_escalation(
    kb: ApplianceKnowledgeBase,
) -> None:
    """Burning smell or electrical hazards trigger urgent human escalation without DIY repair."""
    result = kb.query_faq("My washing machine has a burning smell and sparks")
    assert result.query_type == "safety_escalated"
    assert result.is_urgent_safety_issue is True
    assert result.requires_escalation is True
    assert "switch off" in result.answer.lower()
    assert "do not attempt any diy" in result.answer.lower()
    assert len(result.sources) == 1
    assert result.sources[0].doc_id == "faq-010"


def test_separate_faq_and_price_retrievers(kb: ApplianceKnowledgeBase) -> None:
    """FAQ retriever and price retriever operate on separate FAISS stores."""
    faq_docs = kb.faq_retriever.invoke("Washing Machine drainage")
    price_docs = kb.price_retriever.invoke("Washing Machine drainage")

    assert len(faq_docs) >= 1
    assert all(doc.metadata["source_type"] == "faq" for doc in faq_docs)

    assert len(price_docs) >= 1
    assert all(doc.metadata["source_type"] == "price_list" for doc in price_docs)


def test_mock_mode_without_credentials_and_live_mode_strict(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Mock mode works with empty GEMINI_API_KEY; live mode fails explicitly without silently falling back."""
    monkeypatch.setenv("USE_MOCK_LLM", "true")
    monkeypatch.setenv("GEMINI_API_KEY", "")
    kb_mock = ApplianceKnowledgeBase()
    assert kb_mock.query_faq("Dishwasher error E4").found is True

    monkeypatch.setenv("USE_MOCK_LLM", "false")
    monkeypatch.setenv("GEMINI_API_KEY", "")
    with pytest.raises(ValueError, match="GEMINI_API_KEY is required"):
        get_embeddings()


def test_paraphrased_faq_and_price_queries(kb: ApplianceKnowledgeBase) -> None:
    """Paraphrased queries retrieve the same relevant FAQ and price documents."""
    faq_1 = kb.query_faq("My refrigerator isn't cooling")
    faq_2 = kb.query_faq("The fridge is not getting cold.")
    assert faq_1.found is True and faq_2.found is True
    assert faq_1.sources[0].doc_id == "faq-005"
    assert faq_2.sources[0].doc_id == "faq-005"

    price_1 = kb.query_price("How much to fix a washing machine that won't drain?")
    price_2 = kb.query_price("What is the estimated price for a washer drainage repair?")
    assert price_1.found is True and price_2.found is True
    assert price_1.sources[0].doc_id == "price-004"
    assert price_2.sources[0].doc_id == "price-004"
    assert price_1.price_min == 400 and price_1.price_max == 700
    assert price_2.is_estimate is True


@pytest.mark.parametrize(
    "phrase",
    [
        "There is a BURNING SMELL coming from the AC",
        "I noticed dark smoke from the back of the fridge",
        "Sparks flew out of the microwave plug",
        "I felt an electric shock when touching the washing machine",
    ],
)
def test_safety_escalation_case_insensitive_variations(
    kb: ApplianceKnowledgeBase, phrase: str
) -> None:
    """Safety hazards trigger urgent escalation before ordinary retrieval."""
    res = kb.query_faq(phrase)
    assert res.query_type == "safety_escalated"
    assert res.is_urgent_safety_issue is True
    assert res.requires_escalation is True
    assert res.escalation_reason is not None
    assert res.sources[0].doc_id == "faq-010"


def test_unrelated_unsupported_appliance_not_grounded(kb: ApplianceKnowledgeBase) -> None:
    """Unsupported appliance does not return unrelated repair advice or prices."""
    res = kb.query_faq("My espresso machine is leaking water")
    assert res.found is False
    assert res.requires_escalation is True
    assert res.sources == []
    assert res.escalation_reason is not None

