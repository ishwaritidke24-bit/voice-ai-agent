"""Document loaders and chunkers for the FAQ knowledge base and repair price list."""

from __future__ import annotations

import json
from pathlib import Path

from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter

DEFAULT_DATA_DIR = Path(__file__).resolve().parent.parent.parent / "data"


def load_faq_documents(
    faq_path: Path | None = None,
    chunk_size: int = 500,
    chunk_overlap: int = 50,
) -> list[Document]:
    """Load and chunk FAQ JSON entries into LangChain Documents."""
    path = faq_path or (DEFAULT_DATA_DIR / "faq_kb.json")
    raw_entries = json.loads(path.read_text(encoding="utf-8"))

    docs: list[Document] = []
    for entry in raw_entries:
        content = (
            f"Appliance: {entry['appliance']}\n"
            f"Category: {entry['category']}\n"
            f"Question: {entry['question']}\n"
            f"Answer: {entry['answer']}"
        )
        docs.append(
            Document(
                page_content=content,
                metadata={
                    "doc_id": entry["id"],
                    "source_type": "faq",
                    "category": entry["category"],
                    "appliance": entry["appliance"],
                    "question": entry["question"],
                },
            )
        )

    splitter = RecursiveCharacterTextSplitter(
        chunk_size=chunk_size, chunk_overlap=chunk_overlap
    )
    return splitter.split_documents(docs)


def load_price_documents(
    price_path: Path | None = None,
    chunk_size: int = 500,
    chunk_overlap: int = 50,
) -> list[Document]:
    """Load and chunk repair price list JSON entries into LangChain Documents."""
    path = price_path or (DEFAULT_DATA_DIR / "repair_price_list.json")
    raw_entries = json.loads(path.read_text(encoding="utf-8"))

    docs: list[Document] = []
    for entry in raw_entries:
        content = (
            f"Appliance: {entry['appliance']}\n"
            f"Issue: {entry['issue']}\n"
            f"Estimated Price: {entry['estimated_price_min']}-{entry['estimated_price_max']} "
            f"{entry['currency']} ({entry['price_type']})\n"
            f"Notes: {entry['notes']}"
        )
        docs.append(
            Document(
                page_content=content,
                metadata={
                    "doc_id": entry["id"],
                    "source_type": "price_list",
                    "appliance": entry["appliance"],
                    "issue": entry["issue"],
                    "estimated_price_min": entry["estimated_price_min"],
                    "estimated_price_max": entry["estimated_price_max"],
                    "currency": entry["currency"],
                    "price_type": entry["price_type"],
                },
            )
        )

    splitter = RecursiveCharacterTextSplitter(
        chunk_size=chunk_size, chunk_overlap=chunk_overlap
    )
    return splitter.split_documents(docs)
