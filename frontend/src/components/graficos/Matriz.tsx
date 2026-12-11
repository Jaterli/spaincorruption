import type { CSSProperties } from "react";
import { num } from "../../lib/formato";
import { useTooltip, type FilaTip } from "../Tooltip";

interface Props {
  filas: string[];
  columnas: string[];
  valor: (fila: string, col: string) => number;
  /** Totales al margen (fila y columna «Total») */
  totalFila: (fila: string) => number;
  totalColumna: (col: string) => number;
  etiqueta: (v: string) => React.ReactNode;
  titulo: (fila: string, col: string) => string;
  filasTip: (fila: string, col: string) => FilaTip[];
  /** Celda seleccionada y qué hacer al pulsar una */
  seleccion?: { fila: string; col: string } | null;
  alPulsar?: (fila: string, col: string) => void;
  cabeceraFilas: string;
  cabeceraColumnas: string;
}

/**
 * Matriz de calor: una sola tonalidad (el gris grafito de la web), de la superficie al color
 * pleno, con escala de raíz cuadrada para que el par dominante no apague el resto. El texto
 * pasa al color de la superficie cuando el fondo es oscuro (o claro, en el tema oscuro).
 */
export function Matriz({ filas, columnas, valor, totalFila, totalColumna, etiqueta, titulo, filasTip, seleccion, alPulsar, cabeceraFilas, cabeceraColumnas }: Props) {
  const tooltip = useTooltip();
  const max = Math.max(1, ...filas.flatMap((f) => columnas.map((c) => valor(f, c))));
  const tono = (v: number) => (v ? 8 + 92 * Math.sqrt(v / max) : 0);
  const estilo = (v: number): CSSProperties => {
    const p = tono(v);
    return p
      ? { background: `color-mix(in srgb, var(--series-1) ${p.toFixed(0)}%, var(--surface-1))`, color: p > 68 ? "var(--surface-1)" : "var(--text-primary)" }
      : {};
  };
  return (
    <div className="overflow-x-auto">
      <table className="!w-auto border-separate border-spacing-[2px] text-[13px]">
        <thead>
          <tr>
            <th className="!border-0 align-bottom text-[11px] font-normal">{cabeceraFilas} ↓ · {cabeceraColumnas} →</th>
            {columnas.map((c) => <th key={c} className="!border-0 px-1 text-center align-bottom whitespace-nowrap">{etiqueta(c)}</th>)}
            <th className="!border-0 pl-3 text-right align-bottom">Total</th>
          </tr>
        </thead>
        <tbody>
          {filas.map((f) => (
            <tr key={f}>
              <th scope="row" className="!border-0 pr-3 whitespace-nowrap">{etiqueta(f)}</th>
              {columnas.map((c) => {
                const v = valor(f, c);
                const elegida = seleccion?.fila === f && seleccion?.col === c;
                return (
                  <td key={c} className="!border-0 !p-0">
                    <button type="button" disabled={!v}
                      aria-label={`${titulo(f, c)}: ${num(v)}`} aria-pressed={elegida}
                      onClick={() => alPulsar?.(f, c)}
                      onMouseMove={(e) => v && tooltip.mostrar(e, titulo(f, c), filasTip(f, c))}
                      onMouseLeave={tooltip.ocultar}
                      onFocus={(e) => { const r = e.currentTarget.getBoundingClientRect(); tooltip.mostrar({ clientX: r.right, clientY: r.top }, titulo(f, c), filasTip(f, c)); }}
                      onBlur={tooltip.ocultar}
                      style={estilo(v)}
                      className={`block h-9 w-[58px] rounded text-center tabular-nums transition-shadow ${v ? "cursor-pointer" : "cursor-default text-eje"} ${elegida ? "ring-2 ring-texto ring-offset-1 ring-offset-superficie-1" : ""} focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-texto`}>
                      {v ? num(v) : "·"}
                    </button>
                  </td>
                );
              })}
              <td className="!border-0 pl-3 text-right font-semibold tabular-nums">{num(totalFila(f))}</td>
            </tr>
          ))}
          <tr>
            <th scope="row" className="!border-0 pr-3 pt-1.5">Total</th>
            {columnas.map((c) => <td key={c} className="!border-0 pt-1.5 text-center font-semibold tabular-nums">{num(totalColumna(c))}</td>)}
            <td className="!border-0" />
          </tr>
        </tbody>
      </table>
    </div>
  );
}
