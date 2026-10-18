import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";
export default defineConfig({
  build: {
    rollupOptions: {
      output: {
        manualChunks: {
          "react-vendor": ["react", "react-dom", "react-router-dom"],
          charts: ["recharts"],
        },
      },
    },
  },
  plugins: [react(), tailwindcss()],
  server: {
    proxy: {
      "/api": process.env.STUDYFORGE_API_TARGET || "http://127.0.0.1:8000",
    },
  },
});
