# Recording & Editing Notes — Shramii Voice AI Demo

- **Target Output:** `submission/Shramii_Voice_AI_Demo.mp4`
- **Format:** MP4 (H.264 `libx264`, `yuv420p`, 30 fps, `1920x1080`) with AAC stereo/mono audio (`44100 Hz`, `128 kbps`).
- **Capture Mode:** Strictly offline (`USE_LIVE_DB=false`, `USE_MOCK_LLM=true`, `LANGSMITH_TRACING=false`). Live PostgreSQL and MongoDB databases were never connected or modified.
- **Dashboard Capture:** FastAPI (`uvicorn src.api.app:app --port 8000`) + built React frontend (`vite preview --port 4173`) captured via Playwright + Microsoft Edge at `1920x1080`.
- **Voiceover:** Synthesized offline via Windows `System.Speech.Synthesis.SpeechSynthesizer` (`Microsoft Zira Desktop`), normalized and synchronized per-scene so every narration segment completes cleanly before transitioning.
- **Captions & Titles:** Each scene includes a bottom-bar editorial caption banner and section title for readability.
