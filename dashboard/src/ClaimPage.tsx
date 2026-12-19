import type { Claim, Policy } from "./api";
import { DECISION_LABEL, money, titleCase } from "./format";
import { useApi } from "./hooks";
import { StatusBadge } from "./Queue";
import { SignOff } from "./SignOff";
import { Steps } from "./Steps";

function Decision({ claim }: Readonly<{ claim: Claim }>) {
  if (!claim.decision) {
    return <p className="muted">No decision yet.</p>;
  }
  return (
    <>
      <p>
        <strong>{DECISION_LABEL[claim.decision]}</strong>
        {claim.decision === "approve" && claim.payout ? (
          <span className="mono"> {money(claim.payout)}</span>
        ) : null}
      </p>
      <p>{claim.reasons}</p>
      <p className="muted">{claim.policy_section}</p>
      {claim.payment ? (
        <p>
          Paid <span className="mono">{money(claim.payment.amount)}</span> on{" "}
          {claim.payment.paid_at.slice(0, 10)}
          {claim.payment.signed_off_by
            ? `, signed off by ${claim.payment.signed_off_by}`
            : ""}
          .
        </p>
      ) : null}
    </>
  );
}

function PolicyPanel({ policy }: Readonly<{ policy: Policy }>) {
  return (
    <section className="panel">
      <h3>Policy</h3>
      <p>
        <span className="mono">{policy.policy_id}</span>, {policy.plan.name}
        {policy.add_ons.length
          ? `, with ${policy.add_ons.map((a) => a.name).join(" and ")}`
          : ""}
        . Deductible{" "}
        <span className="mono">{money(policy.plan.deductible)}</span>.
      </p>
      <p>
        {policy.trip.destination}, {policy.trip.departs_on} to{" "}
        {policy.trip.returns_on}. Traveler: {policy.travelers.join(", ")}.
      </p>
    </section>
  );
}

export function ClaimPage({ claimId }: Readonly<{ claimId: string }>) {
  const {
    data: claim,
    failed,
    reload,
  } = useApi<Claim>(`/api/claims/${claimId}`, 3000);
  const { data: policy } = useApi<Policy>(
    claim ? `/api/policies/${claim.policy_id}` : null,
  );
  if (!claim) {
    return <p>{failed ? `Claim ${claimId} was not found.` : "Loading."}</p>;
  }
  return (
    <>
      <p>
        <a href="#/">Back to the queue</a>
      </p>
      <header className="claim-header">
        <h2>
          <span className="mono">{claim.claim_id}</span> {claim.summary}
        </h2>
        <StatusBadge status={claim.status} />
      </header>
      {claim.status === "waiting_for_sign_off" ? (
        <SignOff claim={claim} onDone={reload} />
      ) : null}
      <section className="panel">
        <h3>Decision</h3>
        <Decision claim={claim} />
      </section>
      <Steps claim={claim} />
      <section className="panel">
        <h3>The claim</h3>
        <p>
          {titleCase(claim.claim_type)}, {claim.incident_location},{" "}
          {claim.incident_date}. Filed {claim.submitted_on}.
        </p>
        <p>{claim.story}</p>
        <table>
          <thead>
            <tr>
              <th>Item</th>
              <th>Category</th>
              <th className="num">Amount</th>
            </tr>
          </thead>
          <tbody>
            {claim.items.map((item) => (
              <tr key={item.description}>
                <td>{item.description}</td>
                <td>{titleCase(item.category)}</td>
                <td className="num mono">{money(item.amount)}</td>
              </tr>
            ))}
            <tr>
              <th colSpan={2}>Total claimed</th>
              <td className="num mono">{money(claim.amount_claimed)}</td>
            </tr>
          </tbody>
        </table>
      </section>
      <section className="panel">
        <h3>Documents</h3>
        {claim.documents.map((doc) => (
          <div key={doc.name}>
            <h4>{doc.name}</h4>
            <p>{doc.content}</p>
          </div>
        ))}
      </section>
      {policy ? <PolicyPanel policy={policy} /> : null}
    </>
  );
}
