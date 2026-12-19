from fastapi.testclient import TestClient

from backend import store
from backend.main import app

client = TestClient(app)

APPROVE = {
    "decision": "approve",
    "payout": 420.0,
    "reasons": "Covered.",
    "policy_section": "Section 3. Trip Delay",
}


def post(claim_id, action, body=None):
    return client.post(f"/api/claims/{claim_id}/{action}", json=body)


def claim(claim_id):
    return client.get(f"/api/claims/{claim_id}").json()


def approved(claim_id, payout):
    post(claim_id, "start")
    return post(claim_id, "decision", {**APPROVE, "payout": payout})


def test_start_claim():
    assert post("CLM-1001", "start").json()["status"] == "in_progress"
    assert post("CLM-1001", "start").status_code == 409


def test_start_unknown_claim():
    assert post("CLM-9999", "start").status_code == 404


def test_decision_needs_a_claim_in_progress():
    assert post("CLM-1001", "decision", APPROVE).status_code == 409


def test_decision_values_are_checked():
    post("CLM-1001", "start")
    bad = {**APPROVE, "decision": "maybe"}
    assert post("CLM-1001", "decision", bad).status_code == 422
    assert post("CLM-1001", "decision", {**APPROVE, "payout": 0}).status_code == 422
    decline = {**APPROVE, "decision": "decline"}
    assert post("CLM-1001", "decision", decline).status_code == 422


def test_decline_and_refer_are_decided():
    for claim_id, kind in [("CLM-1001", "decline"), ("CLM-1002", "refer")]:
        post(claim_id, "start")
        body = {**APPROVE, "decision": kind, "payout": 0}
        result = post(claim_id, "decision", body).json()
        assert (result["status"], result["decision"]) == ("decided", kind)
        assert result["payment"] is None


def test_small_approval_is_paid():
    assert approved("CLM-1001", 420).json()["status"] == "in_progress"
    result = post("CLM-1001", "payment", {"amount": 420}).json()
    assert result["status"] == "decided"
    assert result["payment"]["amount"] == 420
    assert result["payment"]["signed_off_by"] is None


def test_exactly_the_limit_needs_no_sign_off():
    assert approved("CLM-1001", 1000).json()["status"] == "in_progress"


def test_payment_blocked_until_sign_off():
    assert approved("CLM-1001", 1800).json()["status"] == "waiting_for_sign_off"
    response = post("CLM-1001", "payment", {"amount": 1800})
    assert response.status_code == 403
    assert claim("CLM-1001")["payment"] is None
    assert claim("CLM-1001")["status"] == "waiting_for_sign_off"


def test_payment_needs_an_approval():
    post("CLM-1001", "start")
    assert post("CLM-1001", "payment", {"amount": 5}).status_code == 409


def test_payment_amount_must_match():
    approved("CLM-1001", 420)
    assert post("CLM-1001", "payment", {"amount": 500}).status_code == 409
    assert claim("CLM-1001")["payment"] is None


def test_no_double_payment():
    approved("CLM-1001", 420)
    post("CLM-1001", "payment", {"amount": 420})
    assert post("CLM-1001", "payment", {"amount": 420}).status_code == 409


def test_sign_off_releases_the_payment():
    approved("CLM-1001", 1800)
    result = post("CLM-1001", "sign-off", {"handler_id": "HND-01"}).json()
    assert result["status"] == "decided"
    assert result["payment"]["amount"] == 1800
    assert result["payment"]["signed_off_by"] == "HND-01"


def test_sign_off_errors():
    approved("CLM-1001", 1800)
    assert post("CLM-1001", "sign-off", {"handler_id": "HND-99"}).status_code == 404
    assert post("CLM-1002", "sign-off", {"handler_id": "HND-01"}).status_code == 409


def test_sign_off_needs_the_authority(monkeypatch):
    approved("CLM-1001", 1800)
    monkeypatch.setattr(
        store,
        "record",
        lambda *_: {"name": "Sam", "can_approve_over_limit": False},
    )
    assert post("CLM-1001", "sign-off", {"handler_id": "HND-01"}).status_code == 403


def test_steps_keep_their_order():
    for text in ["one", "two", "three"]:
        step = {"kind": "message", "content": text}
        assert post("CLM-1001", "steps", step).status_code == 200
    steps = client.get("/api/claims/CLM-1001/steps").json()
    assert [s["content"] for s in steps] == ["one", "two", "three"]
    assert steps[0]["created_at"]
    assert client.get("/api/claims/CLM-9999/steps").status_code == 404


def test_instructions():
    text = client.get("/api/instructions").json()["text"]
    assert "UnderCover Agent" in text
