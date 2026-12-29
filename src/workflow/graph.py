"""Compiled LangGraph StateGraph connecting Calling, Detail, Decision, and Handoff."""

from __future__ import annotations

import os
from typing import Any, Callable, Optional

from langchain_core.tracers.context import tracing_v2_enabled
from langgraph.graph import END, START, StateGraph
import langsmith
from pydantic import BaseModel, Field

from src.agents.calling_agent import CallingAgent
from src.agents.decision_agent import DecisionAgent
from src.agents.detail_agent import DetailAgent
from src.config import get_settings
from src.db import postgres as pg_db
from src.schemas import AgentState, BookingStatus, CallOutcome
from src.workflow.routing import (
    route_after_calling,
    route_after_decision,
    route_after_detail,
)


class WorkflowResult(BaseModel):
    """Structured final result returned by the compiled LangGraph workflow."""

    visit_id: int
    customer_id: int
    workflow_status: str
    call_outcome: CallOutcome
    booking_status: BookingStatus
    assigned_technician_id: Optional[int] = None
    assigned_slot: Optional[str] = None
    waitlist_promoted_visit_id: Optional[int] = None
    escalation_required: bool = False
    escalation_reason: Optional[str] = None
    decision_reason: str = ""
    error_message: Optional[str] = None
    agent_steps: list[str] = Field(default_factory=list)
    calling_result: Optional[dict[str, Any]] = None
    detail_result: Optional[dict[str, Any]] = None
    decision_result: Optional[dict[str, Any]] = None


def configure_langsmith(disable_tracing: bool = False) -> bool:
    """Configure LangSmith environment variables when enabled; disable cleanly in offline mode."""
    if disable_tracing:
        os.environ["LANGSMITH_TRACING"] = "false"
        os.environ["LANGCHAIN_TRACING_V2"] = "false"
        return False

    settings = get_settings()
    key = settings.langsmith_api_key.strip()
    is_placeholder = not key or key == "your_langsmith_api_key_here"
    if settings.langsmith_tracing and not is_placeholder:
        os.environ["LANGSMITH_TRACING"] = "true"
        os.environ["LANGCHAIN_TRACING_V2"] = "true"
        os.environ["LANGSMITH_API_KEY"] = key
        os.environ["LANGCHAIN_API_KEY"] = key
        os.environ["LANGSMITH_PROJECT"] = settings.langsmith_project
        os.environ["LANGCHAIN_PROJECT"] = settings.langsmith_project
        return True

    os.environ["LANGSMITH_TRACING"] = "false"
    os.environ["LANGCHAIN_TRACING_V2"] = "false"
    return False


def build_workflow(
    *,
    calling_agent: Optional[CallingAgent] = None,
    detail_agent: Optional[DetailAgent] = None,
    decision_agent: Optional[DecisionAgent] = None,
    update_status_fn: Optional[Callable[[int, str], None]] = None,
):
    """Build and compile the LangGraph StateGraph with explicit error boundaries."""
    c_agent = calling_agent or CallingAgent()
    d_agent = detail_agent or DetailAgent()
    dec_agent = decision_agent or DecisionAgent()
    status_updater = update_status_fn or pg_db.update_visit_status

    def calling_node(state: AgentState) -> dict[str, Any]:
        try:
            res = c_agent.run(
                visit_id=state["visit_id"],
                customer_id=state["customer_id"],
                customer_name=state["customer_name"],
                scheduled_date=state["scheduled_date"],
                current_slot=state["current_slot"],
                call_answered=state.get("call_answered", True),
                dtmf_inputs=state.get("dtmf_inputs", []),
                customer_utterances=state.get("customer_utterances", []),
            )
            update = res.to_state_update()
            update["calling_result"] = res.model_dump()
            update["workflow_status"] = (
                "TERMINATED"
                if res.call_status in ("NO_ANSWER", "DO_NOT_CALL")
                else "IN_PROGRESS"
            )
            return update
        except Exception as exc:
            msg = f"CallingAgent failed: {exc}"
            return {
                "workflow_status": "FAILED",
                "booking_status": "ESCALATED",
                "escalation_required": True,
                "escalation_reason": msg,
                "decision_reason": msg,
                "error_message": msg,
                "agent_steps": ["calling_agent"],
            }

    def detail_node(state: AgentState) -> dict[str, Any]:
        try:
            res = d_agent.run(
                visit_id=state["visit_id"],
                customer_id=state["customer_id"],
                customer_utterances=state.get("customer_utterances", []),
            )
            update = res.to_state_update()
            update["detail_result"] = res.model_dump()
            update["workflow_status"] = (
                "ESCALATED" if res.requires_escalation else "IN_PROGRESS"
            )
            return update
        except Exception as exc:
            msg = f"DetailAgent failed: {exc}"
            return {
                "workflow_status": "FAILED",
                "booking_status": "ESCALATED",
                "escalation_required": True,
                "escalation_reason": msg,
                "decision_reason": msg,
                "error_message": msg,
                "agent_steps": ["detail_agent"],
            }

    def decision_node(state: AgentState) -> dict[str, Any]:
        try:
            res = dec_agent.run(
                visit_id=state["visit_id"],
                customer_id=state["customer_id"],
                scheduled_date=state["scheduled_date"],
                current_slot=state["current_slot"],
                call_outcome=state["call_outcome"],
                extracted_details=state.get("extracted_details"),
                rag_cost_found=state.get("rag_cost_found"),
                escalation_required=state.get("escalation_required", False),
                escalation_reason=state.get("escalation_reason"),
                freed_assignment=(state.get("calling_result") or {}).get("freed_assignment"),
            )
            update = res.to_state_update()
            update["decision_result"] = res.model_dump()
            if not res.success:
                update["workflow_status"] = "FAILED"
            elif res.escalation_required:
                update["workflow_status"] = "ESCALATED"
            else:
                update["workflow_status"] = "COMPLETED"
            return update
        except Exception as exc:
            msg = f"DecisionAgent failed: {exc}"
            return {
                "workflow_status": "FAILED",
                "booking_status": "ESCALATED",
                "escalation_required": True,
                "escalation_reason": msg,
                "decision_reason": msg,
                "error_message": msg,
                "agent_steps": ["decision_agent"],
            }

    def handoff_node(state: AgentState) -> dict[str, Any]:
        has_error = bool(state.get("error_message"))
        reason = (
            state.get("escalation_reason")
            or state.get("decision_reason")
            or "Escalated for human review."
        )
        if not has_error:
            try:
                status_updater(state["visit_id"], "ESCALATED")
            except Exception as exc:
                return {
                    "workflow_status": "FAILED",
                    "booking_status": "ESCALATED",
                    "escalation_required": True,
                    "escalation_reason": reason,
                    "error_message": f"Human handoff DB update failed: {exc}",
                    "agent_steps": ["human_handoff"],
                }

        return {
            "workflow_status": "FAILED" if has_error else "ESCALATED",
            "booking_status": "ESCALATED",
            "escalation_required": True,
            "escalation_reason": reason,
            "decision_reason": state.get("decision_reason") or reason,
            "agent_steps": ["human_handoff"],
        }

    graph = StateGraph(AgentState)
    graph.add_node("calling_agent", calling_node)
    graph.add_node("detail_agent", detail_node)
    graph.add_node("decision_agent", decision_node)
    graph.add_node("human_handoff", handoff_node)

    graph.add_edge(START, "calling_agent")
    graph.add_conditional_edges(
        "calling_agent",
        route_after_calling,
        {
            "detail_agent": "detail_agent",
            "decision_agent": "decision_agent",
            "human_handoff": "human_handoff",
            "end": END,
        },
    )
    graph.add_conditional_edges(
        "detail_agent",
        route_after_detail,
        {
            "decision_agent": "decision_agent",
            "human_handoff": "human_handoff",
        },
    )
    graph.add_conditional_edges(
        "decision_agent",
        route_after_decision,
        {
            "human_handoff": "human_handoff",
            "end": END,
        },
    )
    graph.add_edge("human_handoff", END)

    return graph.compile()


