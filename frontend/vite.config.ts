import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";

// https://vite.dev/config/
export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: {
    host: true,
    port: Number(process.env.VITE_PORT) || 5173,
    proxy: {
      "/api/shop": {
        target: process.env.VITE_BACKEND_URL || "http://backend:8000",
        changeOrigin: true,
      },
      "/auth": {
        target: process.env.VITE_BACKEND_URL || "http://backend:8000",
        changeOrigin: true,
        secure: false,
        bypass: (req) => {
          if (
            req.headers &&
            req.headers.accept &&
            req.headers.accept.includes("text/html")
          ) {
            return "/index.html";
          }
        },
      },
      "/admin": {
        target: process.env.VITE_BACKEND_URL || "http://backend:8000",
        changeOrigin: true,
        secure: false,
        bypass: (req) => {
          if (
            req.headers &&
            req.headers.accept &&
            req.headers.accept.includes("text/html")
          ) {
            return "/index.html";
          }
        },
      },
      "/carts": {
        target: process.env.VITE_BACKEND_URL || "http://backend:8000",
        changeOrigin: true,
        secure: false,
      },
      "/products": {
        target: process.env.VITE_BACKEND_URL || "http://backend:8000",
        changeOrigin: true,
        secure: false,
        bypass: req => req.headers.accept?.includes("text/html") ? "/index.html" : undefined,
      },
      "/users": {
        target: process.env.VITE_BACKEND_URL || "http://backend:8000",
        changeOrigin: true,
        secure: false,
      },
      "/payment": {
        target: process.env.VITE_BACKEND_URL || "http://backend:8000",
        changeOrigin: true,
        secure: false,
        bypass: (req) => {
          if (
            req.headers &&
            req.headers.accept &&
            req.headers.accept.includes("text/html")
          ) {
            return "/index.html";
          }
        },
      },
    },
  },
});
