import { useEffect, useRef } from "react";

/**
 * Llama a `cargar` al montar y luego cada `ms` mientras la pestaña está visible. Si estaba en
 * segundo plano y al volver ya ha pasado el intervalo, recarga en ese momento (no se acumulan
 * peticiones con la pestaña oculta).
 */
export function useRefresco(cargar: () => void, ms: number) {
  const ultima = useRef(0);
  const fn = useRef(cargar);
  fn.current = cargar;
  useEffect(() => {
    const ejecutar = () => { ultima.current = Date.now(); fn.current(); };
    ejecutar();
    const reloj = setInterval(() => { if (document.visibilityState === "visible") ejecutar(); }, ms);
    const alVolver = () => { if (document.visibilityState === "visible" && Date.now() - ultima.current >= ms) ejecutar(); };
    document.addEventListener("visibilitychange", alVolver);
    return () => { clearInterval(reloj); document.removeEventListener("visibilitychange", alVolver); };
  }, [ms]);
}
