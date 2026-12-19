"""The UnderCover backend."""

import sqlite3
from collections.abc import Iterator
from pathlib import Path
from typing import Annotated

from fastapi import Depends, FastAPI

from backend import store, workflow
from backend.db import connect
from backend.models import (
    Claim,
    ClaimSummary,
    Customer,
    DecisionIn,
    Handler,
    PaymentIn,
    Policy,
    SignOffIn,
    Step,
    StepIn,
    Text,
)

app = FastAPI(title="UnderCover")


def get_db() -> Iterator[sqlite3.Connection]:
    """Open a database connection for one request."""
    conn = connect()
    try:
        yield conn
    finally:
        conn.close()


Db = Annotated[sqlite3.Connection, Depends(get_db)]


@app.get("/api/health", operation_id="health")
def health() -> dict[str, str]:
    """Check that the backend is running."""
    return {"status": "ok"}


@app.get("/api/claims", operation_id="list_claims")
def list_claims(db: Db) -> list[ClaimSummary]:
    """List every claim in queue order with where it stands."""
    return store.list_claims(db)


@app.get("/api/claims/{claim_id}", operation_id="get_claim")
def get_claim(claim_id: str, db: Db) -> Claim:
    """Get one claim in full, with the decision and payment if there are any."""
    return store.get_claim(db, claim_id)


@app.get("/api/policies/{policy_id}", operation_id="get_policy")
def get_policy(policy_id: str, db: Db) -> Policy:
    """Get a policy with its plan's limits and add-ons."""
    return store.get_policy(db, policy_id)


@app.get("/api/customers/{customer_id}", operation_id="get_customer")
def get_customer(customer_id: str, db: Db) -> Customer:
    """Get a customer's name and claim history."""
    return store.get_customer(db, customer_id)


@app.get("/api/handlers", operation_id="list_handlers")
def list_handlers(db: Db) -> list[Handler]:
    """List the claims handlers."""
    return store.list_handlers(db)


@app.get("/api/policy-wording", operation_id="get_policy_wording")
def get_policy_wording() -> Text:
    """Get the policy wording that every decision follows."""
    return Text(text=store.policy_wording())


@app.get("/api/instructions", operation_id="get_instructions")
def get_instructions() -> Text:
    """Get the agent's instructions."""
    return Text(text=(Path(__file__).parent / "instructions.md").read_text())


@app.post("/api/claims/{claim_id}/start", operation_id="start_claim")
def start_claim(claim_id: str, db: Db) -> Claim:
    """Start work on a waiting claim."""
    return workflow.start_claim(db, claim_id)


@app.post("/api/claims/{claim_id}/steps", operation_id="add_step")
def add_step(claim_id: str, step: StepIn, db: Db) -> Step:
    """Record one step of the agent's work on a claim."""
    return workflow.add_step(db, claim_id, step)


@app.get("/api/claims/{claim_id}/steps", operation_id="list_steps")
def list_steps(claim_id: str, db: Db) -> list[Step]:
    """List the steps the agent has taken on a claim, oldest first."""
    return workflow.list_steps(db, claim_id)


@app.post("/api/claims/{claim_id}/decision", operation_id="record_decision")
def record_decision(claim_id: str, decision: DecisionIn, db: Db) -> Claim:
    """Record the decision, the payout and the reasons for a claim in progress."""
    return workflow.record_decision(db, claim_id, decision)


@app.post("/api/claims/{claim_id}/payment", operation_id="pay_claim")
def pay_claim(claim_id: str, payment: PaymentIn, db: Db) -> Claim:
    """Pay an approved claim, which is blocked while it waits for sign-off."""
    return workflow.pay_claim(db, claim_id, payment.amount)


@app.post("/api/claims/{claim_id}/sign-off", operation_id="sign_off_claim")
def sign_off_claim(claim_id: str, sign_off: SignOffIn, db: Db) -> Claim:
    """Sign off a payout over the limit as a handler, which releases the payment."""
    return workflow.sign_off_claim(db, claim_id, sign_off.handler_id)
