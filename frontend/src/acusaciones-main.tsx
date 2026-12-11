import { StrictMode } from "react";
import { createRoot, hydrateRoot } from "react-dom/client";
import { AcusacionesApp } from "./acusaciones/AcusacionesApp";
import "./styles.css";

const raiz = document.getElementById("root")!;
const app = <StrictMode><AcusacionesApp /></StrictMode>;
if (raiz.hasChildNodes()) hydrateRoot(raiz, app);
else createRoot(raiz).render(app);