def run_workflow(
    *,
    visit_id: int,
    customer_id: int,
    customer_name: str,
    customer_phone: str,
    scheduled_date: str,
    current_slot: str,
    call_answered: bool = True,
    dtmf_inputs: Optional[list[str]] = None,
    customer_utterances: Optional[list[str]] = None,
    compiled_graph: Any = None,
    disable_tracing: bool = False,
    flush_tracing: bool = False,
) -> WorkflowResult:
    """Execute the end-to-end LangGraph workflow for a single visit."""
    tracing_enabled = configure_langsmith(disable_tracing=disable_tracing)
    settings = get_settings()
    graph = compiled_graph or build_workflow()

    initial_state: AgentState = {
        "visit_id": visit_id,
        "customer_id": customer_id,
        "customer_name": customer_name,
        "customer_phone": customer_phone,
        "scheduled_date": scheduled_date,
        "current_slot": current_slot,
        "call_answered": call_answered,
        "dtmf_inputs": dtmf_inputs or [],
        "call_outcome": "PENDING",
        "retry_count": 0,
        "transcript": [],
        "customer_utterances": customer_utterances or [],
        "extracted_details": None,
        "rag_context": [],
        "rag_cost_found": None,
        "assigned_technician_id": None,
        "assigned_slot": None,
        "booking_status": "PENDING",
        "waitlist_promoted_visit_id": None,
        "escalation_required": False,
        "escalation_reason": None,
        "decision_reason": "",
        "calling_result": None,
        "detail_result": None,
        "decision_result": None,
        "workflow_status": "STARTED",
        "agent_steps": [],
        "error_message": None,
    }

    invoke_config: dict[str, Any] = {
        "run_name": f"visit-{visit_id}-workflow",
        "metadata": {
            "customer_id": customer_id,
            "visit_id": visit_id,
            "scheduled_date": scheduled_date,
            "workflow_stage": "voice_ai_orchestration",
        },
    }

    if tracing_enabled:
        ls_client = langsmith.Client()
        with tracing_v2_enabled(
            project_name=settings.langsmith_project,
            client=ls_client,
        ):
            final_state = graph.invoke(initial_state, config=invoke_config)
        if flush_tracing:
            ls_client.flush()
    else:
        with langsmith.tracing_context(enabled=False):
            final_state = graph.invoke(initial_state, config=invoke_config)

    return WorkflowResult(
        visit_id=final_state["visit_id"],
        customer_id=final_state["customer_id"],
        workflow_status=final_state.get("workflow_status", "COMPLETED"),
        call_outcome=final_state.get("call_outcome", "PENDING"),
        booking_status=final_state.get("booking_status", "PENDING"),
        assigned_technician_id=final_state.get("assigned_technician_id"),
        assigned_slot=final_state.get("assigned_slot"),
        waitlist_promoted_visit_id=final_state.get("waitlist_promoted_visit_id"),
        escalation_required=final_state.get("escalation_required", False),
        escalation_reason=final_state.get("escalation_reason"),
        decision_reason=final_state.get("decision_reason", ""),
        error_message=final_state.get("error_message"),
        agent_steps=final_state.get("agent_steps", []),
        calling_result=final_state.get("calling_result"),
        detail_result=final_state.get("detail_result"),
        decision_result=final_state.get("decision_result"),
    )
