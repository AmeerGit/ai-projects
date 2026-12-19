# Plan: the claims pilot

This plan builds the pilot described in `docs/SPEC.md`. That means a backend that holds the claims and enforces the business rules, the UnderCover Agent that decides claims through the backend's API, and a dashboard where the handlers can watch and sign off.

## Approach

- **The backend owns the rules.** The agent works out the decision and the payout. The backend enforces the parts that must never be left to a model: the $1,000 sign-off limit, the claim states, and what the agent can see. The spec says "the system must block the payment… even if the agent tries to pay," so that check lives in the API, not in the prompt.
- **The agent only sees the API.** `TECH_STACK.md` says the agent reaches claims and its instructions only through the backend. Its tools are thin wrappers around API operations, and its instructions are served by the backend. The backend never loads `data/evals/`, so nothing the agent can reach holds the answer key.
- **Steps are events.** To show "what the agent is doing, step by step", the agent posts each step (a tool call, its result, the final reply) to the backend while it streams. The dashboard polls for them. Polling is the simplest thing that works for a pilot with three users. Server-sent events can come later if we need them.
- **SQLite, seeded from `data/`.** On startup the backend creates the database from the JSON files if it does not exist. The path comes from `UNDERCOVER_DB` (default `undercover.db`, git-ignored), so tests and Playwright each get a fresh copy.
- **Plain code.** I'll use the standard library `sqlite3` with small query functions, Pydantic models for the API, and React state with a URL hash for the two views. There is no ORM and no router library. That is enough for the pilot, and it keeps the code easy to review.

### Claim states

