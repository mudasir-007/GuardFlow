import { useState } from "react";
import { api } from "../api.js";
import { usePolling } from "../usePolling.js";

function Stat({ label, value, hint, tone }) {
  return (
    <div className={`stat ${tone ? `stat-${tone}` : ""}`}>
      <div className="stat-value">{value}</div>
      <div className="stat-label">{label}</div>
      {hint && <div className="small muted">{hint}</div>}
    </div>
  );
}

const pct = (x) => `${(x * 100).toFixed(1)}%`;
const num = (n) => n.toLocaleString();

function StatusBars({ requests }) {
  const counts = { ok: 0, cached: 0, blocked: 0, error: 0 };
  requests.forEach((r) => { counts[r.status] = (counts[r.status] || 0) + 1; });
  const total = Math.max(requests.length, 1);
  return (
    <div className="card">
      <h3>Last {requests.length} requests</h3>
      {Object.entries(counts).map(([k, v]) => (
        <div key={k} className="hbar">
          <span className="hbar-label">{k}</span>
          <div className="bar"><div className={`bar-fill bar-${k}`} style={{ width: `${(v / total) * 100}%` }} /></div>
          <span className="small muted hbar-n">{v}</span>
        </div>
      ))}
    </div>
  );
}

export default function DashboardPage() {
  const [auto, setAuto] = useState(true);
  const interval = auto ? 5000 : 0;
  const metrics = usePolling(api.metrics, interval, [auto]);
  const cache = usePolling(api.cache, interval, [auto]);
  const reqs = usePolling(() => api.requests(25), interval, [auto]);
  const [msg, setMsg] = useState(null);

  const refreshAll = () => { metrics.refresh(); cache.refresh(); reqs.refresh(); };

  async function clearCache() {
    try {
      const r = await api.clearCache();
      setMsg(`Cleared ${r.cleared} cached ${r.cleared === 1 ? "answer" : "answers"}.`);
      refreshAll();
    } catch (e) {
      setMsg(e.message);
    }
  }

  const err = metrics.error || cache.error || reqs.error;
  const m = metrics.data;

  return (
    <section className="page">
      <div className="row between">
        <h2>Dashboard</h2>
        <div className="row">
          <label className="small muted">
            <input type="checkbox" checked={auto} onChange={(e) => setAuto(e.target.checked)} /> auto-refresh (5s)
          </label>
          <button className="btn btn-ghost" onClick={refreshAll}>Refresh</button>
        </div>
      </div>

      {err && <div className="banner banner-bad">{err.message}</div>}

      {m && (
        <div className="stats">
          <Stat label="Requests" value={num(m.total_requests)} />
          <Stat label="Avg latency" value={`${m.avg_latency_ms.toFixed(0)} ms`} />
          <Stat label="Cache hit rate" value={pct(m.cache_hit_rate)} tone="good" />
          <Stat label="Blocked" value={num(m.blocked_requests)} tone={m.blocked_requests ? "warn" : ""} />
          <Stat label="Errors" value={num(m.total_errors)} hint={`error rate ${pct(m.error_rate)}`} tone={m.total_errors ? "bad" : ""} />
          <Stat label="Tokens in / out" value={`${num(m.total_input_tokens)} / ${num(m.total_output_tokens)}`} />
        </div>
      )}

      <div className="grid2">
        <div className="card">
          <div className="row between">
            <h3>Response cache</h3>
            <button className="btn btn-ghost" onClick={clearCache}>Clear</button>
          </div>
          {cache.data && (
            <dl className="kv">
              <dt>Entries</dt><dd>{cache.data.size} / {cache.data.max_size}</dd>
              <dt>Hits / misses</dt><dd>{cache.data.hits} / {cache.data.misses}</dd>
              <dt>Hit rate</dt><dd>{pct(cache.data.hit_rate)}</dd>
              <dt>TTL</dt><dd>{cache.data.ttl_seconds} s</dd>
            </dl>
          )}
          {msg && <div className="small muted">{msg}</div>}
        </div>
        {reqs.data && <StatusBars requests={reqs.data} />}
      </div>

      <div className="card">
        <h3>Recent requests</h3>
        {reqs.data && reqs.data.length === 0 && <p className="muted">No requests yet — try the Chat tab.</p>}
        {reqs.data && reqs.data.length > 0 && (
          <div className="table-wrap">
            <table>
              <thead>
                <tr><th>Time</th><th>Status</th><th>HTTP</th><th>Latency</th><th>Query</th></tr>
              </thead>
              <tbody>
                {reqs.data.map((r) => (
                  <tr key={r.request_id}>
                    <td className="small">{new Date(r.timestamp).toLocaleTimeString()}</td>
                    <td><span className={`chip chip-${r.status}`}>{r.status}</span></td>
                    <td>{r.http_status}</td>
                    <td>{r.latency_ms.toFixed(0)} ms</td>
                    <td className="truncate" title={r.reason || r.query_preview}>{r.reason && r.status === "blocked" ? `${r.query_preview} — ${r.reason}` : r.query_preview}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </section>
  );
}
