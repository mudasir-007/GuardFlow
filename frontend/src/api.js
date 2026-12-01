// Thin client for the FastAPI backend. Base URL and API key come from
// localStorage (Settings page) with VITE_API_URL as the default.

const SETTINGS_KEY = "llm-ui-settings";

export function getSettings() {
  const defaults = { baseUrl: import.meta.env.VITE_API_URL || "", apiKey: "" };
  try {
    return { ...defaults, ...JSON.parse(localStorage.getItem(SETTINGS_KEY) || "{}") };
  } catch {
    return defaults;
  }
}

export function saveSettings(settings) {
  localStorage.setItem(SETTINGS_KEY, JSON.stringify(settings));
}

export class ApiError extends Error {
  constructor(status, message, body) {
    super(message);
    this.status = status;
    this.body = body;
  }
}

// Turn any FastAPI error body into one readable string.
export function extractError(status, body) {
  if (body && typeof body.detail === "string") return body.detail;
  if (body && Array.isArray(body.detail)) {
    return body.detail.map((d) => d.msg || JSON.stringify(d)).join("; ");
  }
  if (body && body.error) return body.error;
  return `Request failed (${status})`;
}

async function request(path, { method = "GET", body } = {}) {
  const { baseUrl, apiKey } = getSettings();
  const headers = { Accept: "application/json" };
  if (body !== undefined) headers["Content-Type"] = "application/json";
  if (apiKey) headers["X-API-Key"] = apiKey;

  let res;
  try {
    res = await fetch(`${baseUrl.replace(/\/$/, "")}${path}`, {
      method,
      headers,
      body: body !== undefined ? JSON.stringify(body) : undefined,
    });
  } catch {
    throw new ApiError(0, "Cannot reach the API. Is the backend running? Check Settings.", null);
  }

  let data = null;
  try {
    data = await res.json();
  } catch {
    /* empty or non-JSON body */
  }
  if (!res.ok) throw new ApiError(res.status, extractError(res.status, data), data);
  return data;
}

export const api = {
  health: () => request("/health"),
  chat: (message) => request("/chat", { method: "POST", body: { message } }),
  securityCheck: (text, kind) => request("/security/check", { method: "POST", body: { text, kind } }),
  metrics: () => request("/metrics"),
  requests: (limit = 25) => request(`/requests?limit=${limit}`),
  cache: () => request("/cache"),
  clearCache: () => request("/cache", { method: "DELETE" }),
  knowledge: () => request("/knowledge"),
  addDocument: (source, text) => request("/knowledge/documents", { method: "POST", body: { source, text } }),
};
