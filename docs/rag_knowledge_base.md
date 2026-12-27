# RAG Knowledge Base & Repair Price List

## 1. Architecture Overview

The RAG subsystem (`src/rag/`) provides grounded FAQ guidance and estimated repair pricing using **LangChain** and a local **FAISS** vector store, with two strictly separated indices:

1. **FAQ Knowledge Base (`data/faq_kb.json`)** -> `ApplianceKnowledgeBase.faq_store` & `faq_retriever`
   - Supported appliances (`Split AC`, `Window AC`, `Washing Machine`, `Refrigerator`, `Microwave`, `Dishwasher`)
   - Common problems and safe, non-invasive troubleshooting checks
   - Service & scheduling policies and urgent safety escalation rules
2. **Repair Price List (`data/repair_price_list.json`)** -> `ApplianceKnowledgeBase.price_store` & `price_retriever`
   - Deterministic `estimated_price_min`, `estimated_price_max`, `currency` (`INR`), and `price_type: "estimate"`
   - Every price response explicitly states that it is an **estimate only, not a confirmed quotation**.

### Answering & Safety Rules
- **Safety Escalation First:** Queries mentioning `burning smell`, `smoke`, `sparks`, `electric shock`, `short circuit`, `gas leak`, or `fire` immediately return `query_type="safety_escalated"`, `is_urgent_safety_issue=True`, and `requires_escalation=True`, instructing the customer to switch off power safely without DIY troubleshooting.
- **No Fabrication:** If a repair cost or appliance is not grounded in the retrieved documents, `found=False` and `requires_escalation=True` are returned so the Detail/Decision Agents escalate to a human.
- **Source Attribution:** Every grounded response includes `RetrievedSource` objects (`doc_id`, `source_type`, `content`, `metadata`, `score`).

---

## 2. Adding or Updating Entries

### Adding an FAQ Entry
Edit `data/faq_kb.json` and append an object with unique `id`:
```json
{
  "id": "faq-011",
  "category": "common_problems",
  "appliance": "Split AC",
  "question": "Your question here",
  "answer": "Grounded answer and safe check here."
}
```

### Adding a Repair Price Entry
Edit `data/repair_price_list.json` and append an object with `price_type: "estimate"`:
```json
{
  "id": "price-009",
  "appliance": "Refrigerator",
  "issue": "Door gasket replacement",
  "estimated_price_min": 600,
  "estimated_price_max": 1100,
  "currency": "INR",
  "price_type": "estimate",
  "notes": "Estimate only; final quotation is confirmed after on-site technician inspection."
}
```
Restart or re-instantiate `ApplianceKnowledgeBase()` to rebuild the local FAISS indices.

---

## 3. Mock Mode vs. Live Gemini Configuration

- **Deterministic Mock Mode (`USE_MOCK_LLM=true`):**
  Uses `DeterministicMockEmbeddings` (`src/rag/embeddings.py`), which hashes tokens and bigrams into L2-normalized 256-dimensional vectors and indexes them in FAISS. Requires **no** `GEMINI_API_KEY` or network access.
- **Live Gemini Mode (`USE_MOCK_LLM=false`):**
  Uses `GoogleGenerativeAIEmbeddings` with `GEMINI_EMBEDDING_MODEL` (default `models/text-embedding-004`) and `GEMINI_API_KEY`. If `GEMINI_API_KEY` is missing, `get_embeddings()` raises `ValueError` immediately without silently falling back to mock retrieval.
