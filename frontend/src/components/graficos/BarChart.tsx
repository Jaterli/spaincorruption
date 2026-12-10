import { escalaY, indicesEjeX } from "../../lib/escala";
import { etiquetaPeriodo, num } from "../../lib/formato";
import { useAncho } from "../../lib/useAncho";
import { useTooltip, type FilaTip } from "../Tooltip";

interface Props<T extends { periodo: string }> {
  datos: T[];
  valor: (d: T) => number;
  nombre: string;
  filasTip: (d: T) => FilaTip[];
  alto?: number;
  fmt?: (v: number) => string;
  alPulsar?: (d: T) => void;
}

const M = { t: 14, r: 44, b: 26, l: 40 };

/** Barras con esquinas superiores redondeadas; cada periodo tiene una zona de pulsación más ancha que la barra */
export function BarChart<T extends { periodo: string }>({ datos, valor, nombre, filasTip, alto = 200, fmt = (v) => num(v), alPulsar }: Props<T>) {
  const [ref, ancho] = useAncho<HTMLDivElement>();
  const tooltip = useTooltip();
  const W = Math.max(ancho, 280), H = alto, n = datos.length;
  const iw = W - M.l - M.r, ih = H - M.t - M.b;
  const { tope, ticks } = escalaY(Math.max(...datos.map(valor), 0));
  const y = (v: number) => M.t + ih - (v / tope) * ih;
  const paso = iw / Math.max(n, 1), hueco = 2, anchoBarra = Math.max(1, paso - hueco);

  return (
    <div ref={ref} className="grafico">
      {ancho > 0 && n > 0 && (
        <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label={`${nombre}: ${n} periodos`}>
          {ticks.map((t) => (
            <g key={t}>
              <line x1={M.l} x2={W - M.r} y1={y(t)} y2={y(t)} className={t === 0 ? "stroke-eje" : "stroke-rejilla"} />
              <text x={M.l - 6} y={y(t) + 4} textAnchor="end">{fmt(t)}</text>
            </g>
          ))}
          {datos.map((d, i) => {
            const v = valor(d) || 0;
            const x0 = M.l + paso * i + hueco / 2, y0 = y(0), y1 = y(v);
            const r = Math.min(4, anchoBarra / 2, y0 - y1);
            const mostrar = (p: { clientX: number; clientY: number }) => tooltip.mostrar(p, etiquetaPeriodo(d.periodo, true), filasTip(d));
            return (
              <g key={d.periodo}>
                {v > 0 && (
                  <path className="fill-serie"
                    d={`M${x0},${y0}V${y1 + r}Q${x0},${y1} ${x0 + r},${y1}H${x0 + anchoBarra - r}Q${x0 + anchoBarra},${y1} ${x0 + anchoBarra},${y1 + r}V${y0}Z`} />
                )}
                <rect x={M.l + paso * i} y={M.t} width={paso} height={ih} className="zona" tabIndex={n <= 40 ? 0 : -1}
                  onPointerMove={mostrar} onPointerLeave={tooltip.ocultar}
                  onFocus={(ev) => { const b = ev.currentTarget.getBoundingClientRect(); mostrar({ clientX: b.right, clientY: b.top + 20 }); }}
                  onBlur={tooltip.ocultar}
                  onClick={alPulsar ? () => alPulsar(d) : undefined} />
              </g>
            );
          })}
          {indicesEjeX(datos.map((d) => d.periodo), iw).map((i) => (
            <text key={i} x={M.l + paso * i + paso / 2} y={H - 6} textAnchor="middle">
              {datos[i].periodo.length === 7 && datos[i].periodo.endsWith("-01") ? datos[i].periodo.slice(0, 4) : etiquetaPeriodo(datos[i].periodo)}
            </text>
          ))}
        </svg>
      )}
    </div>
  );
}
