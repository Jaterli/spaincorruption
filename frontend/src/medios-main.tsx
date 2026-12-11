import { StrictMode } from "react";
import { createRoot, hydrateRoot } from "react-dom/client";
import { MediosApp } from "./medios/MediosApp";
import "./styles.css";

const raiz = document.getElementById("root")!;
const app = <StrictMode><MediosApp /></StrictMode>;
if (raiz.hasChildNodes()) hydrateRoot(raiz, app);
else createRoot(raiz).render(app);
