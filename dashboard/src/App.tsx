import "./styles.css";
import { ClaimPage } from "./ClaimPage";
import { Instructions } from "./Instructions";
import { useHash } from "./hooks";
import { Queue } from "./Queue";

export function App() {
  const hash = useHash();
  const claimId = /^#\/claims\/(.+)$/.exec(hash)?.[1];
  return (
    <main>
      <nav>
        <h1>UnderCover</h1>
        <a href="#/">Claims</a>
        <a href="#/instructions">Instructions</a>
      </nav>
      {claimId ? <ClaimPage key={claimId} claimId={claimId} /> : null}
      {hash === "#/instructions" ? <Instructions /> : null}
      {claimId || hash === "#/instructions" ? null : <Queue />}
    </main>
  );
}
