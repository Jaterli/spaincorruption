import { StrictMode } from "react";
import { createRoot, hydrateRoot } from "react-dom/client";
import { TribunalesApp } from "./tribunales/TribunalesApp";
import "./styles.css";

const raiz = document.getElementById("root")!;
const app = <StrictMode><TribunalesApp /></StrictMode>;
if (raiz.hasChildNodes()) hydrateRoot(raiz, app);
else createRoot(raiz).render(app);
