"""Pytest configuration: preload FAISS on Windows before test-level capture hooks."""

import faiss  # noqa: F401
