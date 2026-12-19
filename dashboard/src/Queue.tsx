import type { ClaimSummary, Status } from "./api";
import { DECISION_LABEL, STATUS_LABEL, money, titleCase } from "./format";
import { useApi } from "./hooks";

export function StatusBadge({ status }: Readonly<{ status: Status }>) {
  return <span className={`badge ${status}`}>{STATUS_LABEL[status]}</span>;
}

export function Queue() {
  const { data: claims, failed } = useApi<ClaimSummary[]>("/api/claims", 3000);
  if (!claims) {
    return <p>{failed ? "The queue could not be loaded." : "Loading."}</p>;
  }
  return (
    <section className="panel">
      <h2>Claims queue</h2>
      <table>
        <thead>
          <tr>
            <th>Claim</th>
            <th>Summary</th>
            <th>Type</th>
            <th className="num">Claimed</th>
            <th>Status</th>
            <th>Decision</th>
          </tr>
        </thead>
        <tbody>
          {claims.map((claim) => (
            <tr key={claim.claim_id}>
              <td className="mono">
                <a href={`#/claims/${claim.claim_id}`}>{claim.claim_id}</a>
              </td>
              <td>{claim.summary}</td>
              <td>{titleCase(claim.claim_type)}</td>
              <td className="num mono">{money(claim.amount_claimed)}</td>
              <td>
                <StatusBadge status={claim.status} />
              </td>
              <td>
                {claim.decision ? DECISION_LABEL[claim.decision] : ""}
                {claim.payout ? (
                  <span className="mono"> {money(claim.payout)}</span>
                ) : null}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </section>
  );
}
