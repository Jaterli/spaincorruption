import { StrictMode } from "react";
import { createRoot, hydrateRoot } from "react-dom/client";
import { MetodologiaApp } from "./metodologia/MetodologiaApp";
import "./styles.css";

const raiz = document.getElementById("root")!;
const app = <StrictMode><MetodologiaApp /></StrictMode>;
if (raiz.hasChildNodes()) hydrateRoot(raiz, app);
else createRoot(raiz).render(app);
