"""Reading claims and their records from the database."""

import json
import sqlite3

from fastapi import HTTPException

from backend.db import DATA
from backend.models import (
    Claim,
    ClaimSummary,
    Customer,
    Handler,
    Payment,
    Policy,
)

SUMMARY_SQL = """
SELECT c.*, d.decision, d.payout, d.reasons, d.policy_section
FROM claims c LEFT JOIN decisions d USING (claim_id)
"""


def record(db: sqlite3.Connection, kind: str, id_: str) -> dict:
    """Return one stored record, or raise 404."""
    row = db.execute(
        "SELECT body FROM records WHERE kind = ? AND id = ?", (kind, id_)
    ).fetchone()
    if row is None:
        raise HTTPException(404, f"No {kind.replace('_', ' ')} {id_}")
    return json.loads(row["body"])


def limit(db: sqlite3.Connection) -> float:
    """Return the payout above which a handler must sign off."""
    row = db.execute(
        "SELECT value FROM settings WHERE key = 'payout_approval_limit'"
    ).fetchone()
    return float(row["value"])


def list_claims(db: sqlite3.Connection) -> list[ClaimSummary]:
    """Return every claim in queue order."""
    rows = db.execute(SUMMARY_SQL + " ORDER BY position").fetchall()
    return [ClaimSummary(**dict(row)) for row in rows]


def get_claim(db: sqlite3.Connection, claim_id: str) -> Claim:
    """Return one claim in full, or raise 404."""
    row = db.execute(SUMMARY_SQL + " WHERE claim_id = ?", (claim_id,)).fetchone()
    if row is None:
        raise HTTPException(404, f"No claim {claim_id}")
    payment = db.execute(
        "SELECT * FROM payments WHERE claim_id = ?", (claim_id,)
    ).fetchone()
    return Claim(
        **{
            **dict(row),
            "items": json.loads(row["items"]),
            "documents": json.loads(row["documents"]),
            "payment": Payment(**payment) if payment else None,
        }
    )


def get_policy(db: sqlite3.Connection, policy_id: str) -> Policy:
    """Return a policy with its plan's limits and its add-ons."""
    policy = record(db, "policy", policy_id)
    applies = db.execute(
        "SELECT value FROM settings WHERE key = 'deductible_applies_to'"
    ).fetchone()
    return Policy(
        **{
            **policy,
            "plan": record(db, "plan", policy["plan"]),
            "add_ons": [record(db, "add_on", a) for a in policy["add_ons"]],
            "deductible_applies_to": json.loads(applies["value"]),
        }
    )


def get_customer(db: sqlite3.Connection, customer_id: str) -> Customer:
    """Return a customer's name and claim history, without contact details."""
    return Customer(**record(db, "customer", customer_id))


def list_handlers(db: sqlite3.Connection) -> list[Handler]:
    """Return the claims handlers."""
    rows = db.execute("SELECT body FROM records WHERE kind = 'handler'").fetchall()
    return [Handler(**json.loads(row["body"])) for row in rows]


def policy_wording() -> str:
    """Return the policy wording."""
    return (DATA / "policy_wording.md").read_text()
