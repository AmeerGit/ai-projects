import type { Claim, Step } from "./api";
import { useApi } from "./hooks";

const KIND_LABEL: Record<string, string> = {
  tool_call: "Calls",
  tool_result: "Gets",
  message: "Says",
};

export function Steps({ claim }: Readonly<{ claim: Claim }>) {
  const { data: steps } = useApi<Step[]>(
    `/api/claims/${claim.claim_id}/steps`,
    claim.status === "in_progress" ? 2000 : 0,
  );
  return (
    <section className="panel">
      <h3>What the agent did</h3>
      {steps?.length ? (
        <ol className="steps">
          {steps.map((step) => (
            <li key={step.id}>
              <strong>{KIND_LABEL[step.kind] ?? step.kind}</strong>{" "}
              <span className="mono">{step.content}</span>
            </li>
          ))}
        </ol>
      ) : (
        <p className="muted">No steps yet.</p>
      )}
    </section>
  );
}
