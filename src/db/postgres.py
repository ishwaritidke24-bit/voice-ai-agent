"""PostgreSQL connection, schema initialization, and transactional scheduling queries."""

from __future__ import annotations

from contextlib import contextmanager
from datetime import date
from typing import Iterator, Optional
import psycopg
from psycopg.rows import dict_row

from src.config import get_settings


class DatabaseConnectionError(RuntimeError):
    """Raised when a required database service cannot be reached."""


SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS customers (
    customer_id SERIAL PRIMARY KEY,
    name VARCHAR(120) NOT NULL,
    phone VARCHAR(20) UNIQUE NOT NULL,
    address TEXT NOT NULL,
    landmark VARCHAR(200),
    do_not_call BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS technicians (
    technician_id SERIAL PRIMARY KEY,
    name VARCHAR(120) NOT NULL,
    specialty VARCHAR(120) NOT NULL,
    is_active BOOLEAN NOT NULL DEFAULT TRUE
);

CREATE TABLE IF NOT EXISTS visits (
    visit_id SERIAL PRIMARY KEY,
    customer_id INT NOT NULL REFERENCES customers(customer_id),
    appliance_type VARCHAR(100) NOT NULL,
    issue_description TEXT,
    scheduled_date DATE NOT NULL,
    requested_slot VARCHAR(20) NOT NULL CHECK (
        requested_slot IN ('09:00-11:00', '11:00-13:00', '14:00-16:00', '16:00-18:00')
    ),
    status VARCHAR(30) NOT NULL CHECK (
        status IN (
            'PENDING', 'CONFIRMED', 'CANCELLED', 'RESCHEDULE_REQUESTED',
            'ESCALATED', 'DO_NOT_CALL', 'NO_ANSWER', 'SCHEDULED'
        )
    ),
    is_from_waitlist BOOLEAN NOT NULL DEFAULT FALSE,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS waiting_list (
    waitlist_id SERIAL PRIMARY KEY,
    customer_id INT NOT NULL REFERENCES customers(customer_id),
    appliance_type VARCHAR(100) NOT NULL,
    issue_description TEXT,
    preferred_slot VARCHAR(20) NOT NULL CHECK (
        preferred_slot IN ('09:00-11:00', '11:00-13:00', '14:00-16:00', '16:00-18:00', 'ANY')
    ),
    priority INT NOT NULL,
    status VARCHAR(20) NOT NULL DEFAULT 'WAITING' CHECK (
        status IN ('WAITING', 'PROMOTED', 'EXPIRED')
    ),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS call_responses (
    response_id SERIAL PRIMARY KEY,
    visit_id INT NOT NULL REFERENCES visits(visit_id),
    customer_id INT NOT NULL REFERENCES customers(customer_id),
    answered BOOLEAN NOT NULL,
    dtmf_key VARCHAR(10),
    is_valid_key BOOLEAN NOT NULL,
    outcome VARCHAR(30) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS final_schedule (
    schedule_id SERIAL PRIMARY KEY,
    visit_id INT UNIQUE NOT NULL REFERENCES visits(visit_id),
    technician_id INT NOT NULL REFERENCES technicians(technician_id),
    scheduled_date DATE NOT NULL,
    time_slot VARCHAR(20) NOT NULL CHECK (
        time_slot IN ('09:00-11:00', '11:00-13:00', '14:00-16:00', '16:00-18:00')
    ),
    assigned_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_tech_date_slot UNIQUE (technician_id, scheduled_date, time_slot)
);
"""


def get_postgres_connection(postgres_uri: Optional[str] = None) -> psycopg.Connection:
    """Open a PostgreSQL connection with clear diagnostics on failure."""
    uri = postgres_uri or get_settings().postgres_uri
    if not uri:
        raise DatabaseConnectionError("POSTGRES_URI is empty. Configure it in .env.")
    try:
        return psycopg.connect(uri, row_factory=dict_row, connect_timeout=5)
    except psycopg.Error as exc:
        raise DatabaseConnectionError(
            "Cannot connect to PostgreSQL. Ensure PostgreSQL is running (local service "
            "or hosted instance) and POSTGRES_URI in .env is valid. "
            f"Underlying error: {exc}"
        ) from exc


@contextmanager
def postgres_transaction(postgres_uri: Optional[str] = None) -> Iterator[psycopg.Connection]:
    """Context manager for a SERIALIZABLE PostgreSQL transaction."""
    conn = get_postgres_connection(postgres_uri)
    try:
        conn.execute("BEGIN ISOLATION LEVEL SERIALIZABLE")
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def check_postgres_connection(postgres_uri: Optional[str] = None) -> dict:
    """Verify PostgreSQL connectivity and return server version diagnostics."""
    with get_postgres_connection(postgres_uri) as conn:
        row = conn.execute("SELECT version() AS version").fetchone()
        return {"status": "ok", "version": row["version"] if row else "unknown"}


def init_postgres_schema(postgres_uri: Optional[str] = None) -> None:
    """Create all PostgreSQL tables and double-booking constraints."""
    with get_postgres_connection(postgres_uri) as conn:
        conn.execute(SCHEMA_SQL)
        conn.commit()


def is_customer_do_not_call(customer_id: int, postgres_uri: Optional[str] = None) -> bool:
    """Return True if the customer has persistent do_not_call enabled."""
    with get_postgres_connection(postgres_uri) as conn:
        row = conn.execute(
            "SELECT do_not_call FROM customers WHERE customer_id = %s",
            (customer_id,),
        ).fetchone()
        if row is None:
            raise ValueError(f"Customer {customer_id} not found.")
        return bool(row["do_not_call"])


def mark_customer_do_not_call(
    customer_id: int, visit_id: int, postgres_uri: Optional[str] = None
) -> Optional[dict]:
    """Persist do_not_call=TRUE, set visit status to DO_NOT_CALL, and release any slot."""
    with postgres_transaction(postgres_uri) as conn:
        conn.execute(
            "UPDATE customers SET do_not_call = TRUE WHERE customer_id = %s",
            (customer_id,),
        )
        conn.execute(
            "UPDATE visits SET status = 'DO_NOT_CALL', updated_at = NOW() WHERE visit_id = %s",
            (visit_id,),
        )
        freed = conn.execute(
            "DELETE FROM final_schedule WHERE visit_id = %s "
            "RETURNING technician_id, scheduled_date, time_slot",
            (visit_id,),
        ).fetchone()
        return dict(freed) if freed else None


def record_call_response(
    visit_id: int,
    customer_id: int,
    answered: bool,
    dtmf_key: Optional[str],
    is_valid_key: bool,
    outcome: str,
    postgres_uri: Optional[str] = None,
) -> int:
    """Insert a call_responses audit row and return response_id."""
    with postgres_transaction(postgres_uri) as conn:
        row = conn.execute(
            """
            INSERT INTO call_responses (visit_id, customer_id, answered, dtmf_key, is_valid_key, outcome)
            VALUES (%s, %s, %s, %s, %s, %s)
            RETURNING response_id
            """,
            (visit_id, customer_id, answered, dtmf_key, is_valid_key, outcome),
        ).fetchone()
        return int(row["response_id"])


def update_visit_status(
    visit_id: int, new_status: str, postgres_uri: Optional[str] = None
) -> None:
    """Update a visit's status inside a SERIALIZABLE PostgreSQL transaction."""
    with postgres_transaction(postgres_uri) as conn:
        conn.execute(
            "UPDATE visits SET status = %s, updated_at = NOW() WHERE visit_id = %s",
            (new_status, visit_id),
        )


def release_visit_assignment(
    visit_id: int, new_status: str, postgres_uri: Optional[str] = None
) -> Optional[dict]:
    """Safely release any existing technician slot for a visit and update its status."""
    with postgres_transaction(postgres_uri) as conn:
        conn.execute(
            "UPDATE visits SET status = %s, updated_at = NOW() WHERE visit_id = %s",
            (new_status, visit_id),
        )
        freed = conn.execute(
            "DELETE FROM final_schedule WHERE visit_id = %s "
            "RETURNING technician_id, scheduled_date, time_slot",
            (visit_id,),
        ).fetchone()
        return dict(freed) if freed else None


def assign_technician_slot(
    visit_id: int,
    scheduled_date: date | str,
    time_slot: str,
    postgres_uri: Optional[str] = None,
) -> Optional[int]:
    """Atomically assign an available technician in final_schedule, or return None if full."""
    with postgres_transaction(postgres_uri) as conn:
        existing = conn.execute(
            "SELECT technician_id, time_slot FROM final_schedule WHERE visit_id = %s FOR UPDATE",
            (visit_id,),
        ).fetchone()
        if existing and existing["time_slot"] == time_slot:
            conn.execute(
                "UPDATE visits SET status = 'SCHEDULED', requested_slot = %s, updated_at = NOW() "
                "WHERE visit_id = %s",
                (time_slot, visit_id),
            )
            return int(existing["technician_id"])

        if existing:
            conn.execute("DELETE FROM final_schedule WHERE visit_id = %s", (visit_id,))

        available = conn.execute(
            """
            SELECT t.technician_id
            FROM technicians t
            WHERE t.is_active = TRUE
              AND NOT EXISTS (
                  SELECT 1
                  FROM final_schedule fs
                  WHERE fs.technician_id = t.technician_id
                    AND fs.scheduled_date = %s
                    AND fs.time_slot = %s
              )
            ORDER BY t.technician_id ASC
            LIMIT 1
            FOR UPDATE OF t
            """,
            (scheduled_date, time_slot),
        ).fetchone()

        if available is None:
            return None

        tech_id = int(available["technician_id"])
        conn.execute(
            """
            INSERT INTO final_schedule (visit_id, technician_id, scheduled_date, time_slot)
            VALUES (%s, %s, %s, %s)
            """,
            (visit_id, tech_id, scheduled_date, time_slot),
        )
        conn.execute(
            "UPDATE visits SET status = 'SCHEDULED', requested_slot = %s, updated_at = NOW() "
            "WHERE visit_id = %s",
            (time_slot, visit_id),
        )
        return tech_id


def promote_from_waitlist(
    freed_technician_id: int,
    scheduled_date: date | str,
    freed_slot: str,
    postgres_uri: Optional[str] = None,
) -> Optional[int]:
    """Promote the highest-priority compatible waiting_list customer into the freed slot."""
    with postgres_transaction(postgres_uri) as conn:
        candidate = conn.execute(
            """
            SELECT w.waitlist_id, w.customer_id, w.appliance_type, w.issue_description
            FROM waiting_list w
            JOIN customers c ON c.customer_id = w.customer_id
            WHERE w.status = 'WAITING'
              AND c.do_not_call = FALSE
              AND w.issue_description IS NOT NULL
              AND w.issue_description <> ''
              AND (w.preferred_slot = %s OR w.preferred_slot = 'ANY')
              AND NOT EXISTS (
                  SELECT 1
                  FROM final_schedule fs
                  JOIN visits v ON fs.visit_id = v.visit_id
                  WHERE v.customer_id = w.customer_id
                    AND v.scheduled_date = %s
              )
            ORDER BY w.priority ASC, w.created_at ASC
            LIMIT 1
            FOR UPDATE OF w
            """,
            (freed_slot, scheduled_date),
        ).fetchone()

        if candidate is None:
            return None

        visit_row = conn.execute(
            """
            INSERT INTO visits (
                customer_id, appliance_type, issue_description,
                scheduled_date, requested_slot, status, is_from_waitlist
            )
            VALUES (%s, %s, %s, %s, %s, 'SCHEDULED', TRUE)
            RETURNING visit_id
            """,
            (
                candidate["customer_id"],
                candidate["appliance_type"],
                candidate["issue_description"],
                scheduled_date,
                freed_slot,
            ),
        ).fetchone()
        new_visit_id = int(visit_row["visit_id"])

        conn.execute(
            """
            INSERT INTO final_schedule (visit_id, technician_id, scheduled_date, time_slot)
            VALUES (%s, %s, %s, %s)
            """,
            (new_visit_id, freed_technician_id, scheduled_date, freed_slot),
        )
        conn.execute(
            "UPDATE waiting_list SET status = 'PROMOTED' WHERE waitlist_id = %s",
            (candidate["waitlist_id"],),
        )
        return new_visit_id


def get_available_slots(
    scheduled_date: date | str, postgres_uri: Optional[str] = None
) -> list[str]:
    """Return time slots on scheduled_date that have at least one active technician free."""
    standard_slots = ("09:00-11:00", "11:00-13:00", "14:00-16:00", "16:00-18:00")
    with get_postgres_connection(postgres_uri) as conn:
        active_row = conn.execute(
            "SELECT COUNT(*) AS cnt FROM technicians WHERE is_active = TRUE"
        ).fetchone()
        active_techs = int(active_row["cnt"]) if active_row else 0
        if active_techs == 0:
            return []

        rows = conn.execute(
            """
            SELECT time_slot, COUNT(*) AS booked
            FROM final_schedule
            WHERE scheduled_date = %s
            GROUP BY time_slot
            """,
            (scheduled_date,),
        ).fetchall()
        booked_by_slot = {row["time_slot"]: int(row["booked"]) for row in rows}
        return [
            slot for slot in standard_slots if booked_by_slot.get(slot, 0) < active_techs
        ]


def update_visit_details(
    visit_id: int,
    *,
    issue_description: Optional[str] = None,
    landmark: Optional[str] = None,
    requested_slot: Optional[str] = None,
    postgres_uri: Optional[str] = None,
) -> None:
    """Persist extracted problem, landmark, or requested slot inside a SERIALIZABLE transaction."""
    with postgres_transaction(postgres_uri) as conn:
        row = conn.execute(
            "SELECT customer_id FROM visits WHERE visit_id = %s FOR UPDATE",
            (visit_id,),
        ).fetchone()
        if row is None:
            raise ValueError(f"Visit {visit_id} not found.")
        customer_id = int(row["customer_id"])

        if issue_description is not None:
            conn.execute(
                "UPDATE visits SET issue_description = %s, updated_at = NOW() WHERE visit_id = %s",
                (issue_description, visit_id),
            )
        if requested_slot is not None:
            conn.execute(
                "UPDATE visits SET requested_slot = %s, updated_at = NOW() WHERE visit_id = %s",
                (requested_slot, visit_id),
            )
        if landmark is not None:
            conn.execute(
                "UPDATE customers SET landmark = %s WHERE customer_id = %s",
                (landmark, customer_id),
            )


def fetch_visits_overview(
    scheduled_date: Optional[date | str] = None,
    postgres_uri: Optional[str] = None,
) -> list[dict]:
    """Retrieve visits joined with customers, final_schedule, and technicians."""
    with get_postgres_connection(postgres_uri) as conn:
        where_clause = "WHERE v.scheduled_date = %s" if scheduled_date is not None else ""
        params = (scheduled_date,) if scheduled_date is not None else ()
        rows = conn.execute(
            f"""
            SELECT
                v.visit_id,
                v.customer_id,
                c.name AS customer_name,
                c.phone AS customer_phone,
                v.appliance_type,
                COALESCE(v.issue_description, '') AS issue_description,
                COALESCE(c.landmark, '') AS landmark,
                COALESCE(fs.time_slot, v.requested_slot) AS service_window,
                v.scheduled_date::text AS scheduled_date,
                fs.technician_id AS assigned_technician_id,
                COALESCE(t.name, 'Unassigned') AS assigned_technician_name,
                v.status,
                v.is_from_waitlist,
                c.do_not_call
            FROM visits v
            JOIN customers c ON c.customer_id = v.customer_id
            LEFT JOIN final_schedule fs ON fs.visit_id = v.visit_id
            LEFT JOIN technicians t ON t.technician_id = fs.technician_id
            {where_clause}
            ORDER BY v.visit_id ASC
            """,
            params,
        ).fetchall()
        return [dict(r) for r in rows]


def fetch_dashboard_snapshot(
    scheduled_date: Optional[date | str] = None,
    postgres_uri: Optional[str] = None,
) -> dict:
    """Fetch visits, technician lanes, and waiting list over a single PostgreSQL connection."""
    standard_slots = ("09:00-11:00", "11:00-13:00", "14:00-16:00", "16:00-18:00")
    with get_postgres_connection(postgres_uri) as conn:
        where_clause = "WHERE v.scheduled_date = %s" if scheduled_date is not None else ""
        params = (scheduled_date,) if scheduled_date is not None else ()
        visit_rows = conn.execute(
            f"""
            SELECT
                v.visit_id,
                v.customer_id,
                c.name AS customer_name,
                c.phone AS customer_phone,
                v.appliance_type,
                COALESCE(v.issue_description, '') AS issue_description,
                COALESCE(c.landmark, '') AS landmark,
                COALESCE(fs.time_slot, v.requested_slot) AS service_window,
                v.scheduled_date::text AS scheduled_date,
                fs.technician_id AS assigned_technician_id,
                COALESCE(t.name, 'Unassigned') AS assigned_technician_name,
                v.status,
                v.is_from_waitlist,
                c.do_not_call
            FROM visits v
            JOIN customers c ON c.customer_id = v.customer_id
            LEFT JOIN final_schedule fs ON fs.visit_id = v.visit_id
            LEFT JOIN technicians t ON t.technician_id = fs.technician_id
            {where_clause}
            ORDER BY v.visit_id ASC
            """,
            params,
        ).fetchall()
        visits = [dict(r) for r in visit_rows]

        techs = conn.execute(
            "SELECT technician_id, name, specialty FROM technicians WHERE is_active = TRUE ORDER BY technician_id ASC"
        ).fetchall()

        wl_rows = conn.execute(
            """
            SELECT
                w.waitlist_id,
                w.customer_id,
                c.name AS customer_name,
                COALESCE(c.landmark, '') AS landmark,
                w.preferred_slot,
                w.priority,
                COALESCE(w.issue_description, '') AS issue_description,
                w.status
            FROM waiting_list w
            JOIN customers c ON c.customer_id = w.customer_id
            ORDER BY w.priority ASC, w.created_at ASC
            """
        ).fetchall()
        waiting_list = [dict(r) for r in wl_rows]

    lanes: list[dict] = []
    for t in techs:
        tech_id = int(t["technician_id"])
        slots: list[dict] = []
        for slot in standard_slots:
            assigned = next(
                (
                    v
                    for v in visits
                    if v["assigned_technician_id"] == tech_id and v["service_window"] == slot
                ),
                None,
            )
            slots.append(
                {
                    "time_slot": slot,
                    "occupied": assigned is not None,
                    "visit": assigned,
                }
            )
        lanes.append(
            {
                "technician_id": tech_id,
                "name": t["name"],
                "specialty": t["specialty"],
                "slots": slots,
            }
        )

    return {
        "visits": visits,
        "technicians": lanes,
        "waiting_list": waiting_list,
    }


def fetch_technician_lanes(
    scheduled_date: date | str,
    postgres_uri: Optional[str] = None,
) -> list[dict]:
    """Retrieve active technicians and their 4 chronological slots for scheduled_date."""
    standard_slots = ("09:00-11:00", "11:00-13:00", "14:00-16:00", "16:00-18:00")
    visits = fetch_visits_overview(scheduled_date=scheduled_date, postgres_uri=postgres_uri)
    with get_postgres_connection(postgres_uri) as conn:
        techs = conn.execute(
            "SELECT technician_id, name, specialty FROM technicians WHERE is_active = TRUE ORDER BY technician_id ASC"
        ).fetchall()

    lanes: list[dict] = []
    for t in techs:
        tech_id = int(t["technician_id"])
        slots: list[dict] = []
        for slot in standard_slots:
            assigned = next(
                (
                    v
                    for v in visits
                    if v["assigned_technician_id"] == tech_id and v["service_window"] == slot
                ),
                None,
            )
            slots.append(
                {
                    "time_slot": slot,
                    "occupied": assigned is not None,
                    "visit": assigned,
                }
            )
        lanes.append(
            {
                "technician_id": tech_id,
                "name": t["name"],
                "specialty": t["specialty"],
                "slots": slots,
            }
        )
    return lanes


def fetch_waiting_list(postgres_uri: Optional[str] = None) -> list[dict]:
    """Retrieve waiting-list entries joined with customer info ordered by priority."""
    with get_postgres_connection(postgres_uri) as conn:
        rows = conn.execute(
            """
            SELECT
                w.waitlist_id,
                w.customer_id,
                c.name AS customer_name,
                COALESCE(c.landmark, '') AS landmark,
                w.preferred_slot,
                w.priority,
                COALESCE(w.issue_description, '') AS issue_description,
                w.status
            FROM waiting_list w
            JOIN customers c ON c.customer_id = w.customer_id
            ORDER BY w.priority ASC, w.created_at ASC
            """
        ).fetchall()
        return [dict(r) for r in rows]


def fetch_dashboard_snapshot(
    scheduled_date: Optional[date | str] = None,
    postgres_uri: Optional[str] = None,
) -> dict:
    """Fetch visits, technician lanes, and waiting list over a single PostgreSQL connection."""
    standard_slots = ("09:00-11:00", "11:00-13:00", "14:00-16:00", "16:00-18:00")
    with get_postgres_connection(postgres_uri) as conn:
        where_clause = "WHERE v.scheduled_date = %s" if scheduled_date is not None else ""
        params = (scheduled_date,) if scheduled_date is not None else ()
        visit_rows = conn.execute(
            f"""
            SELECT
                v.visit_id,
                v.customer_id,
                c.name AS customer_name,
                c.phone AS customer_phone,
                v.appliance_type,
                COALESCE(v.issue_description, '') AS issue_description,
                COALESCE(c.landmark, '') AS landmark,
                COALESCE(fs.time_slot, v.requested_slot) AS service_window,
                v.scheduled_date::text AS scheduled_date,
                fs.technician_id AS assigned_technician_id,
                COALESCE(t.name, 'Unassigned') AS assigned_technician_name,
                v.status,
                v.is_from_waitlist,
                c.do_not_call
            FROM visits v
            JOIN customers c ON c.customer_id = v.customer_id
            LEFT JOIN final_schedule fs ON fs.visit_id = v.visit_id
            LEFT JOIN technicians t ON t.technician_id = fs.technician_id
            {where_clause}
            ORDER BY v.visit_id ASC
            """,
            params,
        ).fetchall()
        visits = [dict(r) for r in visit_rows]

        techs = conn.execute(
            "SELECT technician_id, name, specialty FROM technicians WHERE is_active = TRUE ORDER BY technician_id ASC"
        ).fetchall()

        wl_rows = conn.execute(
            """
            SELECT
                w.waitlist_id,
                w.customer_id,
                c.name AS customer_name,
                COALESCE(c.landmark, '') AS landmark,
                w.preferred_slot,
                w.priority,
                COALESCE(w.issue_description, '') AS issue_description,
                w.status
            FROM waiting_list w
            JOIN customers c ON c.customer_id = w.customer_id
            ORDER BY w.priority ASC, w.created_at ASC
            """
        ).fetchall()
        waiting_list = [dict(r) for r in wl_rows]

    lanes: list[dict] = []
    for t in techs:
        tech_id = int(t["technician_id"])
        slots: list[dict] = []
        for slot in standard_slots:
            assigned = next(
                (
                    v
                    for v in visits
                    if v["assigned_technician_id"] == tech_id and v["service_window"] == slot
                ),
                None,
            )
            slots.append(
                {
                    "time_slot": slot,
                    "occupied": assigned is not None,
                    "visit": assigned,
                }
            )
        lanes.append(
            {
                "technician_id": tech_id,
                "name": t["name"],
                "specialty": t["specialty"],
                "slots": slots,
            }
        )

    return {
        "visits": visits,
        "technicians": lanes,
        "waiting_list": waiting_list,
    }
