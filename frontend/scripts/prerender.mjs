// Inserta el HTML prerenderizado de cada página en su <div id="root"> de ../web.
// Lo ejecuta «npm run build» tras las dos compilaciones de Vite (la normal y la --ssr)
import { readFileSync, rmSync, writeFileSync } from "node:fs";
import { fileURLToPath, pathToFileURL } from "node:url";

const raiz = (p) => fileURLToPath(new URL(`../${p}`, import.meta.url));
const { renderizar } = await import(pathToFileURL(raiz(".ssr/prerender.js")).href);

for (const [pagina, fichero] of [["index", "index.html"], ["tribunales", "tribunales/index.html"], ["partidos", "partidos/index.html"], ["medios", "medios/index.html"], ["metodologia", "metodologia/index.html"], ["acusaciones", "acusaciones/index.html"], ["aviso-legal", "aviso-legal/index.html"],
  ["privacidad", "privacidad/index.html"], ["cookies", "cookies/index.html"]]) {
  const ruta = raiz(`../web/${fichero}`);
  const html = readFileSync(ruta, "utf8");
  const nuevo = html.replace(/(<div id="root"[^>]*>)(<\/div>)/, (_, abre, cierra) => abre + renderizar(pagina) + cierra);
  if (nuevo === html) throw new Error(`${fichero}: no encuentro <div id="root"></div>`);
  writeFileSync(ruta, nuevo);
  console.log(`prerenderizada ${fichero}`);
}
rmSync(raiz(".ssr"), { recursive: true, force: true });
