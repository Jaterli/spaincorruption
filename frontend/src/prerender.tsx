/**
 * Pinta cada página a HTML al compilar (scripts/prerender.mjs), para que los buscadores y las
 * vistas previas de las redes vean el contenido sin ejecutar JavaScript. En el navegador, React
 * reutiliza ese HTML (hydrateRoot) y después carga los datos.
 */
import { StrictMode } from "react";
import { renderToString } from "react-dom/server";
import { App } from "./App";
import type { PaginaLegal } from "./components/Pie";
import { LegalApp } from "./legal/LegalApp";

export function renderizar(pagina: "index" | PaginaLegal) {
  return renderToString(<StrictMode>{pagina === "index" ? <App /> : <LegalApp pagina={pagina} />}</StrictMode>);
}
