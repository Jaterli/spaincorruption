import { StrictMode } from "react";
import { createRoot, hydrateRoot } from "react-dom/client";
import { App } from "./App";
import "./styles.css";

const raiz = document.getElementById("root")!;
const app = <StrictMode><App /></StrictMode>;
// Con HTML prerenderizado (npm run build) se reutiliza; en desarrollo (npm run dev) llega vacío
if (raiz.hasChildNodes()) hydrateRoot(raiz, app);
else createRoot(raiz).render(app);
