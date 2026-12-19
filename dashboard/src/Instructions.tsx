import { useApi } from "./hooks";

export function Instructions() {
  const { data } = useApi<{ text: string }>("/api/instructions");
  return (
    <section className="panel">
      <h2>Agent instructions</h2>
      <p className="muted">Read only.</p>
      <pre>{data?.text ?? "Loading."}</pre>
    </section>
  );
}
