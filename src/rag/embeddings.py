"""Embedding providers for RAG (live Gemini embeddings and deterministic mock embeddings)."""

from __future__ import annotations

import hashlib
import math
import re
from typing import Optional

from langchain_core.embeddings import Embeddings
from langchain_google_genai import GoogleGenerativeAIEmbeddings

from src.config import get_settings


DOMAIN_SYNONYMS: dict[str, tuple[str, ...]] = {
    "fridge": ("refrigerator",),
    "freezer": ("refrigerator",),
    "washer": ("washing", "machine"),
    "aircon": ("ac",),
    "cold": ("cooling",),
    "cool": ("cooling",),
    "drain": ("drainage",),
    "draining": ("drainage",),
    "leak": ("leakage",),
    "leaking": ("leakage",),
    "heat": ("heating",),
    "noisy": ("noise",),
    "loud": ("noise",),
}


EMBEDDING_STOPWORDS: frozenset[str] = frozenset(
    {
        "the", "is", "are", "my", "a", "an", "for", "of", "to", "in", "on", "and",
        "or", "how", "much", "what", "why", "does", "do", "it", "not", "with",
        "from", "can", "you", "tell", "me", "that", "this", "there", "i", "will",
        "be", "won", "t", "isn", "s", "getting", "fix", "repair",
    }
)


def canonicalize_tokens(text: str) -> list[str]:
    """Tokenize text and expand common appliance/issue synonyms deterministically."""
    raw_tokens = re.findall(r"[a-z0-9]+", text.lower())
    expanded: list[str] = []
    for tok in raw_tokens:
        if tok in EMBEDDING_STOPWORDS:
            continue
        expanded.append(tok)
        if tok in DOMAIN_SYNONYMS:
            expanded.extend(DOMAIN_SYNONYMS[tok])
    return expanded


class DeterministicMockEmbeddings(Embeddings):
    """Deterministic L2-normalized token/bigram hash embeddings for offline testing.

    Note: Uses deterministic token/bigram hashing with domain synonym expansion
    rather than learned neural semantics; suitable for offline CI tests only.
    """

    def __init__(self, dimensions: int = 512) -> None:
        self.dimensions = dimensions

    def _embed_text(self, text: str) -> list[float]:
        tokens = canonicalize_tokens(text)
        bigrams = [f"{tokens[i]}_{tokens[i + 1]}" for i in range(len(tokens) - 1)]
        features = tokens + bigrams

        vec = [0.0] * self.dimensions
        for feat in features:
            digest = hashlib.sha256(feat.encode("utf-8")).digest()
            idx = int.from_bytes(digest[:4], "big") % self.dimensions
            sign = 1.0 if (digest[4] % 2 == 0) else -1.0
            vec[idx] += sign

        norm = math.sqrt(sum(v * v for v in vec))
        if norm > 0.0:
            vec = [v / norm for v in vec]
        return vec

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        """Embed a list of documents deterministically."""
        return [self._embed_text(text) for text in texts]

    def embed_query(self, text: str) -> list[float]:
        """Embed a single query deterministically."""
        return self._embed_text(text)


def get_embeddings(use_mock: Optional[bool] = None) -> Embeddings:
    """Return mock or live Gemini embeddings; never silently fall back on live failure."""
    settings = get_settings()
    mock_mode = settings.use_mock_llm if use_mock is None else use_mock

    if mock_mode:
        return DeterministicMockEmbeddings()

    settings.validate_for_live_llm()
    return GoogleGenerativeAIEmbeddings(
        model=settings.gemini_embedding_model,
        google_api_key=settings.gemini_api_key,
    )
