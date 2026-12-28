"""Pytest configuration: enforce offline test defaults and preload FAISS on Windows."""

import os

# Keep automated tests deterministic and offline even when .env enables live DB/LLM
os.environ["USE_LIVE_DB"] = "false"
os.environ["USE_MOCK_LLM"] = "true"
os.environ["LANGSMITH_TRACING"] = "false"
os.environ["LANGCHAIN_TRACING_V2"] = "false"

import faiss  # noqa: F401, E402
