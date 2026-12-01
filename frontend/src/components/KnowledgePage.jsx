import { useState } from "react";
import { api } from "../api.js";
import { usePolling } from "../usePolling.js";

export default function KnowledgePage() {
  const { data, error, refresh } = usePolling(api.knowledge, 0);
  const [source, setSource] = useState("my-notes.md");
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const [status, setStatus] = useState(null); // {ok, message}

  async function add(e) {
    e.preventDefault();
    setBusy(true);
    setStatus(null);
    try {
      const r = await api.addDocument(source.trim(), text.trim());
      const pii = r.pii_masked.length ? ` PII masked before indexing: ${r.pii_masked.join(", ")}.` : "";
      setStatus({ ok: true, message: `Added ${r.chunks_added} chunk(s) from “${r.source}”. Cache cleared.${pii}` });
      setText("");
      refresh();
    } catch (err) {
      setStatus({ ok: false, message: err.message });
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="page">
      <h2>Knowledge base</h2>
      <p className="muted">
        What the agent can retrieve from. Added text is sanitized, PII is masked, and the response
        cache is cleared so old answers don't go stale. The index lives in memory and resets on restart.
      </p>

      <div className="grid2">
        <div className="card">
          <h3>Indexed sources {data && <span className="muted small">({data.total_chunks} chunks)</span>}</h3>
          {error && <div className="banner banner-bad">{error.message}</div>}
          {data && (
            <ul className="source-list">
              {data.sources.map((s) => (
                <li key={s.source}>
                  <span>📄 {s.source}</span>
                  <span className="chip">{s.chunks} chunk{s.chunks === 1 ? "" : "s"}</span>
                </li>
              ))}
            </ul>
          )}
        </div>

        <form className="card" onSubmit={add}>
          <h3>Add a document</h3>
          <label className="field">
            <span>Source name</span>
            <input value={source} onChange={(e) => setSource(e.target.value)} maxLength={100} required />
          </label>
          <label className="field">
            <span>Text (min 20 characters)</span>
            <textarea rows={7} value={text} onChange={(e) => setText(e.target.value)} maxLength={20000} required />
          </label>
          <button className="btn" disabled={busy || text.trim().length < 20 || !source.trim()}>
            {busy ? "Indexing…" : "Add to knowledge base"}
          </button>
          {status && (
            <div className={`banner ${status.ok ? "banner-good" : "banner-bad"}`}>{status.message}</div>
          )}
        </form>
      </div>
    </section>
  );
}
