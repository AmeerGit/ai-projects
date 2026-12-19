# Status

## Built

- `backend/`: FastAPI and SQLite, seeded from `data/` on first use (never from `data/evals/`). Read operations: `list_claims`, `get_claim`, `get_policy`, `get_customer`, `get_policy_wording`, `list_handlers`, plus `health`.
  Write operations: `start_claim`, `add_step`, `list_steps`, `record_decision`, `pay_claim`, `sign_off_claim`, and `get_instructions`, which serves `backend/instructions.md`. The backend blocks payment of a payout over $1,000 (403) until a handler signs off. Customers are returned with their claim history only, without contact details.
- `agent/`: the UnderCover Agent. `run(claim_id, thread_id)` starts the claim, fetches its instructions from the backend, works the claim with tools that call the API (`get_claim`, `get_policy`, `get_customer`, `get_policy_wording`, `record_decision`, `pay_claim`), and posts each step to the backend. Errors from the API, such as the sign-off block, go back to the model as tool results.
- `dashboard/`: React and Vite in the UnderCover brand, light and dark. The queue (refreshes every 3 seconds) with each claim's state and decision, and a claim page with the story, items, documents, decision, reasons, payment and policy. On a claim page the agent's steps update every 2 seconds while the claim is in progress, and a claim waiting for sign-off shows a panel where a handler signs off and the payment is released. The Instructions page shows the agent's instructions, read only. Navigation is by URL hash, such as `#/claims/CLM-1001`.
- `e2e/`: Playwright tests against their own backend (port 8100) and dashboard (port 5174) with a fresh temporary database each run.

## Commands

- `npm run dev`: start the backend on port 8000 and the dashboard on port 5173
- `uv run -m agent`: work every waiting claim in queue order (the backend must be running)
- `uv run -m agent CLM-1001`: work one claim
- `npm run check`: every check
- `UNDERCOVER_DB`: the SQLite file, `undercover.db` by default. Delete it to reset the queue.
