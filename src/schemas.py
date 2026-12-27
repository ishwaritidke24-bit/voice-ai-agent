"""Pydantic v2 models and LangGraph shared state definitions."""

from __future__ import annotations

from operator import add
from typing import Annotated, Literal, Optional, TypedDict
from pydantic import BaseModel, Field, field_validator

VALID_TIME_SLOTS: tuple[str, ...] = (
    "09:00-11:00",
    "11:00-13:00",
    "14:00-16:00",
    "16:00-18:00",
)

BookingStatus = Literal[
    "PENDING",
    "CONFIRMED",
    "CANCELLED",
    "RESCHEDULE_REQUESTED",
    "ESCALATED",
    "DO_NOT_CALL",
    "NO_ANSWER",
    "SCHEDULED",
]

CallOutcome = Literal[
    "CONFIRMED",
    "CANCELLED",
    "RESCHEDULE_REQUESTED",
    "NO_ANSWER",
    "INVALID_MAX_RETRIES",
    "DO_NOT_CALL",
    "PENDING",
]


class TranscriptTurn(TypedDict):
    """Single turn in the append-only call transcript."""

    speaker: Literal["agent", "customer", "system"]
    text: str
    dtmf_key: Optional[str]
    timestamp: str


class TranscriptTurnModel(BaseModel):
    """Validated Pydantic model for a transcript turn."""

    speaker: Literal["agent", "customer", "system"]
    text: str
    dtmf_key: Optional[str] = None
    timestamp: str


class ExtractedDetailsModel(BaseModel):
    """Structured extraction output from the Detail Agent (never invent missing fields)."""

    appliance_type: Optional[str] = Field(
        default=None,
        description="Appliance mentioned by customer (e.g., AC, Washing Machine, Fridge), or None if not stated.",
    )
    appliance_problem: Optional[str] = Field(
        default=None,
        description="Exact problem described by customer, or None if not stated.",
    )
    address_landmark: Optional[str] = Field(
        default=None,
        description="Address landmark stated by customer, or None if not stated.",
    )
    preferred_time_slot: Optional[str] = Field(
        default=None,
        description=(
            "Normalized slot from ('09:00-11:00', '11:00-13:00', '14:00-16:00', '16:00-18:00') "
            "ONLY if unambiguously specified; otherwise None."
        ),
    )
    raw_time_expression: Optional[str] = Field(
        default=None,
        description="Exact time phrase used by customer (e.g., 'after lunch, maybe').",
    )
    language_detected: Literal["en", "hi", "hinglish", "unknown"] = Field(
        default="unknown",
        description="Detected language of customer utterances.",
    )
    is_urgent_safety_issue: bool = Field(
        default=False,
        description="True if customer reports burning smell, sparks, smoke, gas leak, or electric shock.",
    )
    contradicts_confirmation: bool = Field(
        default=False,
        description="True if customer previously confirmed (key 1) but then says they will not be home or cancels.",
    )
    do_not_call_requested: bool = Field(
        default=False,
        description="True if customer explicitly says not to call them again.",
    )
    unknown_cost_query: bool = Field(
        default=False,
        description="True if customer asks for a repair cost or price estimate.",
    )
    ambiguous_slot: bool = Field(
        default=False,
        description="True if customer's preferred time is vague or uncertain.",
    )
    confidence_notes: str = Field(
        default="",
        description="Brief note explaining extraction or ambiguity.",
    )

    @field_validator("preferred_time_slot")
    @classmethod
    def validate_slot(cls, value: Optional[str]) -> Optional[str]:
        """Ensure preferred_time_slot is either None or one of the four valid slots."""
        if value is None or value == "":
            return None
        if value not in VALID_TIME_SLOTS:
            return None
        return value


class DecisionLogModel(BaseModel):
    """Validated decision log persisted to MongoDB."""

    visit_id: int
    agent_name: str
    action: Literal["SCHEDULE", "BACKFILL", "CANCEL", "ESCALATE", "DO_NOT_CALL", "NO_ANSWER"]
    reason: str = Field(..., min_length=1, description="Mandatory one-line decision reason.")
    booking_status: BookingStatus
    technician_id: Optional[int] = None
    time_slot: Optional[str] = None
    waitlist_promoted_visit_id: Optional[int] = None


class AgentState(TypedDict):
    """Shared LangGraph state passed across Calling, Detail, Decision, and Handoff nodes."""

    # Identifiers
    visit_id: int
    customer_id: int
    customer_name: str
    customer_phone: str
    scheduled_date: str
    current_slot: str

    # Calling Agent state
    call_answered: bool
    dtmf_inputs: Annotated[list[str], add]
    call_outcome: CallOutcome
    retry_count: int

    # Append-only conversation transcript (preserves contradictions)
    transcript: Annotated[list[TranscriptTurn], add]
    customer_utterances: list[str]

    # Detail Agent state
    extracted_details: Optional[dict]
    rag_context: list[str]
    rag_cost_found: Optional[bool]

    # Decision Agent state
    assigned_technician_id: Optional[int]
    assigned_slot: Optional[str]
    booking_status: BookingStatus
    waitlist_promoted_visit_id: Optional[int]
    escalation_required: bool
    escalation_reason: Optional[str]
    decision_reason: str

    # Execution trace & workflow metadata
    calling_result: Optional[dict]
    detail_result: Optional[dict]
    decision_result: Optional[dict]
    workflow_status: str
    agent_steps: Annotated[list[str], add]
    error_message: Optional[str]
