"""FastAPI application exposing the Shramii Voice AI Agent operations API."""

from __future__ import annotations

import os
import sys
from typing import Optional

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

if sys.platform == "win32":
    os.environ.setdefault("FAISS_NO_AVX2", "1")

from src.api.state_service import DispatchStateService
from src.db.postgres import DatabaseConnectionError


class SimulateCallRequest(BaseModel):
    """Payload for simulating an outbound customer call through LangGraph."""

    visit_id: int
    call_answered: bool = True
    dtmf_inputs: list[str] = Field(default_factory=list)
    customer_utterances: list[str] = Field(default_factory=list)


def create_app(service: Optional[DispatchStateService] = None) -> FastAPI:
    """Create and configure the FastAPI application."""
    app = FastAPI(
        title="Shramii Appliance Repair Operations API",
        version="1.0.0",
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    state_service = service or DispatchStateService()

    @app.get("/api/health")
    def health() -> dict:
        return state_service.get_health()

    @app.get("/api/overview")
    def overview() -> dict:
        try:
            return state_service.get_overview()
        except DatabaseConnectionError as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc

    @app.post("/api/simulate-call")
    def simulate_call(payload: SimulateCallRequest) -> dict:
        try:
            return state_service.run_call(
                visit_id=payload.visit_id,
                call_answered=payload.call_answered,
                dtmf_inputs=payload.dtmf_inputs,
                customer_utterances=payload.customer_utterances,
            )
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except DatabaseConnectionError as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc

    @app.post("/api/scenarios/{scenario_key}")
    def run_scenario(scenario_key: str) -> dict:
        try:
            return state_service.run_preset_scenario(scenario_key)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except DatabaseConnectionError as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc

    @app.post("/api/reset")
    def reset() -> dict:
        try:
            state_service.reset()
            return {"status": "reset", "overview": state_service.get_overview()}
        except DatabaseConnectionError as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc

    return app


app = create_app()
