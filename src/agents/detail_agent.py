"""Bilingual Detail Agent: extracts problem, landmark, and time slot from EN/HI/Hinglish text."""

from __future__ import annotations

import re
from typing import Any, Callable, Literal, Optional

from langchain_core.messages import HumanMessage, SystemMessage
from langchain_google_genai import ChatGoogleGenerativeAI
from pydantic import BaseModel, Field, ValidationError

from src.config import get_settings
from src.db import mongo as mongo_db
from src.rag.knowledge_base import (
    UNSUPPORTED_APPLIANCE_TERMS,
    ApplianceKnowledgeBase,
    detect_safety_hazard,
)
from src.schemas import VALID_TIME_SLOTS, AgentState, ExtractedDetailsModel

SYSTEM_PROMPT = """You are a bilingual (English, Hindi, Hinglish) extraction assistant for a home appliance repair service.
Extract ONLY facts explicitly stated by the customer into the structured schema:
- appliance_type: e.g. Split AC, Window AC, Washing Machine, Refrigerator, Microwave, Dishwasher, or None.
- appliance_problem: the customer's reported symptom/problem (NOT a confirmed technical diagnosis), or None.
- address_landmark: nearby landmark or location reference, or None.
- preferred_time_slot: ONLY one of ('09:00-11:00', '11:00-13:00', '14:00-16:00', '16:00-18:00') if unambiguously stated; otherwise None.
- raw_time_expression: exact time phrase used by the customer, or None.
- ambiguous_slot: True if the customer gave a vague/uncertain time like "after lunch, maybe" or "afternoon mein".
- is_urgent_safety_issue: True for burning smell, smoke, sparks, electric shock, short circuit, or gas leak.
- contradicts_confirmation: True if the customer says they will not be home or cancels after confirming.
- do_not_call_requested: True if they say "do not call me again" or equivalent.
- unknown_cost_query: True if they ask for a repair price or cost estimate.
- language_detected: "en", "hi", "hinglish", or "unknown".

STRICT RULES:
1. NEVER invent or guess missing fields. Leave missing fields as null (None).
2. NEVER convert vague time expressions into a fixed 2-hour slot.
3. Preserve reported problems as customer-reported, never as a confirmed technical diagnosis.
"""

HI_DEVANAGARI_RE = re.compile(r"[\u0900-\u097F]")
HINGLISH_MARKERS: tuple[str, ...] = (
    "nahi", "nhi", "hai", "hain", "mera", "meri", "paas", "ke paas",
    "kal", "aaj", "mein", "me", "thanda", "chal", "raha", "rahi",
    "aana", "karo", "karna", "bijli", "badbu", "kharab", "ghar",
)

SUPPORTED_APPLIANCE_PATTERNS: list[tuple[str, tuple[str, ...]]] = [
    ("Split AC", ("split ac", "split air conditioner")),
    ("Window AC", ("window ac", "window air conditioner")),
    ("AC", (" ac ", "ac ", " ac", "air conditioner")),
    ("Dishwasher", ("dishwasher",)),
    ("Washing Machine", ("washing machine", "washer")),
    ("Refrigerator", ("refrigerator", "fridge", "freezer", "फ्रिज")),
    ("Microwave", ("microwave", "माइक्रोवेव")),
]

COST_QUERY_MARKERS: tuple[str, ...] = (
    "cost", "price", "charge", "charges", "fee", "estimate", "kitna", "kharcha", "paisa",
)

CONTRADICTION_MARKERS: tuple[str, ...] = (
    "will not be home", "won't be home", "wont be home", "not at home", "ghar par nahi",
)

DNC_MARKERS: tuple[str, ...] = (
    "do not call", "don't call", "stop calling", "call mat karo",
)

UNAMBIGUOUS_SLOT_PATTERNS: list[tuple[str, tuple[str, ...]]] = [
    ("09:00-11:00", ("09:00-11:00", "9-11", "9 to 11", "9 am to 11", "9am to 11am", "morning 9 to 11")),
    ("11:00-13:00", ("11:00-13:00", "11-1", "11 to 1", "11 am to 1", "11am to 1pm", "11 to 13")),
    ("14:00-16:00", ("14:00-16:00", "2-4", "2 to 4", "2 pm to 4", "2pm to 4pm", "14 to 16")),
    ("16:00-18:00", ("16:00-18:00", "4-6", "4 to 6", "4 pm to 6", "4pm to 6pm", "16 to 18")),
]

VAGUE_TIME_PATTERNS: tuple[str, ...] = (
    "after lunch", "sometime", "maybe", "afternoon", "evening", "morning",
    "dopahar", "shaam", "subah", "kal aana", "kal afternoon", "later", "anytime",
)


