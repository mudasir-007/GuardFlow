const LABELS = {
  security: "Security check",
  cache: "Cache lookup",
  output_validation: "Output validation",
  "agent:retrieve": "Retrieve",
  "agent:grade": "Grade relevance",
  "agent:rewrite": "Rewrite query",
  "agent:generate": "Generate answer",
  "agent:fallback": "Fallback",
};

const GOOD = new Set(["passed", "done", "hit"]);

export default function PipelineTrace({ steps = [], latency }) {
  if (!steps.length) return null;
  const max = Math.max(...steps.map((s) => s.duration_ms), 1);
  return (
    <details className="trace">
      <summary>
        Pipeline · {steps.length} steps{latency != null ? ` · ${latency.toFixed(0)} ms` : ""}
      </summary>
      <ol className="trace-list">
        {steps.map((s, i) => (
          <li key={i} className="trace-row">
            <div className="trace-head">
              <span className="trace-name">{LABELS[s.name] || s.name}</span>
              <span className={`chip ${GOOD.has(s.status) ? "chip-good" : "chip-warn"}`}>{s.status}</span>
              <span className="muted small">{s.duration_ms.toFixed(1)} ms</span>
            </div>
            <div className="bar">
              <div className="bar-fill" style={{ width: `${Math.max((s.duration_ms / max) * 100, 2)}%` }} />
            </div>
            {s.detail && <div className="small muted">{s.detail}</div>}
          </li>
        ))}
      </ol>
    </details>
  );
}
