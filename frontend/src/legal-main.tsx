import { StrictMode } from "react";
import { createRoot, hydrateRoot } from "react-dom/client";
import type { PaginaLegal } from "./components/Pie";
import { LegalApp } from "./legal/LegalApp";
import "./styles.css";

const raiz = document.getElementById("root")!;
const app = <StrictMode><LegalApp pagina={raiz.dataset.pagina as PaginaLegal} /></StrictMode>;
if (raiz.hasChildNodes()) hydrateRoot(raiz, app);
else createRoot(raiz).render(app);
