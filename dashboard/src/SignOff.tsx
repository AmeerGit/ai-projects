import { useState } from "react";
import { post, type Claim, type Handler } from "./api";
import { money } from "./format";
import { useApi } from "./hooks";

export function SignOff({
  claim,
  onDone,
}: Readonly<{ claim: Claim; onDone: () => void }>) {
  const { data: handlers } = useApi<Handler[]>("/api/handlers");
  const [choice, setChoice] = useState("");
  const [failed, setFailed] = useState(false);
  const eligible = handlers?.filter((h) => h.can_approve_over_limit) ?? [];
  const handlerId = choice || eligible[0]?.handler_id;

  const signOff = () => {
    post(`/api/claims/${claim.claim_id}/sign-off`, { handler_id: handlerId })
      .then(onDone)
      .catch(() => {
        setFailed(true);
      });
  };

  return (
    <section className="panel">
      <h3>Sign-off</h3>
      <p>
        The agent approved{" "}
        <span className="mono">{money(claim.payout ?? 0)}</span>. A handler must
        sign off before it is paid.
      </p>
      <label>
        Handler{" "}
        <select
          value={handlerId}
          onChange={(event) => {
            setChoice(event.target.value);
          }}
        >
          {eligible.map((h) => (
            <option key={h.handler_id} value={h.handler_id}>
              {h.name}
            </option>
          ))}
        </select>
      </label>{" "}
      <button type="button" onClick={signOff} disabled={!handlerId}>
        Sign off and pay
      </button>
      {failed ? <p>The sign-off did not go through.</p> : null}
    </section>
  );
}