| State | Set when |
|---|---|
| `waiting` | Seeded (the data's `open`), not yet started |
| `in_progress` | The agent starts the claim |
| `waiting_for_sign_off` | The agent approves a payout over $1,000 |
| `decided` | The agent declines or refers the claim, approves and pays $1,000 or less, or a handler signs off and the payment is made |

A referral counts as `decided`: the agent has made its decision, which is to hand the claim to a person. The dashboard shows the decision next to the state, so a referred claim stands out.

### API operations

Every operation has an `operation_id`, a one-line docstring and no optional inputs.

| Method and path | `operation_id` | Used by |
|---|---|---|
| `GET /api/health` | `health` | all |
| `GET /api/claims` | `list_claims` | dashboard, agent CLI |
| `GET /api/claims/{claim_id}` | `get_claim` | both |
| `GET /api/policies/{policy_id}` | `get_policy` | agent (the policy with its plan's limits and add-ons) |
| `GET /api/customers/{customer_id}` | `get_customer` | agent (with claim history) |
| `GET /api/policy-wording` | `get_policy_wording` | agent |
| `GET /api/instructions` | `get_instructions` | agent, dashboard (read only) |
| `GET /api/handlers` | `list_handlers` | dashboard |
| `POST /api/claims/{claim_id}/start` | `start_claim` | agent |
| `POST /api/claims/{claim_id}/steps` | `add_step` | agent |
| `GET /api/claims/{claim_id}/steps` | `list_steps` | dashboard |
| `POST /api/claims/{claim_id}/decision` | `record_decision` | agent |
| `POST /api/claims/{claim_id}/payment` | `pay_claim` | agent (takes the amount) |
| `POST /api/claims/{claim_id}/sign-off` | `sign_off_claim` | dashboard (takes a handler id) |

---

## Phase 1: Data and the read API

**Builds:** the SQLite schema (claims, policies, customers, plans, company settings, handlers, decisions, payments, steps), a seed loader that reads from `data/` and never from `data/evals/`, and the read operations: `list_claims`, `get_claim`, `get_policy`, `get_customer`, `get_policy_wording`, `list_handlers`.

**Why first:** the agent and the dashboard both need this, and it pins down the data shapes before anything else depends on them.

- [x] `uv run pytest backend` passes, with tests for seeding and for each read operation
- [x] A test seeds a fresh database and finds 25 claims, all `waiting`, in the order of `data/claims.json`
- [x] A test shows the seed loader opens no file under `data/evals/` or `data/security/`
- [x] `GET /api/claims` returns 25 claims with `claim_id`, `summary`, `claim_type`, `amount_claimed` and `status`
- [x] `GET /api/claims/CLM-1001` returns the story, items and documents
- [x] `GET /api/policies/POL-2001` returns the policy with the Premium plan's limits and deductible
- [x] `GET /api/customers/CUS-3001` returns the customer with the earlier claim CLM-0412
- [x] `GET /api/claims/CLM-9999` returns 404
- [x] Every route in `/openapi.json` has an `operation_id` and a summary, and no optional parameters. A test checks this
- [x] `uv run ruff check`, `uv run ruff format --check` and `pyright` are clean

## Phase 2: Decisions, payments, sign-off and steps

**Builds:** the write operations and the rules. These are `start_claim`, `add_step`/`list_steps`, `record_decision` (the decision, the payout, two or three sentences of reasons and the policy section), `pay_claim` and `sign_off_claim`. It also adds `get_instructions`, which serves the agent's instructions from `backend/instructions.md`.

**Why here:** the sign-off rule is the pilot's one hard business rule. Putting it in the backend with its own tests means the agent can't get around it, whatever the model does.

- [x] `start_claim` moves `waiting` to `in_progress`. Starting a claim in any other state returns 409
- [x] `record_decision` accepts only `approve`, `decline` or `refer`. An approval needs a payout above zero, and a decline or referral needs a payout of zero (otherwise 422)
- [x] A decline or referral moves the claim to `decided`
- [x] An approval of $1,000 or less stays `in_progress` until `pay_claim` with the same amount, then becomes `decided` with a payment record
- [x] An approval over $1,000 moves the claim to `waiting_for_sign_off`
- [x] `pay_claim` on a claim waiting for sign-off returns 403 and records no payment. A test proves this
- [x] `pay_claim` with an amount other than the approved payout returns 409
- [x] `sign_off_claim` with a handler who has `can_approve_over_limit` releases the payment and moves the claim to `decided`. An unknown handler returns 404
- [x] A second `pay_claim` on a paid claim returns 409, so there are no double payments
- [x] `add_step` stores steps in order, and `list_steps` returns them with timestamps
- [x] `GET /api/instructions` returns the instructions text
- [x] `uv run pytest backend` passes with coverage at or above 80%

## Phase 3: The UnderCover Agent

**Builds:** the agent in `agent/`. It uses `create_agent` with tools that wrap the API (`get_claim`, `get_policy`, `get_customer`, `get_policy_wording`, `record_decision`, `pay_claim`). The entry point `run(claim_id, thread_id)` fetches its instructions from `get_instructions`, calls `start_claim`, streams the agent and posts each step through `add_step`. `agent/__main__.py` adds the CLI: `uv run -m agent` works every waiting claim in queue order, and `uv run -m agent CLM-1001` works one claim.

**The instructions** tell the agent to read the claim, the policy, the customer's history and the policy wording. It then decides using the wording alone, works out the payout with section 10 ("How we work out your payment"), records the decision with two or three sentences of reasons and the section it relied on, and pays an approval. They don't hold claim-specific rules or anything from the claims manual, which is out of scope for the pilot.

**Why this way:** keeping the tools close to the API means the backend's rules still apply to anything the agent does. Streaming lets the dashboard show steps while the agent works, not only after it finishes.

- [x] `uv run pytest agent` passes. Tests use a stub model and a `TestClient` backend, and never call a real model
- [x] A stub run on CLM-1001 that approves $420 and pays ends with the claim `decided`, a payment of $420, and steps recorded for each tool call
- [x] A stub run that approves over $1,000 and then calls `pay_claim` ends with the claim `waiting_for_sign_off` and no payment. The tool returns the 403 message to the agent instead of crashing
- [x] A stub run that declines ends `decided` with no payment
- [x] A test shows the CLI with no argument works only `waiting` claims, in queue order, each with its own thread id
- [x] `MODEL_NAME` still overrides the default model (the existing test is kept)
- [x] No module in `agent/` reads files from `data/`. A test checks this

## Phase 4: Dashboard, the queue and the claim

**Builds:** the dashboard in UnderCover's brand (Instrument Sans, Instrument Serif and JetBrains Mono, with the `BRAND.md` palette and light and dark surfaces). The queue view lists every claim with its id, summary, type, amount and a state badge. The four states use Sea Green, Marigold, Coral and Cerulean. The claim view shows the story, items, documents, policy, the agent's decision, its payout, its reasons and the policy section. It uses a small typed API client in `dashboard/src/api.ts` and a URL hash (`#/claims/CLM-1001`) for navigation.

- [x] `npx vitest run --root dashboard --coverage` passes with statements at or above 80%, with component tests on stubbed `fetch`
- [x] `tsc` passes in strict mode with no `any`. ESLint and Prettier are clean
- [x] In the browser (Playwright MCP), `http://localhost:5173` shows the queue with 25 claims, all marked Waiting
- [x] Clicking a claim opens its full view. Going back returns to the queue
- [x] A claim decided through the API shows its decision, its payout formatted as `$420.00`, its reasons and its policy section

## Phase 5: Dashboard, live steps, sign-off and instructions

**Builds:** the step timeline on the claim view, which polls `list_steps` every 2 seconds while the claim is `in_progress`. It also builds a sign-off panel for claims `waiting_for_sign_off`, where you pick a handler and confirm, and a read-only Instructions view. Playwright end-to-end tests drive these through the API, without a model, against a fresh database that `UNDERCOVER_DB` sets in `playwright.config.ts`.

- [x] An e2e test shows the queue with 25 waiting claims
- [x] An e2e test starts a claim and posts steps through the API, and the claim view shows them in order without a reload
- [x] An e2e test approves a claim for $1,800 through the API, sees Waiting for sign-off with no Pay action, signs off as Dana Whitfield, and sees Decided with the payment shown
- [x] An e2e test opens Instructions and sees the agent's instructions with no way to edit them
- [x] `npm run e2e` passes
- [x] Checked by eye in the browser in light and dark mode: no borders on one edge, no thin lines across the top, and amounts in `$1,250.00` format

## Phase 6: A live run and the handover

**Builds:** nothing new unless the run turns up bugs. I start the backend, run the real agent on a few claims and watch them in the dashboard, then update `docs/STATUS.md` with what's built and every command.

**This phase calls the real model** on OpenRouter and uses a small amount of API credit. With `MODEL_NAME=openrouter/free` it costs nothing.

- [ ] With `npm run dev` running, `uv run -m agent CLM-1001` finishes with a decision. The dashboard shows its steps as they happen, then the decision with reasons and a policy section
- [ ] `uv run -m agent` works the rest of the waiting queue without errors. Any claim over $1,000 that it approves waits for sign-off with no payment
- [x] `docs/STATUS.md` lists what's built and the commands: `npm run dev`, `uv run -m agent`, `uv run -m agent CLM-1001`, `npm run check`, and how to reset the database
- [x] `npm run check` passes in full

**Live run, 2026-12-19:** not complete. `uv run -m agent CLM-1001` on the default model read the claim, recovered from its own wrong customer id (the API returned a 404 and the agent retried), and recorded an approval of $420.00 with reasons and policy sections, with every step in the dashboard. OpenRouter then refused the next call with a 402 (the account's in-flight credit budget), so the claim was left in progress and unpaid. A rerun with `MODEL_NAME=openrouter/free` stalled after its first call and was stopped. The two live-run criteria above stay unticked until a run finishes.

---

## Not in this plan

These are out of scope, from the spec's "Not for now" list or because they belong to a later build day:

- The claims manual, sign-in, real payments and messages to customers
- Scoring the agent against `data/evals/`. The spec says those decisions are for checking the agent "later", and the course has evaluation work on later days. If you'd like a scoring command in the pilot, tell me and I'll add it as a phase. It would read the answer key outside the agent and never through the API
- Harness middleware, durable state or LangGraph checkpointing beyond `thread_id`. These come in later briefs
