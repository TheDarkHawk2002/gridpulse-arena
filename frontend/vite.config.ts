import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    host: true,
  },
  build: {
    rollupOptions: {
      output: {
        manualChunks(id) {
          if (id.includes("node_modules")) {
            if (id.includes("recharts")) return "recharts";
            if (id.includes("d3-") || id.includes("victory-vendor")) return "d3-vendor";
            if (id.includes("lucide-react")) return "icons";
            if (id.includes("react-dom") || id.includes("react/") || id.includes("scheduler")) {
              return "react-vendor";
            }
          }
        },
      },
    },
  },
});
