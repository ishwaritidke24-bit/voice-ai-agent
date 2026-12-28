"""Deterministic mock data: 3 technicians, 10 initial visits, and 4 waiting-list customers."""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any

from src.db.postgres import init_postgres_schema, postgres_transaction


def get_tomorrow_date() -> date:
    """Return tomorrow's date for deterministic scheduling."""
    return date.today() + timedelta(days=1)


TECHNICIANS: list[dict[str, str]] = [
    {"name": "Rajesh Kumar", "specialty": "AC & Cooling"},
    {"name": "Suresh Patel", "specialty": "Washing Machine & Laundry"},
    {"name": "Vikram Singh", "specialty": "Refrigerator & Kitchen Appliances"},
]

# 14 total customers: 10 with booked visits for tomorrow + 4 on the waiting list
CUSTOMERS: list[dict[str, Any]] = [
    {"name": "Aarav Sharma", "phone": "+919800000001", "address": "12 MG Road, Sector 14", "landmark": "Near Metro Gate 2"},
    {"name": "Priya Verma", "phone": "+919800000002", "address": "45 Park Street, Block B", "landmark": "Opposite City Mall"},
    {"name": "Rohan Mehta", "phone": "+919800000003", "address": "78 Civil Lines", "landmark": "Behind Central Bank"},
    {"name": "Neha Gupta", "phone": "+919800000004", "address": "23 Shastri Nagar", "landmark": "Near Apollo Pharmacy"},
    {"name": "Karan Joshi", "phone": "+919800000005", "address": "90 Indiranagar", "landmark": "Next to Water Tank"},
    {"name": "Ananya Iyer", "phone": "+919800000006", "address": "56 Koramangala 4th Block", "landmark": "Near Sony Signal"},
    {"name": "Deepak Nair", "phone": "+919800000007", "address": "34 HSR Layout", "landmark": "Opposite BDA Complex"},
    {"name": "Sunita Rao", "phone": "+919800000008", "address": "19 Jayanagar 3rd Block", "landmark": "Near Cool Joint"},
    {"name": "Amit Kulkarni", "phone": "+919800000009", "address": "88 Baner Road", "landmark": "Near Balewadi High Street"},
    {"name": "Pooja Desai", "phone": "+919800000010", "address": "61 Koregaon Park", "landmark": "Lane 5 Corner"},
    # Waiting list customers (11..14)
    {"name": "Manish Tiwari", "phone": "+919800000011", "address": "102 Vasant Kunj", "landmark": "Near Fortis Hospital"},
    {"name": "Kavita Reddy", "phone": "+919800000012", "address": "14 Jubilee Hills", "landmark": "Road No 36"},
    {"name": "Sandeep Yadav", "phone": "+919800000013", "address": "27 Gomti Nagar", "landmark": "Near Sahara Mall"},
    {"name": "Meera Pillai", "phone": "+919800000014", "address": "71 Anna Nagar", "landmark": "Near Roundtana"},
]

# 10 initial visits designed to demonstrate:
# - 09:00-11:00: ALL 3 technicians occupied (full slot scenario)
# - 11:00-13:00: ALL 3 technicians occupied (cancellation/contradiction frees slot for backfill)
# - 14:00-16:00: 2 technicians occupied, 1 free
# - 16:00-18:00: 2 technicians occupied, 1 free
INITIAL_VISITS: list[dict[str, Any]] = [
    {"customer_idx": 0, "appliance_type": "Split AC", "issue_description": "Low cooling", "slot": "09:00-11:00", "tech_idx": 0},
    {"customer_idx": 1, "appliance_type": "Washing Machine", "issue_description": "Spin cycle noise", "slot": "09:00-11:00", "tech_idx": 1},
    {"customer_idx": 2, "appliance_type": "Refrigerator", "issue_description": "Freezer not cooling", "slot": "09:00-11:00", "tech_idx": 2},
    {"customer_idx": 3, "appliance_type": "Window AC", "issue_description": "Water leakage", "slot": "11:00-13:00", "tech_idx": 0},
    {"customer_idx": 4, "appliance_type": "Washing Machine", "issue_description": "Drainage blocked", "slot": "11:00-13:00", "tech_idx": 1},
    {"customer_idx": 5, "appliance_type": "Microwave", "issue_description": "Not heating", "slot": "11:00-13:00", "tech_idx": 2},
    {"customer_idx": 6, "appliance_type": "Split AC", "issue_description": "Gas refill check", "slot": "14:00-16:00", "tech_idx": 0},
    {"customer_idx": 7, "appliance_type": "Washing Machine", "issue_description": "Door lock stuck", "slot": "14:00-16:00", "tech_idx": 1},
    {"customer_idx": 8, "appliance_type": "Refrigerator", "issue_description": "Thermostat issue", "slot": "16:00-18:00", "tech_idx": 2},
    {"customer_idx": 9, "appliance_type": "Dishwasher", "issue_description": "Error code E4", "slot": "16:00-18:00", "tech_idx": 1},
]