class DetailExtractionError(RuntimeError):
    """Raised when LLM extraction fails or returns malformed/unvalidated output."""


class DetailAgentResult(BaseModel):
    """Structured Pydantic output returned by the Bilingual Detail Agent."""

    customer_id: int
    visit_id: int
    appliance_problem: Optional[str] = None
    address_landmark: Optional[str] = None
    preferred_time_slot: Optional[str] = None
    raw_time_expression: Optional[str] = None
    language_detected: Literal["en", "hi", "hinglish", "unknown"] = "unknown"
    missing_fields: list[str] = Field(default_factory=list)
    clarification_question: Optional[str] = None
    requires_escalation: bool = False
    is_urgent_safety_issue: bool = False
    is_unsupported_appliance: bool = False
    ambiguous_slot: bool = False
    unknown_cost_query: bool = False
    rag_cost_found: Optional[bool] = None
    rag_sources: list[dict[str, Any]] = Field(default_factory=list)
    escalation_reason: Optional[str] = None
    original_customer_text: str

    def to_state_update(self) -> dict[str, Any]:
        """Convert result into a LangGraph AgentState partial update dictionary."""
        reason = self.escalation_reason
        if not reason:
            if self.ambiguous_slot:
                reason = (
                    f"Ambiguous time preference ({self.raw_time_expression or 'unspecified'}) "
                    "cannot be converted to a fixed slot; requires clarification."
                )
            elif self.missing_fields:
                reason = (
                    f"Missing required details ({', '.join(self.missing_fields)}); "
                    "requires clarification."
                )
            else:
                reason = "Details extracted cleanly."

        return {
            "extracted_details": self.model_dump(),
            "rag_context": [s.get("content", "") for s in self.rag_sources],
            "rag_cost_found": self.rag_cost_found,
            "escalation_required": self.requires_escalation,
            "escalation_reason": self.escalation_reason,
            "decision_reason": reason,
            "agent_steps": ["detail_agent"],
        }


def _detect_language(text: str) -> Literal["en", "hi", "hinglish", "unknown"]:
    if not text.strip():
        return "unknown"
    if HI_DEVANAGARI_RE.search(text):
        return "hi"
    words = set(re.findall(r"[a-z]+", text.lower()))
    lowered = text.lower()
    if (words & set(HINGLISH_MARKERS)) or ("ke paas" in lowered):
        return "hinglish"
    return "en"


def _extract_appliance_type(text: str) -> tuple[Optional[str], bool]:
    lowered = f" {text.lower()} "
    for term in UNSUPPORTED_APPLIANCE_TERMS:
        if term in lowered:
            return term.title(), True
    for name, patterns in SUPPORTED_APPLIANCE_PATTERNS:
        if any(p in lowered for p in patterns):
            return name, False
    return None, False


def _extract_landmark(text: str) -> Optional[str]:
    # Hinglish pattern: "<Landmark> ke paas" or "<Landmark> ke samne"
    m_hi = re.search(
        r"(?:ghar|house|flat|address)?\s*([A-Za-z0-9\s]+?)\s+ke\s+(?:paas|samne|piche)",
        text,
        re.IGNORECASE,
    )
    if m_hi:
        candidate = m_hi.group(1).strip(" ,.")
        # Strip leading filler words like "mera ghar"
        candidate = re.sub(r"^(?:mera|hamara|my)\s+(?:ghar|house|flat)\s+", "", candidate, flags=re.IGNORECASE).strip()
        if candidate:
            return f"Near {candidate}"

    # Hindi Devanagari pattern: "<Landmark> के पास"
    m_dev = re.search(r"([^\s,]+(?:\s+[^\s,]+){0,3})\s+के\s+पास", text)
    if m_dev:
        cand_dev = re.sub(r"^(?:मेरा\s+|हमारा\s+)?(?:घर\s+)?", "", m_dev.group(1).strip())
        return f"Near {cand_dev.strip()}"

    # English pattern: "near <Landmark>", "opposite <Landmark>", "behind <Landmark>"
    m_en = re.search(
        r"\b(near|opposite|behind|next to)\s+([A-Za-z0-9\s\-]+?)(?:[.,;]|$|\band\b|\bbetween\b|\bat\b|\bplease\b)",
        text,
        re.IGNORECASE,
    )
    if m_en:
        return f"{m_en.group(1).capitalize()} {m_en.group(2).strip()}"

    return None


