import { fileURLToPath, URL } from "node:url";

import react from "@vitejs/plugin-react";
import { loadEnv } from "vite";
import { defineConfig } from "vitest/config";

export default defineConfig(({ mode }) => {
  const environment = loadEnv(mode, ".", "VITE_DEV_API_PROXY_TARGET");
  const developmentApiTarget =
    process.env.VITE_DEV_API_PROXY_TARGET ??
    environment.VITE_DEV_API_PROXY_TARGET ??
    "http://localhost:8000";

  return {
    plugins: [react()],
    resolve: {
      alias: {
        "@": fileURLToPath(new URL("./src", import.meta.url)),
      },
    },
    server: {
      host: "0.0.0.0",
      port: 5173,
      strictPort: true,
      proxy: {
        "/api": {
          target: developmentApiTarget,
          changeOrigin: true,
        },
      },
    },
    preview: {
      host: "0.0.0.0",
      port: 4173,
      strictPort: true,
    },
    test: {
      environment: "jsdom",
      globals: true,
      setupFiles: ["./src/test/setup.ts"],
      restoreMocks: true,
      fileParallelism: false,
      testTimeout: 15_000,
      exclude: ["**/node_modules/**", "**/dist/**", "tests/browser/**"],
    },
  };
});
