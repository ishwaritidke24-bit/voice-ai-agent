"""Initialize PostgreSQL schema, seed deterministic mock data, and verify MongoDB."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from data.mock_seed import reset_and_seed_database
from src.db.mongo import check_mongo_connection
from src.db.postgres import DatabaseConnectionError, check_postgres_connection


def main() -> int:
    """Run database diagnostics and seed PostgreSQL."""
    try:
        pg_info = check_postgres_connection()
        print(f"[OK] PostgreSQL connected: {pg_info['version']}")
        counts = reset_and_seed_database()
        print(f"[OK] PostgreSQL seeded: {counts}")
    except DatabaseConnectionError as exc:
        print(f"[ERROR] PostgreSQL check/seed failed:\n{exc}")
        return 1

    try:
        mongo_info = check_mongo_connection()
        print(f"[OK] MongoDB connected: v{mongo_info['version']} (db={mongo_info['db']})")
    except DatabaseConnectionError as exc:
        print(f"[ERROR] MongoDB check failed:\n{exc}")
        return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