def _extract_time_slot(text: str) -> tuple[Optional[str], Optional[str], bool]:
    lowered = text.lower()
    for slot, patterns in UNAMBIGUOUS_SLOT_PATTERNS:
        for pat in patterns:
            if pat in lowered:
                return slot, pat, False

    for vague in VAGUE_TIME_PATTERNS:
        if vague in lowered:
            return None, text.strip(), True

    return None, None, False


def _extract_reported_problem(text: str, appliance_type: Optional[str]) -> Optional[str]:
    lowered = text.lower()
    problem_indicators = (
        "leaking", "leak", "cooling", "thanda", "noise", "sound", "heating", "garam",
        "drain", "not working", "kharab", "kharabi", "error", "burning", "smoke",
        "spark", "shock", "stuck", "trip", "problem", "issue", "नहीं", "खराब", "बदबू",
    )
    if not any(ind in lowered for ind in problem_indicators):
        return None
    prefix = f"{appliance_type}: " if appliance_type else ""
    return f"{prefix}Customer reports '{text.strip()}'"


def _mock_extract(text: str) -> ExtractedDetailsModel:
    """Deterministic bilingual extraction without live Gemini API calls."""
    appliance, is_unsupported = _extract_appliance_type(text)
    problem = _extract_reported_problem(text, appliance)
    landmark = _extract_landmark(text)
    slot, raw_time, ambiguous = _extract_time_slot(text)
    lowered = text.lower()

    is_safety = detect_safety_hazard(text)
    is_cost = any(m in lowered for m in COST_QUERY_MARKERS)
    is_contradiction = any(m in lowered for m in CONTRADICTION_MARKERS)
    is_dnc = any(m in lowered for m in DNC_MARKERS)

    notes = "Deterministic mock extraction."
    if is_unsupported:
        notes = f"Unsupported appliance detected: {appliance}."
    elif ambiguous:
        notes = f"Ambiguous time expression '{raw_time}' not converted to a fixed slot."

    return ExtractedDetailsModel(
        appliance_type=appliance,
        appliance_problem=problem,
        address_landmark=landmark,
        preferred_time_slot=slot,
        raw_time_expression=raw_time,
        language_detected=_detect_language(text),
        is_urgent_safety_issue=is_safety,
        contradicts_confirmation=is_contradiction,
        do_not_call_requested=is_dnc,
        unknown_cost_query=is_cost,
        ambiguous_slot=ambiguous,
        confidence_notes=notes,
    )


def _live_gemini_extract(text: str) -> ExtractedDetailsModel:
    """Extract structured details using the configured Gemini model (no silent fallback)."""
    settings = get_settings()
    settings.validate_for_live_llm()

    llm = ChatGoogleGenerativeAI(
        model=settings.gemini_model,
        google_api_key=settings.gemini_api_key,
        temperature=0,
    ).with_structured_output(ExtractedDetailsModel)

    result = llm.invoke(
        [
            SystemMessage(content=SYSTEM_PROMPT),
            HumanMessage(content=f"Customer response:\n{text}"),
        ]
    )
    if not isinstance(result, ExtractedDetailsModel):
        raise DetailExtractionError(
            f"Gemini returned unexpected output type: {type(result).__name__}"
        )
    return result


