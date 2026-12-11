import { num, signo } from "../../lib/formato";
import { colorPartido } from "../../lib/partidos";
import type { Medio } from "../../lib/tipos";
import { useAncho } from "../../lib/useAncho";
import { useTooltip } from "../Tooltip";

const FILA = 22;

/** Un punto por medio sobre el eje PSOE ← 0 → PP, con su margen de error del 95 %.
 *  Color del partido hacia el que se inclina solo si la diferencia supera el margen */
export function EnfoqueChart({ medios, alPulsar }: { medios: Medio[]; alPulsar?: (m: Medio) => void }) {
  const [ref, ancho] = useAncho<HTMLDivElement>();
  const tooltip = useTooltip();
  const W = Math.max(ancho, 320);
  // En pantallas estrechas: margen izquierdo menor, nombres de medio recortados y rótulos cortos
  const estrecho = W < 480;
  const m = { t: 34, r: estrecho ? 44 : 56, b: 10, l: estrecho ? 104 : Math.min(190, Math.max(120, W * 0.26)) };
  const nombre = (s: string) => (estrecho && s.length > 17 ? s.slice(0, 16) + "…" : s);
  const H = m.t + medios.length * FILA + m.b;
  const ext = Math.max(10, Math.ceil(Math.max(...medios.map((d) => Math.abs(d.inclinacion) + d.margen)) / 10) * 10);
  const iw = W - m.l - m.r;
  const x = (v: number) => m.l + ((v + ext) / (2 * ext)) * iw;
  const ticks = [-ext, -ext / 2, 0, ext / 2, ext];
  const partido = (d: Medio, p: string) =>
    d.partidos[p] ? `${num(d.partidos[p].obs, 1)} % (esperado ${num(d.partidos[p].esp, 1)} %)` : "–";

  return (
    <div ref={ref} className="grafico">
      {ancho > 0 && (
        <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label={`Enfoque de ${medios.length} medios entre PSOE y PP`}>
          {ticks.map((v) => (
            <g key={v}>
              <line x1={x(v)} x2={x(v)} y1={m.t - 6} y2={H - m.b} className={v === 0 ? "stroke-eje" : "stroke-rejilla"} />
              <text x={x(v)} y={m.t - 10} textAnchor="middle">{v === 0 ? "0" : signo(v, 0)}</text>
            </g>
          ))}
          <text x={m.l} y={12} className="etiqueta fill-psoe">{estrecho ? "← PSOE" : "← más sobre el PSOE"}</text>
          <text x={W - m.r} y={12} textAnchor="end" className="etiqueta fill-pp">{estrecho ? "PP →" : "más sobre el PP →"}</text>

          {medios.map((d, i) => {
            const y = m.t + i * FILA + FILA / 2;
            const claro = Math.abs(d.inclinacion) > d.margen;
            const lado = d.inclinacion > 0 ? "pp" : "psoe";
            const mostrar = (p: { clientX: number; clientY: number }) =>
              tooltip.mostrar(p, d.medio, [
                [`${signo(d.inclinacion)} ± ${num(d.margen, 1)}`, "puntos (PP − PSOE)"],
                [partido(d, "PP"), "implican al PP", colorPartido("PP")],
                [partido(d, "PSOE"), "implican al PSOE", colorPartido("PSOE")],
                [num(d.noticias), "noticias de corrupción"],
              ]);
            return (
              <g key={d.medio}>
                <text x={m.l - 10} y={y + 4} textAnchor="end" className="fill-texto text-xs">{nombre(d.medio)}</text>
                <line x1={x(Math.max(-ext, d.inclinacion - d.margen))} x2={x(Math.min(ext, d.inclinacion + d.margen))}
                  y1={y} y2={y} className="stroke-texto-2 stroke-[1.5] opacity-70 [stroke-linecap:round]" />
                <circle cx={x(d.inclinacion)} cy={y} r={4.5}
                  className={claro ? (lado === "pp" ? "fill-pp stroke-superficie-1 stroke-2" : "fill-psoe stroke-superficie-1 stroke-2")
                    : "fill-superficie-1 stroke-texto-2 stroke-[1.5]"} />
                <text x={W - m.r + 8} y={y + 4} className={claro ? (lado === "pp" ? "fill-pp" : "fill-psoe") : ""}>{signo(d.inclinacion)}</text>
                <rect x={0} y={y - FILA / 2} width={W} height={FILA} tabIndex={0} className="zona hover:fill-serie-suave"
                  onPointerMove={mostrar} onPointerLeave={tooltip.ocultar} onBlur={tooltip.ocultar}
                  onClick={alPulsar && (() => alPulsar(d))} onKeyDown={alPulsar && ((ev) => { if (ev.key === "Enter") alPulsar(d); })}
                  onFocus={(ev) => {
                    const r = ev.currentTarget.getBoundingClientRect();
                    mostrar({ clientX: r.left + (x(d.inclinacion) / W) * r.width, clientY: r.top });
                  }} />
              </g>
            );
          })}
        </svg>
      )}
    </div>
  );
}
