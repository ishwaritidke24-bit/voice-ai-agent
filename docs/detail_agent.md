# Bilingual Detail Agent Documentation

## Supported Languages
`DetailAgent` (`src/agents/detail_agent.py`) supports **English (`en`)**, **Hindi (`hi`, Devanagari)**, and **Hinglish (`hinglish`, Romanized Hindi-English)** customer utterances.

## Strict Extraction Rules
1. **No Invention:** Missing `appliance_problem`, `address_landmark`, or `preferred_time_slot` fields remain `None` and are listed in `missing_fields`.
2. **Ambiguous Time Protection:** Vague phrases such as *"sometime after lunch, maybe"* or *"kal afternoon mein aana"* set `preferred_time_slot = None`, `ambiguous_slot = True`, and generate a `clarification_question`.
3. **Reported Symptom vs. Diagnosis:** Extracted problems preserve the customer's reported wording (e.g., `Split AC: Customer reports '...'`) rather than fabricating a technical diagnosis.
4. **Safety & Unsupported Appliances:** Burning smell, smoke, sparks, or electrical/gas hazards immediately set `is_urgent_safety_issue = True` and `requires_escalation = True`. Unsupported appliances (e.g., solar water heaters) set `is_unsupported_appliance = True` and `requires_escalation = True`.
5. **10 JSONL Examples:** Stored in `data/extraction_examples.jsonl` covering English, Hindi, Hinglish, complete details, missing landmark/time, ambiguous time, safety hazard, unsupported appliance, and unclear problem.

## Mock Mode vs. Live Gemini Mode
- **Mock Mode (`USE_MOCK_LLM=true`):** Uses deterministic bilingual rule-based extraction (`_mock_extract`) with zero external API calls.
- **Live Gemini Mode (`USE_MOCK_LLM=false`):** Uses `ChatGoogleGenerativeAI` with `GEMINI_MODEL` and `.with_structured_output(ExtractedDetailsModel)`. Missing `GEMINI_API_KEY` raises `ValueError`; malformed LLM output raises `DetailExtractionError` without silent fallback.
