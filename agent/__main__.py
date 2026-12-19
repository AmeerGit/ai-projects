"""Work claims from the command line: `uv run -m agent [CLAIM_ID]`."""

import sys

from agent.main import call, run


def main(claim_ids: list[str]) -> None:
    """Work the named claims, or every waiting claim in queue order."""
    if not claim_ids:
        claims = call("GET", "/api/claims")
        claim_ids = [c["claim_id"] for c in claims if c["status"] == "waiting"]
    for claim_id in claim_ids:
        print(f"{claim_id}: {run(claim_id, claim_id)}", flush=True)


if __name__ == "__main__":
    main(sys.argv[1:])
