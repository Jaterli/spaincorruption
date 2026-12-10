import { useRef, useState } from "react";
import { useEfectoDeDiseño } from "./efecto";

/** Ancho en píxeles de un elemento, al día con los cambios de tamaño. 0 hasta que se mide */
export function useAncho<T extends HTMLElement>() {
  const ref = useRef<T>(null);
  const [ancho, setAncho] = useState(0);
  useEfectoDeDiseño(() => {
    const el = ref.current;
    if (!el) return;
    setAncho(el.clientWidth);
    const ro = new ResizeObserver(([e]) => setAncho(Math.round(e.contentRect.width)));
    ro.observe(el);
    return () => ro.disconnect();
  }, []);
  return [ref, ancho] as const;
}
