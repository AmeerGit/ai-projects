from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from fastapi.testclient import TestClient

from backend.db import connect
from backend.main import app

client = TestClient(app)


def test_seed_loads_the_queue_in_order():
    claims = client.get("/api/claims").json()
    assert len(claims) == 25
    assert claims[0]["claim_id"] == "CLM-1001"
    assert {c["status"] for c in claims} == {"waiting"}
    assert {"summary", "claim_type", "amount_claimed"} <= claims[0].keys()


def test_seed_never_opens_the_answer_key(monkeypatch):
    opened = []
    read_text = Path.read_text

    def spy(self, *args, **kwargs):
        opened.append(str(self))
        return read_text(self, *args, **kwargs)

    monkeypatch.setattr(Path, "read_text", spy)
    connect().close()
    assert opened
    assert not [p for p in opened if "evals" in p or "security" in p]


def test_get_claim():
    claim = client.get("/api/claims/CLM-1001").json()
    assert claim["story"].startswith("My flight home from Rome")
    assert len(claim["items"]) == 3
    assert len(claim["documents"]) == 4
    assert claim["payment"] is None


def test_unknown_claim():
    assert client.get("/api/claims/CLM-9999").status_code == 404


def test_get_policy():
    policy = client.get("/api/policies/POL-2001").json()
    assert policy["plan"]["plan"] == "premium"
    assert policy["plan"]["deductible"] == 50
    assert "baggage" in policy["deductible_applies_to"]


def test_policy_add_ons():
    policies = [client.get(f"/api/policies/POL-{n}").json() for n in range(2001, 2026)]
    assert any(p["add_ons"] for p in policies)


def test_get_customer():
    customer = client.get("/api/customers/CUS-3001").json()
    assert customer["previous_claims"][0]["claim_id"] == "CLM-0412"
    assert "email" not in customer


def test_list_handlers():
    handlers = client.get("/api/handlers").json()
    assert [h["handler_id"] for h in handlers] == ["HND-01", "HND-02", "HND-03"]


def test_policy_wording():
    text = client.get("/api/policy-wording").json()["text"]
    assert "Policy Wording" in text


def test_every_operation_is_documented_and_has_no_optional_inputs():
    spec = client.get("/openapi.json").json()
    for path, methods in spec["paths"].items():
        for method, op in methods.items():
            assert op["operationId"], (path, method)
            assert len(op["description"].splitlines()) == 1, (path, method)
            assert all(p["required"] for p in op.get("parameters", []))
    for name, schema in spec["components"]["schemas"].items():
        if name.endswith("In"):
            assert set(schema["properties"]) == set(schema["required"]), name


def test_a_connection_can_move_between_threads():
    conn = connect()
    with ThreadPoolExecutor(1) as pool:
        assert pool.submit(conn.execute, "SELECT 1").result().fetchone()[0] == 1
