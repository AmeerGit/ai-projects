import { vi } from "vitest";
import type { Claim, ClaimSummary, Policy } from "./api";

export const summary: ClaimSummary = {
  claim_id: "CLM-1001",
  policy_id: "POL-2001",
  customer_id: "CUS-3001",
  claim_type: "trip_delay",
  submitted_on: "2026-06-24",
  summary: "Flight home canceled",
  amount_claimed: 420,
  status: "waiting",
  decision: null,
  payout: null,
};

export const claim: Claim = {
  ...summary,
  incident_date: "2026-06-18",
  incident_location: "Rome, Italy",
  story: "My flight was canceled.",
  items: [
    { description: "Airport hotel", category: "accommodation", amount: 420 },
  ],
  documents: [
    { name: "Hotel receipt", type: "receipt", content: "Paid $420.00." },
  ],
  reasons: null,
  policy_section: null,
  payment: null,
};

export const policy: Policy = {
  policy_id: "POL-2001",
  purchased_on: "2026-04-22",
  trip: {
    destination: "Rome, Italy",
    departs_on: "2026-06-10",
    returns_on: "2026-06-18",
    trip_cost: 3100,
  },
  travelers: ["Maya Patel"],
  plan: { name: "UnderCover Premium", deductible: 50 },
  add_ons: [{ name: "Electronics Plus" }],
};

export function stubFetch(routes: Record<string, unknown>) {
  const fetchMock = vi.fn((path: string) =>
    Promise.resolve(
      path in routes
        ? new Response(JSON.stringify(routes[path]))
        : new Response("{}", { status: 404 }),
    ),
  );
  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
}
