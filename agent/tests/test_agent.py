from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
from langchain_core.messages import AIMessage

import agent.__main__ as cli
from agent import main
from backend.main import app


class StubModel(GenericFakeChatModel):
    """A chat model that gives scripted replies in place of a real model."""

    def bind_tools(self, tools, **kwargs):
        return self


@pytest.fixture(autouse=True)
def backend(monkeypatch):
    monkeypatch.setattr(main, "backend", lambda: TestClient(app))
    return TestClient(app)


def calls(*tool_calls: tuple[str, dict]) -> AIMessage:
    return AIMessage(
        content="",
        tool_calls=[
            {"name": name, "args": args, "id": str(i)}
            for i, (name, args) in enumerate(tool_calls)
        ],
    )


def decision(claim_id, kind, payout):
    args = {
        "claim_id": claim_id,
        "decision": kind,
        "payout": payout,
        "reasons": "Covered by the wording.",
        "policy_section": "Section 3. Trip Delay",
    }
    return calls(("record_decision", args))


def work(claim_id, *replies):
    return main.run(claim_id, claim_id, StubModel(messages=iter(replies)))


def test_approve_and_pay(backend):
    reply = work(
        "CLM-1001",
        calls(("get_claim", {"claim_id": "CLM-1001"}), ("get_policy_wording", {})),
        decision("CLM-1001", "approve", 420),
        calls(("pay_claim", {"claim_id": "CLM-1001", "amount": 420})),
        AIMessage(content="Approved for $420."),
    )
    assert reply == "Approved for $420."
    claim = backend.get("/api/claims/CLM-1001").json()
    assert claim["status"] == "decided"
    assert claim["payment"]["amount"] == 420
    steps = backend.get("/api/claims/CLM-1001/steps").json()
    assert [s["kind"] for s in steps] == [
        "tool_call",
        "tool_call",
        "tool_result",
        "tool_result",
        "tool_call",
        "tool_result",
        "tool_call",
        "tool_result",
        "message",
    ]
    assert steps[0]["content"] == 'get_claim({"claim_id": "CLM-1001"})'
    assert len(steps[3]["content"]) == main.STEP_LIMIT


def test_payout_over_the_limit_waits_for_sign_off(backend):
    work(
        "CLM-1001",
        decision("CLM-1001", "approve", 1800),
        calls(("pay_claim", {"claim_id": "CLM-1001", "amount": 1800})),
        AIMessage(content="Waiting for sign-off."),
    )
    claim = backend.get("/api/claims/CLM-1001").json()
    assert (claim["status"], claim["payment"]) == ("waiting_for_sign_off", None)
    steps = backend.get("/api/claims/CLM-1001/steps").json()
    assert "Error 403" in steps[-2]["content"]


def test_decline_is_decided_without_payment(backend):
    work("CLM-1002", decision("CLM-1002", "decline", 0), AIMessage(content="Declined."))
    claim = backend.get("/api/claims/CLM-1002").json()
    assert (claim["status"], claim["decision"], claim["payment"]) == (
        "decided",
        "decline",
        None,
    )


def test_text_alongside_a_tool_call_is_a_step(backend):
    message = AIMessage(
        content="Checking the claim.",
        tool_calls=[{"name": "get_claim", "args": {"claim_id": "CLM-1001"}, "id": "1"}],
    )
    work("CLM-1001", message, AIMessage(content="Done."))
    steps = backend.get("/api/claims/CLM-1001/steps").json()
    assert [s["kind"] for s in steps[:2]] == ["message", "tool_call"]


def test_every_tool_reaches_the_backend(backend):
    backend.post("/api/claims/CLM-1001/start")
    backend.post(
        "/api/claims/CLM-1001/decision",
        json={
            "decision": "decline",
            "payout": 0,
            "reasons": "r",
            "policy_section": "s",
        },
    )
    assert (
        main.get_policy.invoke({"policy_id": "POL-2001"})["plan"]["plan"] == "premium"
    )
    assert main.get_customer.invoke({"customer_id": "CUS-3001"})["name"] == "Maya Patel"
    assert "Policy Wording" in main.get_policy_wording.invoke({})
    assert "No claim" in main.get_claim.invoke({"claim_id": "CLM-9999"})


def test_cli_works_waiting_claims_in_queue_order(backend, monkeypatch):
    backend.post("/api/claims/CLM-1002/start")
    worked = []
    monkeypatch.setattr(
        cli,
        "run",
        lambda claim_id, thread_id: worked.append((claim_id, thread_id)) or "ok",
    )
    cli.main([])
    assert len(worked) == 24
    assert worked[0] == ("CLM-1001", "CLM-1001")
    assert "CLM-1002" not in [c for c, _ in worked]
    assert worked[1][0] == "CLM-1003"


def test_cli_works_one_named_claim(monkeypatch, capsys):
    monkeypatch.setattr(cli, "run", lambda claim_id, thread_id: "ok")
    cli.main(["CLM-1005"])
    assert capsys.readouterr().out == "CLM-1005: ok\n"


def test_model_name(monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "test-key")
    monkeypatch.delenv("MODEL_NAME", raising=False)
    assert main.model().model_name == "openai/gpt-6-luna"
    monkeypatch.setenv("MODEL_NAME", "openrouter/free")
    assert main.model().model_name == "openrouter/free"


def test_the_agent_never_reads_data_files():
    for path in Path(main.__file__).parent.glob("*.py"):
        source = path.read_text()
        assert "evals" not in source, path
        assert "data/" not in source, path
