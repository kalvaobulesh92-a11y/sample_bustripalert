import { defineConfig, loadEnv } from "vite";
import react from "@vitejs/plugin-react";

export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, ".", "");
  const proxyTarget = env.VITE_DEV_PROXY_TARGET;
  return {
    plugins: [react()],
    test: {
      environment: "jsdom",
      globals: true,
    },
    server: {
      host: env.VITE_DEV_HOST || undefined,
      proxy: proxyTarget ? {
        "/api": { target: proxyTarget, changeOrigin: true },
        "/health": { target: proxyTarget, changeOrigin: true },
      } : undefined,
    },
  };
});
