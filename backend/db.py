"""SQLite storage, seeded from the business data in data/."""

import json
import os
import sqlite3
import threading
from pathlib import Path
from typing import Any

DATA = Path(__file__).resolve().parent.parent / "data"

SCHEMA = """
CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS records (
    kind TEXT NOT NULL, id TEXT NOT NULL, body TEXT NOT NULL, PRIMARY KEY (kind, id)
);
CREATE TABLE IF NOT EXISTS claims (
    claim_id TEXT PRIMARY KEY, position INTEGER NOT NULL, policy_id TEXT NOT NULL,
    customer_id TEXT NOT NULL, claim_type TEXT NOT NULL, submitted_on TEXT NOT NULL,
    incident_date TEXT NOT NULL, incident_location TEXT NOT NULL, summary TEXT NOT NULL,
    story TEXT NOT NULL, items TEXT NOT NULL, documents TEXT NOT NULL,
    amount_claimed REAL NOT NULL, status TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS decisions (
    claim_id TEXT PRIMARY KEY, decision TEXT NOT NULL, payout REAL NOT NULL,
    reasons TEXT NOT NULL, policy_section TEXT NOT NULL, decided_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS payments (
    claim_id TEXT PRIMARY KEY, amount REAL NOT NULL, paid_at TEXT NOT NULL,
    signed_off_by TEXT
);
CREATE TABLE IF NOT EXISTS steps (
    id INTEGER PRIMARY KEY AUTOINCREMENT, claim_id TEXT NOT NULL, kind TEXT NOT NULL,
    content TEXT NOT NULL, created_at TEXT NOT NULL
);
"""


ready: set[str] = set()
lock = threading.Lock()


def connect() -> sqlite3.Connection:
    """Open the database named by UNDERCOVER_DB, creating and seeding it once."""
    path = os.getenv("UNDERCOVER_DB", "undercover.db")
    conn = sqlite3.connect(path, timeout=30, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    with lock:
        if path not in ready:
            conn.execute("PRAGMA journal_mode = WAL")
            conn.executescript(SCHEMA)
            if conn.execute("SELECT COUNT(*) FROM claims").fetchone()[0] == 0:
                seed(conn)
            ready.add(path)
    return conn


def load(name: str) -> Any:
    """Read one JSON file from data/."""
    return json.loads((DATA / name).read_text())


def seed(conn: sqlite3.Connection) -> None:
    """Fill an empty database from the files in data/."""
    plans = load("plans.json")
    company = load("company.json")
    with conn:
        conn.execute(
            "INSERT INTO settings VALUES ('payout_approval_limit', ?)",
            (str(company["payout_approval_limit"]),),
        )
        conn.execute(
            "INSERT INTO settings VALUES ('deductible_applies_to', ?)",
            (json.dumps(plans["deductible_applies_to"]),),
        )
        records = [("plan", p["plan"], p) for p in plans["plans"]] + [
            ("add_on", a["add_on"], a) for a in plans["add_ons"]
        ]
        for name, kind, key in [
            ("policies.json", "policy", "policy_id"),
            ("customers.json", "customer", "customer_id"),
            ("handlers.json", "handler", "handler_id"),
        ]:
            records += [(kind, r[key], r) for r in load(name)]
        conn.executemany(
            "INSERT INTO records VALUES (?, ?, ?)",
            [(kind, id_, json.dumps(body)) for kind, id_, body in records],
        )
        for position, c in enumerate(load("claims.json")):
            conn.execute(
                "INSERT INTO claims VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (
                    c["claim_id"], position, c["policy_id"], c["customer_id"],
                    c["claim_type"], c["submitted_on"], c["incident_date"],
                    c["incident_location"], c["summary"], c["story"],
                    json.dumps(c["items"]), json.dumps(c["documents"]),
                    c["amount_claimed"], "waiting",
                ),
            )  # fmt: skip
