import { defineConfig, loadEnv } from "vite";
import react from "@vitejs/plugin-react";

// In dev, the browser talks to the Vite server and Vite forwards API calls to
// FastAPI, so there are no CORS problems. In production set VITE_API_URL.
const API_PATHS = ["/chat", "/health", "/metrics", "/requests", "/cache", "/knowledge", "/security"];

export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, process.cwd(), "");
  const target = env.VITE_PROXY_TARGET || "http://localhost:8000";
  return {
    plugins: [react()],
    server: {
      port: 5173,
      proxy: Object.fromEntries(API_PATHS.map((p) => [p, { target, changeOrigin: true }])),
    },
    test: {
      environment: "jsdom",
      globals: true,
      setupFiles: "./src/test/setup.js",
    },
  };
});
