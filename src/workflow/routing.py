"""Deterministic conditional routing functions for the LangGraph workflow."""

from __future__ import annotations

from typing import Literal

from src.schemas import AgentState


def route_after_calling(
    state: AgentState,
) -> Literal["detail_agent", "decision_agent", "human_handoff", "end"]:
    """Route after CallingAgent based on call_outcome, errors, and customer utterances."""
    if state.get("error_message") or state.get("workflow_status") == "FAILED":
        return "human_handoff"

    outcome = state.get("call_outcome", "PENDING")

    if outcome in ("NO_ANSWER", "DO_NOT_CALL"):
        return "end"

    if outcome == "INVALID_MAX_RETRIES":
        return "human_handoff"

    if outcome == "CANCELLED":
        return "decision_agent"

    if outcome == "RESCHEDULE_REQUESTED":
        if state.get("escalation_required"):
            return "human_handoff"
        return "detail_agent"

    if outcome == "CONFIRMED":
        if state.get("customer_utterances"):
            return "detail_agent"
        return "decision_agent"

    return "human_handoff"


def route_after_detail(
    state: AgentState,
) -> Literal["decision_agent", "human_handoff"]:
    """Route after DetailAgent: escalate on safety, unsupported, missing, or ambiguous details."""
    if state.get("error_message") or state.get("workflow_status") == "FAILED":
        return "human_handoff"

    details = state.get("extracted_details") or {}
    missing_fields = details.get("missing_fields") or []

    if (
        state.get("escalation_required")
        or details.get("is_urgent_safety_issue")
        or details.get("is_unsupported_appliance")
        or details.get("ambiguous_slot")
        or (details.get("unknown_cost_query") and state.get("rag_cost_found") is False)
        or len(missing_fields) > 0
    ):
        return "human_handoff"

    return "decision_agent"


def route_after_decision(state: AgentState) -> Literal["human_handoff", "end"]:
    """Route after DecisionAgent: handoff on escalation/error, otherwise terminate."""
    if (
        state.get("error_message")
        or state.get("workflow_status") == "FAILED"
        or state.get("escalation_required")
    ):
        return "human_handoff"

    return "end"
