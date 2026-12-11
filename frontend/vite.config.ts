import { resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { defineConfig, type Plugin } from "vite";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";
import { AUTOR, META, NOMBRE, SITIO, jsonLdPortada, type PaginaSeo } from "./src/seo";

const aqui = fileURLToPath(new URL(".", import.meta.url));

const esc = (s: string) => s.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");

/** Página a la que corresponde un HTML de entrada */
function paginaDe(ruta: string): PaginaSeo {
  const m = ruta.replace(/\\/g, "/").match(/\/(aviso-legal|privacidad|cookies|acusaciones|partidos|medios|metodologia|tribunales)\/index\.html$/);
  return (m?.[1] as PaginaSeo) ?? "index";
}

/** Sustituye <!--SEO--> por título, descripción, canónica, Open Graph, tarjeta de X y JSON-LD */
function seo(): Plugin {
  return {
    name: "seo",
    transformIndexHtml(html, ctx) {
      const pagina = paginaDe(ctx.filename);
      const m = META[pagina];
      const url = SITIO + m.ruta;
      const imagen = `${SITIO}/og.png`;
      const etiquetas = [
        `<title>${esc(m.titulo)}</title>`,
        `<meta name="description" content="${esc(m.descripcion)}">`,
        `<link rel="canonical" href="${url}">`,
        `<meta name="author" content="${esc(AUTOR.nombre)}">`,
        `<meta name="robots" content="index, follow, max-image-preview:large">`,
        `<meta name="theme-color" content="#f6f6f4" media="(prefers-color-scheme: light)">`,
        `<meta name="theme-color" content="#111111" media="(prefers-color-scheme: dark)">`,
        `<link rel="icon" href="/favicon.svg" type="image/svg+xml">`,
        `<link rel="alternate" type="application/rss+xml" title="Últimas noticias de corrupción" href="${SITIO}/ultimas-noticias/feed.xml">`,
        `<meta property="og:type" content="website">`,
        `<meta property="og:site_name" content="${esc(NOMBRE)}">`,
        `<meta property="og:locale" content="es_ES">`,
        `<meta property="og:title" content="${esc(m.titulo)}">`,
        `<meta property="og:description" content="${esc(m.descripcion)}">`,
        `<meta property="og:url" content="${url}">`,
        `<meta property="og:image" content="${imagen}">`,
        `<meta property="og:image:width" content="1200">`,
        `<meta property="og:image:height" content="630">`,
        `<meta property="og:image:alt" content="${esc(NOMBRE)}: la corrupción en la prensa española desde 2019">`,
        `<meta name="twitter:card" content="summary_large_image">`,
        `<meta name="twitter:title" content="${esc(m.titulo)}">`,
        `<meta name="twitter:description" content="${esc(m.descripcion)}">`,
        `<meta name="twitter:image" content="${imagen}">`,
        ...(pagina === "index"
          ? jsonLdPortada().map((d) => `<script type="application/ld+json">${JSON.stringify(d).replace(/</g, "\\u003c")}</script>`)
          : []),
      ];
      return html.replace("<!--SEO-->", etiquetas.join("\n"));
    },
  };
}

// Una entrada por página (como isbtccheap): la portada, tribunales, partidos, medios, quién acusa a quién, metodología y las tres legales.
// La compilación va a ../web, la carpeta que sirve FastAPI (corrupcion/api.py).
// La segunda pasada (--ssr) genera el renderizador que usa scripts/prerender.mjs
export default defineConfig(({ isSsrBuild }) => ({
  plugins: [react(), tailwindcss(), seo()],
  build: isSsrBuild
    ? { outDir: resolve(aqui, ".ssr"), emptyOutDir: true }
    : {
        outDir: resolve(aqui, "../web"),
        emptyOutDir: true,
        rollupOptions: {
          input: {
            index: resolve(aqui, "index.html"),
            "aviso-legal": resolve(aqui, "aviso-legal/index.html"),
            privacidad: resolve(aqui, "privacidad/index.html"),
            cookies: resolve(aqui, "cookies/index.html"),
            acusaciones: resolve(aqui, "acusaciones/index.html"),
            partidos: resolve(aqui, "partidos/index.html"),
            medios: resolve(aqui, "medios/index.html"),
            metodologia: resolve(aqui, "metodologia/index.html"),
            tribunales: resolve(aqui, "tribunales/index.html"),
          },
        },
      },
  // En desarrollo (npm run dev) la API la sirve uvicorn: python cli.py servir
  server: { proxy: { "/api": "http://127.0.0.1:8000" } },
}));
