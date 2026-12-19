import {
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
} from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { App } from "./App";
import { claim, policy, stubFetch, summary } from "./fixtures";

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  window.location.hash = "";
});

it("shows the queue with each claim's state", async () => {
  stubFetch({
    "/api/claims": [
      summary,
      {
        ...summary,
        claim_id: "CLM-1002",
        status: "waiting_for_sign_off",
        decision: "approve",
        payout: 1800,
      },
    ],
  });
  render(<App />);
  expect(await screen.findByText("CLM-1001")).toBeDefined();
  expect(screen.getByText("Waiting")).toBeDefined();
  expect(screen.getByText("Waiting for sign-off")).toBeDefined();
  expect(screen.getByText("$1,800.00")).toBeDefined();
  expect(screen.getByText("Approved")).toBeDefined();
});

it("says when the queue cannot be loaded", async () => {
  stubFetch({});
  render(<App />);
  expect(
    await screen.findByText("The queue could not be loaded."),
  ).toBeDefined();
});

it("shows a claim in full", async () => {
  window.location.hash = "#/claims/CLM-1001";
  stubFetch({
    "/api/claims/CLM-1001": claim,
    "/api/policies/POL-2001": policy,
  });
  render(<App />);
  expect(await screen.findByText("My flight was canceled.")).toBeDefined();
  expect(screen.getByText("No decision yet.")).toBeDefined();
  expect(screen.getByText("Hotel receipt")).toBeDefined();
  expect(await screen.findByText(/UnderCover Premium/)).toBeDefined();
});

it("shows a decision, its reasons and the payment", async () => {
  window.location.hash = "#/claims/CLM-1001";
  stubFetch({
    "/api/claims/CLM-1001": {
      ...claim,
      status: "decided",
      decision: "approve",
      payout: 420,
      reasons: "The delay is covered.",
      policy_section: "Section 3. Trip Delay",
      payment: {
        amount: 420,
        paid_at: "2026-07-01T10:00:00+00:00",
        signed_off_by: "HND-01",
      },
    },
    "/api/policies/POL-2001": policy,
  });
  render(<App />);
  expect(await screen.findByText("The delay is covered.")).toBeDefined();
  expect(screen.getByText("Section 3. Trip Delay")).toBeDefined();
  expect(screen.getAllByText("$420.00").length).toBeGreaterThan(0);
  expect(screen.getByText(/signed off by HND-01/)).toBeDefined();
});

it("says when a claim is not found", async () => {
  window.location.hash = "#/claims/CLM-9999";
  stubFetch({});
  render(<App />);
  expect(
    await screen.findByText("Claim CLM-9999 was not found."),
  ).toBeDefined();
});

it("shows the agent's steps", async () => {
  window.location.hash = "#/claims/CLM-1001";
  stubFetch({
    "/api/claims/CLM-1001": claim,
    "/api/policies/POL-2001": policy,
    "/api/claims/CLM-1001/steps": [
      { id: 1, kind: "tool_call", content: "get_claim()", created_at: "t" },
      { id: 2, kind: "message", content: "All done.", created_at: "t" },
    ],
  });
  render(<App />);
  expect(await screen.findByText("get_claim()")).toBeDefined();
  expect(screen.getByText("All done.")).toBeDefined();
});

it("lets a handler sign off a payout waiting for sign-off", async () => {
  window.location.hash = "#/claims/CLM-1001";
  const fetchMock = stubFetch({
    "/api/claims/CLM-1001": {
      ...claim,
      status: "waiting_for_sign_off",
      decision: "approve",
      payout: 1800,
    },
    "/api/policies/POL-2001": policy,
    "/api/claims/CLM-1001/steps": [],
    "/api/handlers": [
      {
        handler_id: "HND-01",
        name: "Dana Whitfield",
        role: "Senior",
        can_approve_over_limit: true,
      },
      {
        handler_id: "HND-02",
        name: "Sam Lee",
        role: "Trainee",
        can_approve_over_limit: false,
      },
    ],
    "/api/claims/CLM-1001/sign-off": claim,
  });
  render(<App />);
  expect(await screen.findByText("Dana Whitfield")).toBeDefined();
  expect(screen.queryByText("Sam Lee")).toBeNull();
  fireEvent.click(screen.getByRole("button", { name: "Sign off and pay" }));
  await waitFor(() => {
    expect(fetchMock).toHaveBeenCalledWith(
      "/api/claims/CLM-1001/sign-off",
      expect.objectContaining({
        body: JSON.stringify({ handler_id: "HND-01" }),
      }),
    );
  });
});

it("reports a sign-off that fails", async () => {
  window.location.hash = "#/claims/CLM-1001";
  stubFetch({
    "/api/claims/CLM-1001": {
      ...claim,
      status: "waiting_for_sign_off",
      payout: 1800,
    },
    "/api/policies/POL-2001": policy,
    "/api/claims/CLM-1001/steps": [],
    "/api/handlers": [
      {
        handler_id: "HND-01",
        name: "Dana Whitfield",
        role: "Senior",
        can_approve_over_limit: true,
      },
    ],
  });
  render(<App />);
  fireEvent.change(await screen.findByRole("combobox"), {
    target: { value: "HND-01" },
  });
  fireEvent.click(screen.getByRole("button", { name: "Sign off and pay" }));
  expect(
    await screen.findByText("The sign-off did not go through."),
  ).toBeDefined();
});

it("shows the agent's instructions, read only", async () => {
  window.location.hash = "#/instructions";
  stubFetch({ "/api/instructions": { text: "You are the UnderCover Agent." } });
  render(<App />);
  expect(
    await screen.findByText("You are the UnderCover Agent."),
  ).toBeDefined();
  expect(screen.queryByRole("textbox")).toBeNull();
});
