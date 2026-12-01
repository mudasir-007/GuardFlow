import { useState } from "react";
import { api, getSettings, saveSettings } from "../api.js";

export default function SettingsPage({ health, onSaved }) {
  const initial = getSettings();
  const [baseUrl, setBaseUrl] = useState(initial.baseUrl);
  const [apiKey, setApiKey] = useState(initial.apiKey);
  const [result, setResult] = useState(null);

  async function save(e) {
    e.preventDefault();
    saveSettings({ baseUrl: baseUrl.trim(), apiKey: apiKey.trim() });
    try {
      const h = await api.health();
      let authNote = "";
      if (h.auth_required) {
        try {
          await api.metrics();
          authNote = " API key accepted.";
        } catch (err) {
          authNote = ` ${err.status === 401 ? "The server requires a valid API key." : err.message}`;
          setResult({ ok: false, message: `Connected (${h.status}).${authNote}` });
          onSaved?.();
          return;
        }
      }
      setResult({ ok: true, message: `Connected: ${h.status}, ${h.mode} mode, v${h.version}.${authNote}` });
    } catch (err) {
      setResult({ ok: false, message: err.message });
    }
    onSaved?.();
  }

  return (
    <section className="page narrow">
      <h2>Settings</h2>
      <form className="card" onSubmit={save}>
        <label className="field">
          <span>API base URL</span>
          <input
            value={baseUrl}
            onChange={(e) => setBaseUrl(e.target.value)}
            placeholder="empty = same origin / dev proxy, e.g. https://my-api.onrender.com"
          />
        </label>
        <label className="field">
          <span>API key (sent as X-API-Key)</span>
          <input
            type="password"
            value={apiKey}
            onChange={(e) => setApiKey(e.target.value)}
            placeholder="only if the backend sets API_KEY"
            autoComplete="off"
          />
        </label>
        <button className="btn">Save &amp; test connection</button>
        {result && <div className={`banner ${result.ok ? "banner-good" : "banner-bad"}`}>{result.message}</div>}
      </form>

      {health && (
        <div className="card">
          <h3>Backend</h3>
          <dl className="kv">
            <dt>Status</dt><dd>{health.status}</dd>
            <dt>Mode</dt><dd>{health.mode}</dd>
            <dt>Version</dt><dd>{health.version}</dd>
            <dt>Uptime</dt><dd>{Math.round(health.uptime_seconds)} s</dd>
            <dt>Auth required</dt><dd>{health.auth_required ? "yes" : "no"}</dd>
            <dt>Max input</dt><dd>{health.max_input_chars} chars</dd>
            <dt>Cache TTL</dt><dd>{health.cache_ttl_seconds} s</dd>
            <dt>LangSmith tracing</dt><dd>{health.tracing_enabled ? "on" : "off"}</dd>
          </dl>
          <p className="small muted">
            Stored only in this browser's localStorage. The API key is visible to anyone using this browser.
          </p>
        </div>
      )}
    </section>
  );
}
