import { Spinner } from "../components/Panel";
import type { Estado, Granularidad, PuntoSerie, Resumen } from "../lib/tipos";
import { etiquetaPeriodo, num } from "../lib/formato";

export function Cabecera({ estado }: { estado: Estado | null }) {
  const fecha = estado?.ultima_actualizacion
    ? new Date(estado.ultima_actualizacion).toLocaleString("es-ES", { dateStyle: "long", timeStyle: "short" })
    : null;
  const texto = fecha
    ? `Datos actualizados el ${fecha}. Se actualizan automáticamente cada día.`
    : estado?.estado === "actualizando" ? "Descargando datos por primera vez…" : "";
  return (
    <header>
      {/* El nombre de la web ya está en el menú: el título dice qué mide */}
      <h1 className="mb-1 text-[24px]/tight font-bold tracking-tight sm:text-[28px]">Cuánta corrupción publica la prensa española, mes a mes</h1>
      <p className="mb-3 text-texto-2">
        Casos y su gravedad, partidos implicados, enfoque de cada medio y comparación con los datos del CGPJ, desde 2019.
      </p>
      {texto && <p className="m-0 text-xs text-texto-2">{texto}</p>}
    </header>
  );
}

export const FUENTES = [
  ["", "Todas"], ["gkg", "GDELT (ficheros GKG)"], ["gdelt", "GDELT (API)"], ["rss", "RSS de medios españoles"], ["guardian", "The Guardian"],
] as const;

interface FiltrosProps {
  granularidad: Granularidad;
  fuente: string;
  onGranularidad: (g: Granularidad) => void;
  onFuente: (f: string) => void;
}

export function Filtros({ granularidad, fuente, onGranularidad, onFuente }: FiltrosProps) {
  return (
    <div className="mt-3 mb-[18px] flex flex-wrap items-end gap-4" role="group" aria-label="Filtros de los datos históricos">
      <Campo etiqueta="Periodo">
        <select value={granularidad} onChange={(e) => onGranularidad(e.target.value as Granularidad)}>
          <option value="mes">Mensual</option>
          <option value="anio">Anual</option>
        </select>
      </Campo>
      <Campo etiqueta="Fuente">
        <select value={fuente} onChange={(e) => onFuente(e.target.value)}>
          {FUENTES.map(([v, t]) => <option key={v} value={v}>{t}</option>)}
        </select>
      </Campo>
    </div>
  );
}

export const Campo = ({ etiqueta, children, className = "" }: { etiqueta: string; children: React.ReactNode; className?: string }) => (
  <label className={`flex flex-col gap-1 text-xs text-texto-2 ${className}`}>{etiqueta}{children}</label>
);

/** Las cifras clave mientras llegan: los mismos recuadros, con el indicador de carga */
export const KpisCargando = () => (
  <section className="mb-4 grid grid-cols-2 gap-3 sm:grid-cols-[repeat(auto-fit,minmax(190px,1fr))]" aria-busy="true">
    {[0, 1, 2, 3].map((i) => (
      <div key={i} className="flex h-[74px] items-center justify-center rounded-[10px] bg-superficie-1">
        <Spinner tam={22} />
      </div>
    ))}
    <span className="sr-only" role="status">Cargando las cifras…</span>
  </section>
);

/** Cifras clave sobre los paneles */
export function Kpis({ resumen, serie, enCurso }: { resumen: Resumen; serie: PuntoSerie[]; enCurso: PuntoSerie | null }) {
  const ult = [...serie].reverse().find((d) => d.carga > 0);
  const tarjetas: [string, string][] = [
    [num(resumen.total), "noticias descargadas"],
    [num(resumen.historias), "casos de corrupción distintos"],
    [ult ? num(ult.indice) : "–", ult ? `índice en ${etiquetaPeriodo(ult.periodo, true)}` : "índice del último periodo"],
    ...(enCurso ? [[num(enCurso.historias), `casos en ${etiquetaPeriodo(enCurso.periodo, true)} (en curso)`] as [string, string]] : []),
    [resumen.desde && resumen.hasta ? `${resumen.desde.slice(0, 4)}–${resumen.hasta.slice(0, 4)}` : "–", "años cubiertos"],
  ];
  return (
    <section className="mb-4 grid grid-cols-2 gap-3 sm:grid-cols-[repeat(auto-fit,minmax(190px,1fr))]">
      {tarjetas.map(([v, l]) => (
        <div key={l} className="rounded-[10px] bg-superficie-1 px-4 py-3.5">
          <div className="text-[22px]/tight font-[650] tabular-nums sm:text-[28px]/tight">{v}</div>
          <div className="text-xs text-texto-2">{l}</div>
        </div>
      ))}
    </section>
  );
}
