import { useState, type KeyboardEvent, type MouseEvent } from "react";
import { escalaY, indicesEjeX } from "../../lib/escala";
import { etiquetaPeriodo, num } from "../../lib/formato";
import { useAncho } from "../../lib/useAncho";
import { useTooltip, type FilaTip } from "../Tooltip";
import { SinDatos } from "./SinDatos";

export interface Banda { desde: string; hasta: string; nombre: string; titulo?: string }

interface Props<T extends { periodo: string }> {
  datos: T[];
  valor: (d: T) => number | null | undefined;
  nombre: string;
  filasTip: (d: T) => FilaTip[];
  alto?: number;
  fmt?: (v: number) => string;
  /** Línea de referencia (p. ej. 100 = media) */
  referencia?: number;
  /** Escala común entre varios gráficos (los de los partidos) */
  maxY?: number;
  bandas?: Banda[];
  alPulsar?: (d: T) => void;
}

const M = { t: 14, r: 44, b: 26, l: 40 };

/** Línea con área, etiquetas del máximo y del último valor, y una cruz que sigue al puntero */
export function LineChart<T extends { periodo: string }>(props: Props<T>) {
  const [ref, ancho] = useAncho<HTMLDivElement>();
  const hayDatos = props.datos.some((d) => props.valor(d) != null);
  return (
    <div ref={ref} className="grafico">
      {!hayDatos ? <SinDatos /> : ancho > 0 && <Dibujo {...props} W={Math.max(ancho, 280)} />}
    </div>
  );
}

