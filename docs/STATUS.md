# Status

## Built

- `backend/`: FastAPI and SQLite, seeded from `data/` on first use (never from `data/evals/`). Read operations: `list_claims`, `get_claim`, `get_policy`, `get_customer`, `get_policy_wording`, `list_handlers`, plus `health`.
  Write operations: `start_claim`, `add_step`, `list_steps`, `record_decision`, `pay_claim`, `sign_off_claim`, and `get_instructions`, which serves `backend/instructions.md`. The backend blocks payment of a payout over $1,000 (403) until a handler signs off. Customers are returned with their claim history only, without contact details.
- `agent/`: still the hello-world entry point `run(claim_id, thread_id)`.
- `dashboard/`: still the hello-world page.
- `e2e/`: one test of that page.

## Commands

- `npm run dev`: start the backend on port 8000 and the dashboard on port 5173
- `npm run check`: every check
- `UNDERCOVER_DB`: the SQLite file, `undercover.db` by default. Delete it to reset the queue.
