import { StrictMode } from "react";
import { createRoot, hydrateRoot } from "react-dom/client";
import { PartidosApp } from "./partidos/PartidosApp";
import "./styles.css";

const raiz = document.getElementById("root")!;
const app = <StrictMode><PartidosApp /></StrictMode>;
if (raiz.hasChildNodes()) hydrateRoot(raiz, app);
else createRoot(raiz).render(app);
