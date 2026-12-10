import { createContext, useCallback, useContext, useMemo, useRef, useState, type CSSProperties, type ReactNode } from "react";
import { useEfectoDeDiseño } from "../lib/efecto";

/** Fila del cuadro: valor, etiqueta y clave (true = color de la serie; una cadena = ese color, en punto) */
export type FilaTip = [valor: string, etiqueta: string, clave?: boolean | string];

interface Punto { clientX: number; clientY: number }
interface Contenido { punto: Punto; titulo: string; filas: FilaTip[]; color?: string }

const Ctx = createContext<{ mostrar: (p: Punto, titulo: string, filas: FilaTip[], color?: string) => void; ocultar: () => void } | null>(null);

export function useTooltip() {
  const c = useContext(Ctx);
  if (!c) throw new Error("useTooltip fuera de TooltipProvider");
  return c;
}

/** Un único cuadro flotante para toda la página, que se coloca junto al puntero sin salirse de la ventana */
export function TooltipProvider({ children }: { children: ReactNode }) {
  const [contenido, setContenido] = useState<Contenido | null>(null);
  const caja = useRef<HTMLDivElement>(null);
  const mostrar = useCallback((punto: Punto, titulo: string, filas: FilaTip[], color?: string) =>
    setContenido({ punto, titulo, filas, color }), []);
  const ocultar = useCallback(() => setContenido(null), []);
  const valor = useMemo(() => ({ mostrar, ocultar }), [mostrar, ocultar]);

  useEfectoDeDiseño(() => {
    const el = caja.current;
    if (!el || !contenido) return;
    const r = el.getBoundingClientRect();
    const { clientX, clientY } = contenido.punto;
    let x = clientX + 14, y = clientY + 14;
    if (x + r.width > innerWidth - 8) x = clientX - r.width - 14;
    if (y + r.height > innerHeight - 8) y = clientY - r.height - 14;
    el.style.left = `${x}px`;
    el.style.top = `${y}px`;
  }, [contenido]);

  return (
    <Ctx.Provider value={valor}>
      {children}
      {contenido && (
        <div ref={caja} role="status"
          className="pointer-events-none fixed z-10 min-w-[150px] rounded-lg border border-rejilla bg-superficie-1 px-2.5 py-2 text-xs text-texto shadow-[0_4px_16px_rgba(0,0,0,.12)]"
          style={contenido.color ? ({ "--series-1": contenido.color } as CSSProperties) : undefined}>
          <div className="mb-1 text-texto-2">{contenido.titulo}</div>
          {contenido.filas.map(([valor, etiqueta, clave], i) => (
            <div key={i} className="flex items-center gap-1.5">
              {clave === true && <span className="h-0.5 w-3 rounded-[1px] bg-serie" />}
              {typeof clave === "string" && <span className="size-2 rounded-full" style={{ background: clave }} />}
              <strong className="text-sm tabular-nums">{valor}</strong>
              <span>{etiqueta}</span>
            </div>
          ))}
        </div>
      )}
    </Ctx.Provider>
  );
}
