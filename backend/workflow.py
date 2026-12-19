"""Moving a claim through its states, and the rules that guard each move."""

import sqlite3
from datetime import UTC, datetime

from fastapi import HTTPException

from backend import store
from backend.models import Claim, DecisionIn, Step, StepIn


def now() -> str:
    """Return the current time as an ISO string."""
    return datetime.now(UTC).isoformat(timespec="seconds")


def start_claim(db: sqlite3.Connection, claim_id: str) -> Claim:
    """Move a waiting claim to in progress."""
    claim = store.get_claim(db, claim_id)
    if claim.status != "waiting":
        raise HTTPException(409, f"{claim_id} is {claim.status}, not waiting")
    with db:
        db.execute(
            "UPDATE claims SET status = 'in_progress' WHERE claim_id = ?", (claim_id,)
        )
    return store.get_claim(db, claim_id)


def add_step(db: sqlite3.Connection, claim_id: str, step: StepIn) -> Step:
    """Record one step of the agent's work on a claim."""
    store.get_claim(db, claim_id)
    with db:
        cursor = db.execute(
            "INSERT INTO steps (claim_id, kind, content, created_at) VALUES (?,?,?,?)",
            (claim_id, step.kind, step.content, now()),
        )
    row = db.execute("SELECT * FROM steps WHERE id = ?", (cursor.lastrowid,)).fetchone()
    return Step(**dict(row))


def list_steps(db: sqlite3.Connection, claim_id: str) -> list[Step]:
    """Return the steps recorded on a claim, oldest first."""
    store.get_claim(db, claim_id)
    rows = db.execute("SELECT * FROM steps WHERE claim_id = ? ORDER BY id", (claim_id,))
    return [Step(**dict(row)) for row in rows]


def record_decision(
    db: sqlite3.Connection, claim_id: str, decision: DecisionIn
) -> Claim:
    """Record the agent's decision, holding any payout over the limit for sign-off."""
    claim = store.get_claim(db, claim_id)
    if claim.status != "in_progress":
        raise HTTPException(409, f"{claim_id} is {claim.status}, not in progress")
    approved = decision.decision == "approve"
    if approved != (decision.payout > 0):
        raise HTTPException(
            422, "Only an approval has a payout, and it must be above zero"
        )
    status = "in_progress"
    if not approved:
        status = "decided"
    elif decision.payout > store.limit(db):
        status = "waiting_for_sign_off"
    with db:
        db.execute(
            "INSERT INTO decisions VALUES (?,?,?,?,?,?)",
            (
                claim_id,
                decision.decision,
                round(decision.payout, 2),
                decision.reasons,
                decision.policy_section,
                now(),
            ),
        )
        db.execute(
            "UPDATE claims SET status = ? WHERE claim_id = ?", (status, claim_id)
        )
    return store.get_claim(db, claim_id)


def pay(db: sqlite3.Connection, claim: Claim, signed_off_by: str | None) -> Claim:
    """Pay the approved payout and mark the claim decided."""
    with db:
        db.execute(
            "INSERT INTO payments VALUES (?,?,?,?)",
            (claim.claim_id, claim.payout, now(), signed_off_by),
        )
        db.execute(
            "UPDATE claims SET status = 'decided' WHERE claim_id = ?", (claim.claim_id,)
        )
    return store.get_claim(db, claim.claim_id)


def pay_claim(db: sqlite3.Connection, claim_id: str, amount: float) -> Claim:
    """Pay an approved claim, unless it is waiting for a handler's sign-off."""
    claim = store.get_claim(db, claim_id)
    if claim.decision != "approve":
        raise HTTPException(409, f"{claim_id} has no approved payout to pay")
    if claim.status == "waiting_for_sign_off":
        raise HTTPException(
            403, f"{claim_id} needs a handler's sign-off before payment"
        )
    if claim.payment:
        raise HTTPException(409, f"{claim_id} has already been paid")
    if round(amount, 2) != claim.payout:
        raise HTTPException(409, f"The approved payout is {claim.payout}, not {amount}")
    return pay(db, claim, None)


def sign_off_claim(db: sqlite3.Connection, claim_id: str, handler_id: str) -> Claim:
    """Let a handler sign off a payout over the limit, which releases the payment."""
    handler = store.record(db, "handler", handler_id)
    claim = store.get_claim(db, claim_id)
    if claim.status != "waiting_for_sign_off":
        raise HTTPException(
            409, f"{claim_id} is {claim.status}, not waiting for sign-off"
        )
    if not handler["can_approve_over_limit"]:
        raise HTTPException(
            403, f"{handler['name']} cannot sign off payouts over the limit"
        )
    return pay(db, claim, handler_id)
