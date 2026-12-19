import "./styles.css";
import { ClaimPage } from "./ClaimPage";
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
      </nav>
      {claimId ? <ClaimPage key={claimId} claimId={claimId} /> : <Queue />}
    </main>
  );
}
