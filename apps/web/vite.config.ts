import preact from "@preact/preset-vite";
import { defineConfig } from "vite";

// In dev the robot app runs on :8000; the built UI is served by the robot app itself.
export default defineConfig({
  plugins: [preact()],
  server: {
    proxy: {
      "/api": "http://127.0.0.1:8000",
      "/ws": { target: "ws://127.0.0.1:8000", ws: true },
    },
  },
});
