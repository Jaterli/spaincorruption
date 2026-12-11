import type { ReactNode } from "react";
import { num } from "../../lib/formato";
import { useTooltip } from "../Tooltip";

export interface Categoria { clave: string; nombre: string; detalle?: string; tono: number | null }

interface Props {
  filas: { clave: string; etiqueta: ReactNode; nombre: string; valores: Record<string, number> }[];
  categorias: Categoria[];
}

/**
 * Barras horizontales apiladas al 100 %, una por fila. Categorías ordinales en una sola
 * tonalidad (el gris grafito de la web, de claro a oscuro); tono null = segmento hueco (lo que
 * queda fuera de la escala, p. ej. «absolución o archivo»). 2 px de separación entre
 * segmentos; el porcentaje va dentro solo si cabe.
 */
export function BarrasApiladas({ filas, categorias }: Props) {
  const tooltip = useTooltip();
  const estilo = (c: Categoria) =>
    c.tono == null
      ? { background: "var(--surface-1)", boxShadow: "inset 0 0 0 1px var(--axis)", color: "var(--text-primary)" }
      : { background: `color-mix(in srgb, var(--series-1) ${c.tono}%, var(--surface-1))`, color: c.tono > 68 ? "var(--surface-1)" : "var(--text-primary)" };
  return (
    <div>
      <ul className="mb-3 flex list-none flex-wrap gap-x-4 gap-y-1 p-0 text-xs text-texto-2" aria-label="Leyenda">
        {categorias.map((c) => (
          <li key={c.clave} className="flex items-center gap-1.5">
            <span className="inline-block size-3 rounded-sm" style={estilo(c)} />{c.nombre}
          </li>
        ))}
      </ul>
      <div className="space-y-1.5">
        {filas.map((f) => {
          const total = categorias.reduce((s, c) => s + (f.valores[c.clave] ?? 0), 0);
          return (
            <div key={f.clave} className="grid grid-cols-[110px_1fr_56px] items-center gap-2 text-[13px]">
              <div className="whitespace-nowrap">{f.etiqueta}</div>
              <div className="flex h-7 gap-[2px]" role="img"
                aria-label={`${f.nombre}: ${categorias.map((c) => `${c.nombre} ${num((100 * (f.valores[c.clave] ?? 0)) / (total || 1))} %`).join(", ")}`}>
                {categorias.map((c) => {
                  const v = f.valores[c.clave] ?? 0;
                  if (!v) return null;
                  const pct = (100 * v) / total;
                  return (
                    <div key={c.clave} style={{ ...estilo(c), width: `${pct}%` }}
                      className="flex min-w-[2px] items-center justify-center overflow-hidden text-[11px] tabular-nums first:rounded-l last:rounded-r"
                      onMouseMove={(e) => tooltip.mostrar(e, `${f.nombre} · ${c.nombre}`, [[`${num(pct, 1)} %`, "de sus casos"], [num(v), `casos de ${num(total)}`]])}
                      onMouseLeave={tooltip.ocultar}>
                      {pct >= 9 ? `${num(pct)} %` : ""}
                    </div>
                  );
                })}
              </div>
              <div className="text-right tabular-nums text-texto-2">{num(total)}</div>
            </div>
          );
        })}
      </div>
    </div>
  );
}