# 4 waiting-list customers with specific and flexible ('ANY') preferences
WAITING_LIST_ENTRIES: list[dict[str, Any]] = [
    {"customer_idx": 10, "appliance_type": "Split AC", "issue_description": "Compressor trip", "preferred_slot": "11:00-13:00", "priority": 1},
    {"customer_idx": 11, "appliance_type": "Washing Machine", "issue_description": "Vibration issue", "preferred_slot": "ANY", "priority": 2},
    {"customer_idx": 12, "appliance_type": "Refrigerator", "issue_description": "Ice buildup", "preferred_slot": "09:00-11:00", "priority": 3},
    {"customer_idx": 13, "appliance_type": "Microwave", "issue_description": "Turntable stuck", "preferred_slot": "ANY", "priority": 4},
]


def reset_and_seed_database(postgres_uri: str | None = None) -> dict[str, int]:
    """Initialize schema, clear existing rows, and insert deterministic seed data."""
    init_postgres_schema(postgres_uri)
    tomorrow = get_tomorrow_date()

    with postgres_transaction(postgres_uri) as conn:
        conn.execute(
            "TRUNCATE TABLE final_schedule, call_responses, waiting_list, visits, technicians, customers "
            "RESTART IDENTITY CASCADE"
        )

        tech_ids: list[int] = []
        for tech in TECHNICIANS:
            row = conn.execute(
                "INSERT INTO technicians (name, specialty) VALUES (%s, %s) RETURNING technician_id",
                (tech["name"], tech["specialty"]),
            ).fetchone()
            tech_ids.append(int(row["technician_id"]))

        cust_ids: list[int] = []
        for cust in CUSTOMERS:
            row = conn.execute(
                "INSERT INTO customers (name, phone, address, landmark) VALUES (%s, %s, %s, %s) "
                "RETURNING customer_id",
                (cust["name"], cust["phone"], cust["address"], cust["landmark"]),
            ).fetchone()
            cust_ids.append(int(row["customer_id"]))

        for visit in INITIAL_VISITS:
            v_row = conn.execute(
                """
                INSERT INTO visits (customer_id, appliance_type, issue_description, scheduled_date, requested_slot, status)
                VALUES (%s, %s, %s, %s, %s, 'PENDING')
                RETURNING visit_id
                """,
                (
                    cust_ids[visit["customer_idx"]],
                    visit["appliance_type"],
                    visit["issue_description"],
                    tomorrow,
                    visit["slot"],
                ),
            ).fetchone()
            conn.execute(
                """
                INSERT INTO final_schedule (visit_id, technician_id, scheduled_date, time_slot)
                VALUES (%s, %s, %s, %s)
                """,
                (int(v_row["visit_id"]), tech_ids[visit["tech_idx"]], tomorrow, visit["slot"]),
            )

        for wl in WAITING_LIST_ENTRIES:
            conn.execute(
                """
                INSERT INTO waiting_list (customer_id, appliance_type, issue_description, preferred_slot, priority)
                VALUES (%s, %s, %s, %s, %s)
                """,
                (
                    cust_ids[wl["customer_idx"]],
                    wl["appliance_type"],
                    wl["issue_description"],
                    wl["preferred_slot"],
                    wl["priority"],
                ),
            )

    return {
        "technicians": len(TECHNICIANS),
        "customers": len(CUSTOMERS),
        "visits": len(INITIAL_VISITS),
        "waiting_list": len(WAITING_LIST_ENTRIES),
    }


def seed_if_empty(postgres_uri: str | None = None) -> dict[str, Any]:
    """Initialize schema and seed mock data ONLY if tables are empty (safe for live DB)."""
    init_postgres_schema(postgres_uri)
    with postgres_transaction(postgres_uri) as conn:
        row = conn.execute("SELECT COUNT(*) AS cnt FROM visits").fetchone()
        existing_count = int(row["cnt"]) if row else 0
    if existing_count > 0:
        return {"seeded": False, "existing_visits": existing_count}
    counts = reset_and_seed_database(postgres_uri)
    return {"seeded": True, **counts}