function Dibujo<T extends { periodo: string }>({
  datos, valor, nombre, filasTip, alto = 260, fmt = (v) => num(v), referencia, maxY, bandas = [], alPulsar, W,
}: Props<T> & { W: number }) {
  const tooltip = useTooltip();
  const [activo, setActivo] = useState<number | null>(null);
  const H = alto, n = datos.length;
  const iw = W - M.l - M.r, ih = H - M.t - M.b;
  const vals = datos.map(valor).filter((v): v is number => v != null);
  const { tope, ticks } = escalaY(maxY ?? Math.max(...vals, 0));
  const x = (i: number) => M.l + (n === 1 ? iw / 2 : (i / (n - 1)) * iw);
  const y = (v: number) => M.t + ih - (v / tope) * ih;

  // Tramos continuos: los huecos (null) cortan la línea
  const tramos: [number, number][][] = [];
  let tramo: [number, number][] = [];
  datos.forEach((d, i) => {
    const v = valor(d);
    if (v == null) { if (tramo.length) tramos.push(tramo); tramo = []; }
    else tramo.push([x(i), y(v)]);
  });
  if (tramo.length) tramos.push(tramo);

  // Etiquetas directas: máximo y último valor
  const validos = datos.map((d, i) => [valor(d), i] as const).filter((p): p is readonly [number, number] => p[0] != null);
  const [vmax, imax] = validos.reduce((a, b) => (b[0] > a[0] ? b : a));
  const [vult, iult] = validos[validos.length - 1];
  const marcas: [number, number, string][] = [[imax, vmax, "máx. "]];
  if (iult !== imax) marcas.push([iult, vult, ""]);

  // Bandas: de la mitad del periodo anterior a la del siguiente
  const pos = new Map(datos.map((d, i) => [d.periodo, i]));
  const limitar = (px: number) => Math.min(Math.max(px, M.l), W - M.r);
  const rects = bandas.flatMap((b, k) => {
    const i0 = pos.get(b.desde) ?? (b.desde < datos[0].periodo ? 0 : null);
    const i1 = pos.get(b.hasta) ?? (b.hasta > datos[n - 1].periodo ? n - 1 : null);
    if (i0 == null || i1 == null || i1 < i0) return [];
    const x0 = i0 === 0 ? M.l : limitar(x(i0 - 0.5)), x1 = i1 === n - 1 ? W - M.r : limitar(x(i1 + 0.5));
    return [{ ...b, x0, x1, k }];
  });

  const mostrar = (i: number, punto?: { clientX: number; clientY: number }, svg?: SVGSVGElement | null) => {
    setActivo(i);
    let p = punto;
    if (!p && svg) {
      const r = svg.getBoundingClientRect();
      p = { clientX: r.left + (x(i) / W) * r.width, clientY: r.top + 20 };
    }
    if (p) tooltip.mostrar(p, etiquetaPeriodo(datos[i].periodo, true), filasTip(datos[i]));
  };
  const indiceDe = (ev: MouseEvent<SVGRectElement>) => {
    const r = ev.currentTarget.ownerSVGElement!.getBoundingClientRect();
    const px = ((ev.clientX - r.left) / r.width) * W;
    return Math.max(0, Math.min(n - 1, Math.round(((px - M.l) / iw) * (n - 1))));
  };
  const teclado = (ev: KeyboardEvent<SVGRectElement>) => {
    const actual = activo ?? n - 1;
    const svg = ev.currentTarget.ownerSVGElement;
    if (ev.key === "ArrowLeft") mostrar(Math.max(0, actual - 1), undefined, svg);
    else if (ev.key === "ArrowRight") mostrar(Math.min(n - 1, actual + 1), undefined, svg);
    else if (ev.key === "Enter" && alPulsar) alPulsar(datos[actual]);
    else return;
    ev.preventDefault();
  };
  const vActivo = activo != null ? valor(datos[activo]) : null;

  return (
    <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label={`${nombre}: ${n} periodos`}>
      {rects.map((b) => (
        <g key={b.nombre}>
          <rect x={b.x0} y={M.t} width={Math.max(0, b.x1 - b.x0)} height={ih}
            className={b.k % 2 ? "fill-none" : "pointer-events-none fill-texto/[.045]"}>
            <title>{b.titulo ?? b.nombre}</title>
          </rect>
          {b.x1 - b.x0 > 70 && <text x={b.x0 + 6} y={M.t + 12} className="text-[10px] tracking-wide">{b.nombre}</text>}
        </g>
      ))}

      {ticks.map((t) => (
        <g key={t}>
          <line x1={M.l} x2={W - M.r} y1={y(t)} y2={y(t)} className={t === 0 ? "stroke-eje" : "stroke-rejilla"} />
          <text x={M.l - 6} y={y(t) + 4} textAnchor="end">{fmt(t)}</text>
        </g>
      ))}

      {referencia != null && referencia <= tope && (
        <>
          <line x1={M.l} x2={W - M.r} y1={y(referencia)} y2={y(referencia)} className="stroke-texto-2 [stroke-dasharray:3_3]" />
          <text x={W - M.r + 4} y={y(referencia) + 14}>media</text>
        </>
      )}

      {tramos.map((t, k) => {
        const d = t.map((p, i) => `${i ? "L" : "M"}${p[0].toFixed(1)},${p[1].toFixed(1)}`).join("");
        return (
          <g key={k}>
            <path d={`${d}L${t[t.length - 1][0]},${y(0)}L${t[0][0]},${y(0)}Z`} className="fill-serie-suave" />
            <path d={d} className="fill-none stroke-serie stroke-2 [stroke-linecap:round] [stroke-linejoin:round]" />
            {t.length === 1 && <circle cx={t[0][0]} cy={t[0][1]} r={4} className="fill-serie stroke-superficie-1 stroke-2" />}
          </g>
        );
      })}

      {marcas.map(([i, v, pre]) => (
        <g key={i}>
          <circle cx={x(i)} cy={y(v)} r={4} className="fill-serie stroke-superficie-1 stroke-2" />
          <text x={Math.min(Math.max(x(i), M.l + 30), W - M.r - 4)} y={y(v) - 9}
            textAnchor={x(i) > W - M.r - 30 ? "end" : "middle"} className="etiqueta">{pre}{fmt(v)}</text>
        </g>
      ))}

      {indicesEjeX(datos.map((d) => d.periodo), iw).map((i) => (
        <text key={i} x={x(i)} y={H - 6} textAnchor="middle">
          {datos[i].periodo.length === 7 && datos[i].periodo.endsWith("-01") ? datos[i].periodo.slice(0, 4) : etiquetaPeriodo(datos[i].periodo)}
        </text>
      ))}

      {activo != null && (
        <>
          <line x1={x(activo)} x2={x(activo)} y1={M.t} y2={M.t + ih} className="stroke-texto-2" />
          {vActivo != null && <circle cx={x(activo)} cy={y(vActivo)} r={5} className="fill-serie stroke-superficie-1 stroke-2" />}
        </>
      )}

      <rect x={M.l - 6} y={0} width={iw + 12} height={H} tabIndex={0} className="zona"
        onPointerMove={(ev) => mostrar(indiceDe(ev), ev)}
        onPointerLeave={() => { setActivo(null); tooltip.ocultar(); }}
        onFocus={(ev) => mostrar(activo ?? n - 1, undefined, ev.currentTarget.ownerSVGElement)}
        onBlur={() => { setActivo(null); tooltip.ocultar(); }}
        onKeyDown={teclado}
        onClick={alPulsar ? (ev) => alPulsar(datos[indiceDe(ev)]) : undefined} />
    </svg>
  );
}
