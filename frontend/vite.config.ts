import { resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";

const aqui = fileURLToPath(new URL(".", import.meta.url));

// Una entrada por página (como isbtccheap): la portada y las tres legales.
// La compilación va a ../web, la carpeta que sirve FastAPI (corrupcion/api.py)
export default defineConfig({
  plugins: [react(), tailwindcss()],
  build: {
    outDir: resolve(aqui, "../web"),
    emptyOutDir: true,
    rollupOptions: {
      input: {
        index: resolve(aqui, "index.html"),
        "aviso-legal": resolve(aqui, "aviso-legal/index.html"),
        privacidad: resolve(aqui, "privacidad/index.html"),
        cookies: resolve(aqui, "cookies/index.html"),
      },
    },
  },
  // En desarrollo (npm run dev) la API la sirve uvicorn: python cli.py servir
  server: { proxy: { "/api": "http://127.0.0.1:8000" } },
});
