import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: {
    port: 5173,
    proxy: {
      // Proxy API calls to FastAPI during dev so we avoid CORS friction
      "/api": {
        target: "http://localhost:8000",
        changeOrigin: true,
      },
    },
  },
});
