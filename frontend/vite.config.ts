import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

const BACKEND_PORT = process.env.BACKEND_PORT || "8000";
const PORT = parseInt(process.env.PORT || "5000", 10);

export default defineConfig({
  plugins: [react()],
  server: {
    host: "0.0.0.0",
    port: PORT,
    allowedHosts: true,
    hmr: false,
    proxy: {
      "/ws": {
        target: `ws://localhost:${BACKEND_PORT}`,
        ws: true,
        changeOrigin: true,
      },
      "/health": {
        target: `http://localhost:${BACKEND_PORT}`,
        changeOrigin: true,
      },
      "/scan": {
        target: `http://localhost:${BACKEND_PORT}`,
        changeOrigin: true,
      },
    },
  },
});
