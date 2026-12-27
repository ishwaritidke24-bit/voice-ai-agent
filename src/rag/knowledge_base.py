"""FAISS-backed RAG knowledge base with separate FAQ and repair price retrievers."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any, Literal, Optional

from langchain_community.vectorstores import FAISS
from langchain_core.documents import Document
from langchain_core.embeddings import Embeddings
from langchain_core.vectorstores import VectorStoreRetriever
from pydantic import BaseModel, Field

from src.rag.embeddings import canonicalize_tokens, get_embeddings
from src.rag.loader import load_faq_documents, load_price_documents

SAFETY_HAZARD_TERMS: tuple[str, ...] = (
    "burning smell",
    "burning",
    "smoke",
    "spark",
    "sparks",
    "sparking",
    "electric shock",
    "short circuit",
    "gas leak",
    "fire",
    "jalne",
    "dhuan",
    "chingari",
)

UNSUPPORTED_APPLIANCE_TERMS: tuple[str, ...] = (
    "solar water heater",
    "commercial chiller",
    "espresso machine",
    "coffee maker",
    "television",
    "tv",
    "laptop",
    "geyser",
    "water purifier",
    "ro purifier",
)

STOPWORDS: frozenset[str] = frozenset(
    {
        "the", "is", "are", "my", "a", "an", "for", "of", "to", "in", "on", "and",
        "or", "how", "much", "what", "why", "cost", "price", "estimate", "repair",
        "does", "do", "it", "not", "with", "from", "can", "you", "tell", "me",
    }
)


class RetrievedSource(BaseModel):
    """Source document and metadata returned with every RAG answer."""

    doc_id: str
    source_type: Literal["faq", "price_list"]
    content: str
    metadata: dict[str, Any] = Field(default_factory=dict)
    score: float


class RAGQueryResult(BaseModel):
    """Structured RAG response consumed by Detail and Decision Agents."""

    query: str
    query_type: Literal["faq", "price_list", "safety_escalated"]
    found: bool
    answer: str
    is_estimate: bool = False
    requires_escalation: bool = False
    escalation_reason: Optional[str] = None
    is_urgent_safety_issue: bool = False
    price_min: Optional[int] = None
    price_max: Optional[int] = None
    currency: Optional[str] = None
    sources: list[RetrievedSource] = Field(default_factory=list)


def detect_safety_hazard(query: str) -> bool:
    """Return True if query mentions burning smell, smoke, sparks, or electrical/gas hazards."""
    lowered = query.lower()
    return any(term in lowered for term in SAFETY_HAZARD_TERMS)


def _meaningful_tokens(text: str) -> set[str]:
    return {
        tok
        for tok in canonicalize_tokens(text)
        if tok not in STOPWORDS and len(tok) > 1
    }


def _has_grounding_overlap(query: str, doc: Document, min_overlap: int = 1) -> bool:
    """Verify retrieved document shares meaningful domain tokens with the query."""
    query_tokens = _meaningful_tokens(query)
    if not query_tokens:
        return False
    doc_tokens = _meaningful_tokens(doc.page_content)
    return len(query_tokens & doc_tokens) >= min_overlap


class ApplianceKnowledgeBase:
    """Manages separate local FAISS stores for FAQ and repair price list retrieval."""

    def __init__(
        self,
        use_mock: Optional[bool] = None,
        faq_path: Optional[Path] = None,
        price_path: Optional[Path] = None,
        embeddings: Optional[Embeddings] = None,
        max_l2_distance: float = 1.85,
    ) -> None:
        self.embeddings = embeddings or get_embeddings(use_mock=use_mock)
        self.max_l2_distance = max_l2_distance

        self.faq_docs = load_faq_documents(faq_path=faq_path)
        self.price_docs = load_price_documents(price_path=price_path)

        self.faq_store = FAISS.from_documents(self.faq_docs, self.embeddings)
        self.price_store = FAISS.from_documents(self.price_docs, self.embeddings)

    @property
    def faq_retriever(self) -> VectorStoreRetriever:
        """Separate LangChain retriever for FAQ documents."""
        return self.faq_store.as_retriever(search_kwargs={"k": 2})

    @property
    def price_retriever(self) -> VectorStoreRetriever:
        """Separate LangChain retriever for repair price list documents."""
        return self.price_store.as_retriever(search_kwargs={"k": 2})

    def _build_safety_escalation(self, query: str) -> RAGQueryResult:
        safety_docs = [
            doc for doc in self.faq_docs if doc.metadata.get("doc_id") == "faq-010"
        ]
        sources = [
            RetrievedSource(
                doc_id=doc.metadata["doc_id"],
                source_type="faq",
                content=doc.page_content,
                metadata=doc.metadata,
                score=0.0,
            )
            for doc in safety_docs
        ]
        return RAGQueryResult(
            query=query,
            query_type="safety_escalated",
            found=True,
            answer=(
                "URGENT SAFETY ESCALATION: Please switch off the appliance at the main wall "
                "socket or MCB breaker if safe to do so, keep away from the unit, and wait "
                "for our human specialist. Do not attempt any DIY troubleshooting."
            ),
            is_estimate=False,
            requires_escalation=True,
            escalation_reason="Urgent safety hazard reported (burning smell, smoke, sparks, or electrical/gas issue).",
            is_urgent_safety_issue=True,
            sources=sources,
        )

    def _is_unsupported_appliance(self, query: str) -> bool:
        lowered = query.lower()
        return any(term in lowered for term in UNSUPPORTED_APPLIANCE_TERMS)

    def query_faq(self, query: str, k: int = 2) -> RAGQueryResult:
        """Retrieve grounded FAQ guidance or flag unavailable/unsupported queries for escalation."""
        if detect_safety_hazard(query):
            return self._build_safety_escalation(query)

        if self._is_unsupported_appliance(query):
            return RAGQueryResult(
                query=query,
                query_type="faq",
                found=False,
                answer="Information unavailable: this appliance type is not supported in our FAQ knowledge base. Escalating to a human specialist.",
                requires_escalation=True,
                escalation_reason="Unsupported appliance requested in FAQ query.",
                sources=[],
            )

        results = self.faq_store.similarity_search_with_score(query, k=k)
        grounded: list[tuple[Document, float]] = [
            (doc, float(score))
            for doc, score in results
            if float(score) <= self.max_l2_distance and _has_grounding_overlap(query, doc)
        ]

        if not grounded:
            return RAGQueryResult(
                query=query,
                query_type="faq",
                found=False,
                answer="Information unavailable in our FAQ knowledge base. Escalating to a human specialist.",
                requires_escalation=True,
                escalation_reason="Requested FAQ information not found in knowledge base.",
                sources=[],
            )

        sources = [
            RetrievedSource(
                doc_id=doc.metadata["doc_id"],
                source_type="faq",
                content=doc.page_content,
                metadata=doc.metadata,
                score=score,
            )
            for doc, score in grounded
        ]
        top_doc = grounded[0][0]
        return RAGQueryResult(
            query=query,
            query_type="faq",
            found=True,
            answer=top_doc.page_content,
            is_estimate=False,
            requires_escalation=False,
            sources=sources,
        )

    def query_price(self, query: str, k: int = 2) -> RAGQueryResult:
        """Retrieve repair price estimate from the separate price list or flag unknown cost."""
        if detect_safety_hazard(query):
            return self._build_safety_escalation(query)

        if self._is_unsupported_appliance(query):
            return RAGQueryResult(
                query=query,
                query_type="price_list",
                found=False,
                answer="Repair cost unavailable: unsupported appliance. Escalating to a human specialist.",
                requires_escalation=True,
                escalation_reason="Unsupported appliance repair cost requested.",
                sources=[],
            )

        results = self.price_store.similarity_search_with_score(query, k=k)
        # Require stronger grounding (appliance + issue overlap) for price estimates
        grounded: list[tuple[Document, float]] = []
        for doc, score in results:
            if float(score) > self.max_l2_distance:
                continue
            appliance_tokens = _meaningful_tokens(doc.metadata.get("appliance", ""))
            issue_tokens = _meaningful_tokens(doc.metadata.get("issue", ""))
            q_tokens = _meaningful_tokens(query)
            if (q_tokens & appliance_tokens) and (q_tokens & issue_tokens):
                grounded.append((doc, float(score)))

        if not grounded:
            return RAGQueryResult(
                query=query,
                query_type="price_list",
                found=False,
                answer=(
                    "Estimated repair cost is unavailable in our price list. "
                    "Flagged for human escalation."
                ),
                is_estimate=False,
                requires_escalation=True,
                escalation_reason="Unknown repair cost not listed in the repair price list.",
                sources=[],
            )

        sources = [
            RetrievedSource(
                doc_id=doc.metadata["doc_id"],
                source_type="price_list",
                content=doc.page_content,
                metadata=doc.metadata,
                score=score,
            )
            for doc, score in grounded
        ]
        meta = grounded[0][0].metadata
        p_min = int(meta["estimated_price_min"])
        p_max = int(meta["estimated_price_max"])
        currency = str(meta["currency"])
        return RAGQueryResult(
            query=query,
            query_type="price_list",
            found=True,
            answer=(
                f"Estimated cost for {meta['appliance']} ({meta['issue']}): "
                f"{p_min}-{p_max} {currency} (estimate only, not a confirmed quotation; "
                "final quote is confirmed after technician inspection)."
            ),
            is_estimate=True,
            requires_escalation=False,
            price_min=p_min,
            price_max=p_max,
            currency=currency,
            sources=sources,
        )
