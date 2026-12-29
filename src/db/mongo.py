"""MongoDB connection and persistence utilities for transcripts, JSON, and decision logs."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Optional
from pymongo import MongoClient
from pymongo.database import Database
from pymongo.errors import PyMongoError

from src.config import get_settings
from src.db.postgres import DatabaseConnectionError

_CLIENT_CACHE: dict[str, MongoClient] = {}


def get_mongo_client(mongodb_uri: Optional[str] = None) -> MongoClient:
    """Return a pooled MongoClient with a short selection timeout."""
    uri = mongodb_uri or get_settings().mongodb_uri
    if not uri:
        raise DatabaseConnectionError("MONGODB_URI is empty. Configure it in .env.")
    if uri not in _CLIENT_CACHE:
        _CLIENT_CACHE[uri] = MongoClient(uri, serverSelectionTimeoutMS=3000)
    return _CLIENT_CACHE[uri]


def get_mongo_db(
    mongodb_uri: Optional[str] = None, db_name: Optional[str] = None
) -> Database:
    """Return the configured MongoDB database using the pooled client."""
    settings = get_settings()
    uri = mongodb_uri or settings.mongodb_uri
    client = get_mongo_client(uri)
    return client[db_name or settings.mongodb_db_name]


def check_mongo_connection(
    mongodb_uri: Optional[str] = None, db_name: Optional[str] = None
) -> dict:
    """Verify MongoDB connectivity via ping and return server diagnostics."""
    settings = get_settings()
    uri = mongodb_uri or settings.mongodb_uri
    client = MongoClient(uri, serverSelectionTimeoutMS=3000) if uri else get_mongo_client(uri)
    try:
        client.admin.command("ping")
        info = client.server_info()
    except PyMongoError as exc:
        client.close()
        raise DatabaseConnectionError(
            "Cannot connect to MongoDB. Ensure mongod is running (local service "
            "or MongoDB Atlas) and MONGODB_URI in .env is valid. "
            f"Underlying error: {exc}"
        ) from exc
    return {"status": "ok", "version": info.get("version", "unknown"), "db": db_name or settings.mongodb_db_name}


def save_call_transcript(
    visit_id: int,
    customer_id: int,
    scheduled_date: str,
    turns: list[dict[str, Any]],
    has_contradiction: bool = False,
    mongodb_uri: Optional[str] = None,
    db_name: Optional[str] = None,
) -> str:
    """Persist append-only call transcript to MongoDB call_transcripts collection."""
    db = get_mongo_db(mongodb_uri, db_name)
    doc = {
        "visit_id": visit_id,
        "customer_id": customer_id,
        "scheduled_date": scheduled_date,
        "turns": turns,
        "has_contradiction": has_contradiction,
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    result = db["call_transcripts"].insert_one(doc)
    return str(result.inserted_id)


def save_extracted_details(
    visit_id: int,
    customer_id: int,
    raw_utterances: list[str],
    extracted_json: dict[str, Any],
    model_used: str,
    mongodb_uri: Optional[str] = None,
    db_name: Optional[str] = None,
) -> str:
    """Persist Pydantic-validated extracted JSON to MongoDB extracted_details collection."""
    db = get_mongo_db(mongodb_uri, db_name)
    doc = {
        "visit_id": visit_id,
        "customer_id": customer_id,
        "raw_utterances": raw_utterances,
        "extracted_json": extracted_json,
        "model_used": model_used,
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    result = db["extracted_details"].insert_one(doc)
    return str(result.inserted_id)


def save_decision_log(
    visit_id: int,
    agent_name: str,
    action: str,
    reason: str,
    booking_status: str,
    technician_id: Optional[int] = None,
    time_slot: Optional[str] = None,
    waitlist_promoted_visit_id: Optional[int] = None,
    mongodb_uri: Optional[str] = None,
    db_name: Optional[str] = None,
) -> str:
    """Persist agent decision and mandatory one-line reason to agent_decision_logs."""
    db = get_mongo_db(mongodb_uri, db_name)
    doc = {
        "visit_id": visit_id,
        "agent_name": agent_name,
        "action": action,
        "reason": reason,
        "booking_status": booking_status,
        "technician_id": technician_id,
        "time_slot": time_slot,
        "waitlist_promoted_visit_id": waitlist_promoted_visit_id,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
    result = db["agent_decision_logs"].insert_one(doc)
    return str(result.inserted_id)


def fetch_recent_decision_logs(
    limit: int = 50,
    mongodb_uri: Optional[str] = None,
    db_name: Optional[str] = None,
) -> list[dict[str, Any]]:
    """Retrieve recent decision logs from MongoDB ordered newest-first."""
    db = get_mongo_db(mongodb_uri, db_name)
    cursor = db["agent_decision_logs"].find({}, {"_id": 0}).sort("timestamp", -1).limit(limit)
    return list(cursor)


def fetch_latest_transcript(
    visit_id: int,
    mongodb_uri: Optional[str] = None,
    db_name: Optional[str] = None,
) -> Optional[dict[str, Any]]:
    """Retrieve the latest call transcript document for a visit from MongoDB."""
    db = get_mongo_db(mongodb_uri, db_name)
    return db["call_transcripts"].find_one(
        {"visit_id": visit_id}, {"_id": 0}, sort=[("created_at", -1)]
    )


def fetch_latest_extracted_details(
    visit_id: int,
    mongodb_uri: Optional[str] = None,
    db_name: Optional[str] = None,
) -> Optional[dict[str, Any]]:
    """Retrieve the latest extracted details document for a visit from MongoDB."""
    db = get_mongo_db(mongodb_uri, db_name)
    return db["extracted_details"].find_one(
        {"visit_id": visit_id}, {"_id": 0}, sort=[("created_at", -1)]
    )
