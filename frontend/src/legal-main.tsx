import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import type { PaginaLegal } from "./components/Pie";
import { LegalApp } from "./legal/LegalApp";
import "./styles.css";

const raiz = document.getElementById("root")!;
createRoot(raiz).render(
  <StrictMode>
    <LegalApp pagina={raiz.dataset.pagina as PaginaLegal} />
  </StrictMode>,
);
