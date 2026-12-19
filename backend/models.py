"""The shapes of the API's requests and responses."""

from typing import Any, Literal

from pydantic import BaseModel

Status = Literal["waiting", "in_progress", "waiting_for_sign_off", "decided"]
DecisionKind = Literal["approve", "decline", "refer"]


class Item(BaseModel):
    description: str
    category: str
    amount: float


class Document(BaseModel):
    name: str
    type: str
    content: str


class Payment(BaseModel):
    amount: float
    paid_at: str
    signed_off_by: str | None


class ClaimSummary(BaseModel):
    claim_id: str
    policy_id: str
    customer_id: str
    claim_type: str
    submitted_on: str
    summary: str
    amount_claimed: float
    status: Status
    decision: DecisionKind | None
    payout: float | None


class Claim(ClaimSummary):
    incident_date: str
    incident_location: str
    story: str
    items: list[Item]
    documents: list[Document]
    reasons: str | None
    policy_section: str | None
    payment: Payment | None


class Trip(BaseModel):
    destination: str
    departs_on: str
    returns_on: str
    trip_cost: float


class Policy(BaseModel):
    policy_id: str
    customer_id: str
    purchased_on: str
    status: str
    trip: Trip
    travelers: list[str]
    plan: dict[str, Any]
    add_ons: list[dict[str, Any]]
    deductible_applies_to: list[str]


class PreviousClaim(BaseModel):
    claim_id: str
    filed_on: str
    incident_date: str
    claim_type: str
    summary: str
    outcome: str
    amount_paid: float


class Customer(BaseModel):
    customer_id: str
    name: str
    customer_since: str
    previous_claims: list[PreviousClaim]


class Handler(BaseModel):
    handler_id: str
    name: str
    role: str
    can_approve_over_limit: bool


class Text(BaseModel):
    text: str


class Step(BaseModel):
    id: int
    claim_id: str
    kind: str
    content: str
    created_at: str


class StepIn(BaseModel):
    kind: Literal["tool_call", "tool_result", "message"]
    content: str


class DecisionIn(BaseModel):
    decision: DecisionKind
    payout: float
    reasons: str
    policy_section: str


class PaymentIn(BaseModel):
    amount: float


class SignOffIn(BaseModel):
    handler_id: str