class DetailAgent:
    """Extracts and validates bilingual customer details without inventing missing fields."""

    def __init__(
        self,
        use_mock: Optional[bool] = None,
        llm_extractor: Optional[Callable[[str], Any]] = None,
        knowledge_base: Optional[ApplianceKnowledgeBase] = None,
        save_extracted_fn: Optional[Callable[..., str]] = None,
    ) -> None:
        settings = get_settings()
        self.use_mock = settings.use_mock_llm if use_mock is None else use_mock
        self.model_name = "mock-bilingual-extractor" if self.use_mock else settings.gemini_model
        self.llm_extractor = llm_extractor
        self.kb = knowledge_base
        self.save_extracted_fn = save_extracted_fn or mongo_db.save_extracted_details

    def _run_extractor(self, text: str) -> ExtractedDetailsModel:
        if self.llm_extractor is not None:
            raw = self.llm_extractor(text)
            if isinstance(raw, ExtractedDetailsModel):
                return raw
            if isinstance(raw, dict):
                try:
                    return ExtractedDetailsModel.model_validate(raw)
                except ValidationError as exc:
                    raise DetailExtractionError(
                        f"Malformed LLM output failed Pydantic validation: {exc}"
                    ) from exc
            raise DetailExtractionError(
                f"Malformed LLM output: expected dict or ExtractedDetailsModel, got {type(raw).__name__}"
            )

        if self.use_mock:
            return _mock_extract(text)

        try:
            return _live_gemini_extract(text)
        except ValidationError as exc:
            raise DetailExtractionError(
                f"Gemini output failed Pydantic validation: {exc}"
            ) from exc
        except Exception as exc:
            if isinstance(exc, DetailExtractionError):
                raise
            raise DetailExtractionError(f"Live Gemini extraction failed: {exc}") from exc

    def run(
        self,
        *,
        visit_id: int,
        customer_id: int,
        customer_utterances: list[str],
    ) -> DetailAgentResult:
        """Extract appliance problem, landmark, and preferred slot; persist to MongoDB."""
        original_text = " ".join(u.strip() for u in customer_utterances if u.strip())
        extracted = self._run_extractor(original_text)

        # Cross-check safety & unsupported appliance deterministically even on LLM output
        is_safety = extracted.is_urgent_safety_issue or detect_safety_hazard(original_text)
        _, is_unsupported = _extract_appliance_type(original_text)

        # Ensure vague slot never sneaks into preferred_time_slot
        slot = extracted.preferred_time_slot
        if slot not in VALID_TIME_SLOTS:
            slot = None

        missing_fields: list[str] = []
        if not extracted.appliance_problem:
            missing_fields.append("appliance_problem")
        if not extracted.address_landmark:
            missing_fields.append("address_landmark")
        if slot is None:
            missing_fields.append("preferred_time_slot")

        clarification_question: Optional[str] = None
        if missing_fields and not is_safety and not is_unsupported:
            prompts: list[str] = []
            if "appliance_problem" in missing_fields:
                prompts.append("what issue you are facing with the appliance")
            if "address_landmark" in missing_fields:
                prompts.append("a nearby address landmark")
            if "preferred_time_slot" in missing_fields:
                prompts.append(
                    "a specific 2-hour slot (09:00-11:00, 11:00-13:00, 14:00-16:00, or 16:00-18:00)"
                )
            clarification_question = "Could you please share " + " and ".join(prompts) + "?"

        # Optional RAG price check when customer asks for cost
        rag_cost_found: Optional[bool] = None
        rag_sources: list[dict[str, Any]] = []
        unknown_cost_escalation = False
        if extracted.unknown_cost_query and self.kb is not None:
            rag_res = self.kb.query_price(original_text)
            rag_cost_found = rag_res.found
            rag_sources = [s.model_dump() for s in rag_res.sources]
            if not rag_res.found:
                unknown_cost_escalation = True

        requires_escalation = False
        escalation_reason: Optional[str] = None
        if is_safety:
            requires_escalation = True
            escalation_reason = (
                "Urgent safety hazard reported (burning smell, smoke, sparks, or electrical/gas issue)."
            )
        elif is_unsupported:
            requires_escalation = True
            escalation_reason = "Unsupported appliance or unclear repair scope; requires human review."
        elif unknown_cost_escalation:
            requires_escalation = True
            escalation_reason = "Customer requested an unknown repair cost not in the price list."
        elif extracted.contradicts_confirmation:
            requires_escalation = True
            escalation_reason = "Customer contradicted prior confirmation; requires human review."

        result = DetailAgentResult(
            customer_id=customer_id,
            visit_id=visit_id,
            appliance_problem=extracted.appliance_problem,
            address_landmark=extracted.address_landmark,
            preferred_time_slot=slot,
            raw_time_expression=extracted.raw_time_expression,
            language_detected=extracted.language_detected,
            missing_fields=missing_fields,
            clarification_question=clarification_question,
            requires_escalation=requires_escalation,
            is_urgent_safety_issue=is_safety,
            is_unsupported_appliance=is_unsupported,
            ambiguous_slot=extracted.ambiguous_slot,
            unknown_cost_query=extracted.unknown_cost_query,
            rag_cost_found=rag_cost_found,
            rag_sources=rag_sources,
            escalation_reason=escalation_reason,
            original_customer_text=original_text,
        )

        self.save_extracted_fn(
            visit_id=visit_id,
            customer_id=customer_id,
            raw_utterances=customer_utterances,
            extracted_json=result.model_dump(),
            model_used=self.model_name,
        )
        return result


def detail_agent_node(state: AgentState) -> dict[str, Any]:
    """LangGraph-compatible node wrapper for DetailAgent."""
    agent = DetailAgent()
    try:
        result = agent.run(
            visit_id=state["visit_id"],
            customer_id=state["customer_id"],
            customer_utterances=state.get("customer_utterances", []),
        )
        return result.to_state_update()
    except DetailExtractionError as exc:
        return {
            "escalation_required": True,
            "escalation_reason": str(exc),
            "decision_reason": str(exc),
            "error_message": str(exc),
            "agent_steps": ["detail_agent"],
        }
