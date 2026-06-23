import react from "@vitejs/plugin-react";
import { fileURLToPath } from "url";
import { defineConfig } from "vite";

export default defineConfig({
  base: "/forage/",
  server: {
    port: 3002,
    proxy: {
      // Proxy API requests to the Flask backend
      "/api": {
        target: "http://localhost:5001",
        changeOrigin: true,
      },
    },
  },
  plugins: [react()],
  build: {
    target: "esnext",
  },
  resolve: {
    alias: {
      "@shared-assets": fileURLToPath(
        new URL("../shared/src/assets", import.meta.url),
      ),
    },
  },
});
