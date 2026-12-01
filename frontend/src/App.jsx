import { useState } from "react";
import { usePolling } from "./usePolling.js";
import { api } from "./api.js";
import ChatPage from "./components/ChatPage.jsx";
import SecurityPage from "./components/SecurityPage.jsx";
import DashboardPage from "./components/DashboardPage.jsx";
import KnowledgePage from "./components/KnowledgePage.jsx";
import SettingsPage from "./components/SettingsPage.jsx";

const TABS = [
  { id: "chat", label: "Chat", icon: "💬" },
  { id: "security", label: "Security", icon: "🛡️" },
  { id: "dashboard", label: "Dashboard", icon: "📊" },
  { id: "knowledge", label: "Knowledge", icon: "📚" },
  { id: "settings", label: "Settings", icon: "⚙️" },
];

function StatusPill({ health, error }) {
  if (error) return <span className="pill pill-bad" title={error.message}>● offline</span>;
  if (!health) return <span className="pill">● connecting…</span>;
  const ok = health.status === "ok";
  return (
    <span className="status">
      <span className={`pill ${ok ? "pill-good" : "pill-warn"}`}>● {health.status}</span>
      <span className="pill">{health.mode === "demo" ? "demo mode" : "LLM"}</span>
      {health.tracing_enabled && <span className="pill">LangSmith</span>}
      <span className="muted small">v{health.version}</span>
    </span>
  );
}

export default function App() {
  const [tab, setTab] = useState("chat");
  const { data: health, error, refresh } = usePolling(api.health, 10000);

  return (
    <div className="app">
      <header className="topbar">
        <div className="brand">🛡️ Production LLM API</div>
        <nav className="tabs" role="tablist">
          {TABS.map((t) => (
            <button
              key={t.id}
              role="tab"
              aria-selected={tab === t.id}
              className={`tab ${tab === t.id ? "active" : ""}`}
              onClick={() => setTab(t.id)}
            >
              <span aria-hidden>{t.icon}</span> {t.label}
            </button>
          ))}
        </nav>
        <StatusPill health={health} error={error} />
      </header>

      {health && health.status === "degraded" && (
        <div className="banner banner-warn">
          The agent isn't ready (usually a missing API key). Set <code>GOOGLE_API_KEY</code> in the
          backend <code>.env</code>, or start the backend with <code>DEMO_MODE=true</code>.
        </div>
      )}
      {error && error.status === 0 && <div className="banner banner-bad">{error.message}</div>}

      <main className="content">
        {tab === "chat" && <ChatPage health={health} />}
        {tab === "security" && <SecurityPage health={health} />}
        {tab === "dashboard" && <DashboardPage />}
        {tab === "knowledge" && <KnowledgePage />}
        {tab === "settings" && <SettingsPage health={health} onSaved={refresh} />}
      </main>
    </div>
  );
}
