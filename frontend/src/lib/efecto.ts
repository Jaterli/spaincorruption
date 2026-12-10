import { useEffect, useLayoutEffect } from "react";

/** useLayoutEffect en el navegador; useEffect al prerenderizar en Node (allí no hay diseño que medir) */
export const useEfectoDeDiseño = typeof document !== "undefined" ? useLayoutEffect : useEffect;
