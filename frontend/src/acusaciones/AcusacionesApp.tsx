import { useEffect, useRef, useState } from "react";
import { LineChart } from "../components/graficos/LineChart";
import { Matriz } from "../components/graficos/Matriz";
import { Aviso, Boton, CajaCargando, Nota, Panel, PanelCargando, Recargando } from "../components/Panel";
import { Pagina, Pie } from "../components/Pie";
import { Tabla } from "../components/Tabla";
import { TooltipProvider } from "../components/Tooltip";
import { api } from "../lib/api";
import { completar, num } from "../lib/formato";
import { colorPartido, nombrePartido, teñido } from "../lib/partidos";
import { MarcaPartido } from "../paneles/PartidosPanel";
import { TEXTOS } from "./textos";

const SIN = "Sin partido";
type Via = "nombrado" | "miembro" | "gobierno" | "sin_partido" | "desconocido";
interface Acusador { quien: string; partido: string | null; via: Via }
interface Resumen {
  anio: number | null; solo_nombrados: boolean;
  anios: number[];
  casos: number; con_origen: number; con_destino: number; con_par: number;
  vias: Partial<Record<Via, number>>;
  matriz: { origen: string; destino: string; casos: number }[];
  emitidas: Record<string, number>;
  recibidas: Record<string, number>;
  acusadores: { quien: string; partido: string; via: Via; casos: number; destinos: Record<string, number> }[];
}
interface Mes { periodo: string; titulares: number | null; pares: Record<string, number> }
interface Caso { fecha: string; titulo: string; url: string; medio: string; medios: number; acusadores: Acusador[]; destino: string[] }

export const VIAS: Record<Via, string> = {
  nombrado: "nombrado en el titular",
  miembro: "dirigente o cargo (deducido)",
  gobierno: "Gobierno que preside (deducido)",
  sin_partido: "sin partido",
  desconocido: "partido desconocido",
};

const MINIMO = 10;          // acusaciones para que un partido tenga fila propia
const MINIMO_COLUMNA = 20;  // y columna propia (como mucho MAX_COLUMNAS)
const MAX_COLUMNAS = 10;
const MAX_FILAS = 14;
const PARES = 6;            // pares en la evolución mensual
const POR_PAGINA = 20;

/** Filas y columnas: partidos con presencia suficiente, de más a menos; «Sin partido», al final */
function ejes(r: Resumen) {
  const orden = (t: Record<string, number>, min: number) => Object.keys(t).filter((p) => t[p] >= min).sort((a, b) => t[b] - t[a]);
  const filas = orden(r.emitidas, MINIMO).filter((p) => p !== SIN).slice(0, MAX_FILAS);
  if ((r.emitidas[SIN] ?? 0) >= MINIMO) filas.push(SIN);
  return { filas, columnas: orden(r.recibidas, MINIMO_COLUMNA).slice(0, MAX_COLUMNAS) };
}

const Etiqueta = ({ p }: { p: string }) =>
  p === SIN ? <span className="text-texto-2">Sin partido</span> : <span><MarcaPartido partido={p} />{nombrePartido(p)}</span>;

/** «el PSOE», «PSOE de Madrid»: el acusador es el propio partido (no hace falta repetirlo entre paréntesis) */
const esElPartido = (a: Acusador) =>
  !!a.partido && a.quien.replace(/^(el|la|los|las)\s+/i, "").toLowerCase().startsWith(a.partido.toLowerCase());

const fechaCorta = (f: string) => new Date(f + "T00:00:00").toLocaleDateString("es-ES", { day: "numeric", month: "short", year: "numeric" });

export function AcusacionesApp() {
  const [anio, setAnio] = useState<number | null>(null);
  const [soloNombrados, setSoloNombrados] = useState(false);
  const [resumen, setResumen] = useState<Resumen | null>(null);
  const [serie, setSerie] = useState<{ solo: boolean; meses: Mes[] } | null>(null);
  const [sel, setSel] = useState<{ fila: string; col: string } | null>(null);
  const [error, setError] = useState(false);
  // El resumen dice con qué filtros se calculó: si no coinciden con los elegidos, se está recargando
  const recargando = !!resumen && (resumen.anio !== anio || resumen.solo_nombrados !== soloNombrados);

  useEffect(() => {
    api<Resumen>("acusaciones", { anio, solo_nombrados: soloNombrados ? "true" : null }).then(setResumen).catch(() => setError(true));
  }, [anio, soloNombrados]);
  useEffect(() => {
    api<Mes[]>("acusaciones/serie", { solo_nombrados: soloNombrados ? "true" : null })
      .then((meses) => setSerie({ solo: soloNombrados, meses })).catch(() => setError(true));
  }, [soloNombrados]);

  return (
    <TooltipProvider>
      <Pagina seccion="/acusaciones/">
        <header className="mb-5 max-w-[820px]">
          <h1 className="mb-2 text-[28px] font-bold tracking-tight">{TEXTOS.titulo}</h1>
          <p className="text-texto-2">{TEXTOS.entradilla}</p>
        </header>

        <div className="mb-4 flex flex-wrap items-center gap-x-6 gap-y-3 text-sm">
          <label className="flex items-center gap-2">
            Periodo
            <select value={anio ?? ""} onChange={(e) => { setAnio(e.target.value ? +e.target.value : null); setSel(null); }}>
              <option value="">Desde septiembre de 2019</option>
              {[...(resumen?.anios ?? [])].reverse().map((a) => <option key={a} value={a}>{a}</option>)}
            </select>
          </label>
          <label className="flex cursor-pointer items-center gap-2">
            <input type="checkbox" className="!min-w-0 size-4 accent-[var(--series-1)]" checked={soloNombrados}
              onChange={(e) => { setSoloNombrados(e.target.checked); setSel(null); }} />
            Solo los partidos que nombra el titular (sin deducir el partido de cada persona)
          </label>
        </div>

        {error && <Aviso>No se han podido cargar los datos. Prueba a recargar la página.</Aviso>}
        {resumen ? <Recargando activo={recargando}><MatrizPanel r={resumen} sel={sel} setSel={setSel} /></Recargando> : <PanelCargando titulo={TEXTOS.matriz.titulo} nota={TEXTOS.matriz.nota} alto={320} />}
        {serie && resumen ? <Recargando activo={serie.solo !== soloNombrados}><EvolucionPanel serie={serie.meses} /></Recargando> : <PanelCargando titulo={TEXTOS.evolucion.titulo} nota={TEXTOS.evolucion.nota} alto={340} />}
        {resumen ? <Recargando activo={recargando}><AcusadoresPanel r={resumen} /></Recargando> : <PanelCargando titulo={TEXTOS.acusadores.titulo} nota={TEXTOS.acusadores.nota} alto={300} />}
        <CasosPanel anio={anio} soloNombrados={soloNombrados} sel={sel} quitar={() => setSel(null)} />
        <Metodo r={resumen} />
        <Pie />
      </Pagina>
    </TooltipProvider>
  );
}

function MatrizPanel({ r, sel, setSel }: { r: Resumen; sel: { fila: string; col: string } | null; setSel: (s: { fila: string; col: string } | null) => void }) {
  const { filas, columnas } = ejes(r);
  const m = new Map(r.matriz.map((c) => [`${c.origen}|${c.destino}`, c.casos]));
  const v = (f: string, c: string) => m.get(`${f}|${c}`) ?? 0;
  const pulsar = (f: string, c: string) => {
    setSel(sel?.fila === f && sel?.col === c ? null : { fila: f, col: c });
    document.getElementById("casos")?.scrollIntoView({ behavior: "smooth", block: "start" });
  };
  return (
    <Panel id="matriz" titulo={TEXTOS.matriz.titulo} nota={TEXTOS.matriz.nota}
      tabla={() => (
        <Tabla cabeceras={["Acusa", "Acusado", "Casos", "% de lo que acusa"]}
          filas={r.matriz.map((c) => [c.origen === SIN ? SIN : nombrePartido(c.origen), nombrePartido(c.destino), num(c.casos),
            `${num((100 * c.casos) / (r.emitidas[c.origen] || 1), 1)} %`])} />
      )}>
      <p className="mb-3 text-sm">
        <strong className="tabular-nums">{num(r.casos)}</strong> acusaciones de corrupción. En <strong className="tabular-nums">{num(r.con_par)}</strong> se identifica a la vez quién acusa y a qué partido; en el resto falta uno de los dos (quien acusa es desconocido o no tiene partido, o se acusa a alguien sin partido).
      </p>
      {filas.length && columnas.length ? (
        <Matriz filas={filas} columnas={columnas} valor={v}
          totalFila={(f) => r.emitidas[f] ?? 0} totalColumna={(c) => r.recibidas[c] ?? 0}
          etiqueta={(p) => <Etiqueta p={p} />} cabeceraFilas="Acusa" cabeceraColumnas="acusado"
          titulo={(f, c) => `${f === SIN ? "Sin partido" : nombrePartido(f)} → ${nombrePartido(c)}`}
          filasTip={(f, c) => [
            [num(v(f, c)), "acusaciones"],
            [`${num((100 * v(f, c)) / (r.emitidas[f] || 1), 1)} %`, `de las de ${f === SIN ? "quien no tiene partido" : nombrePartido(f)}`],
            [`${num((100 * v(f, c)) / (r.recibidas[c] || 1), 1)} %`, `de las que recibe ${nombrePartido(c)}`],
          ]}
          seleccion={sel} alPulsar={pulsar} />
      ) : <Nota>Aún no hay datos suficientes.</Nota>}
      <Nota className="!mt-3 !mb-0">{TEXTOS.matriz.pie}</Nota>
    </Panel>
  );
}

/** Pares con más acusaciones en todo el periodo, cada uno en un gráfico con la misma escala */
function EvolucionPanel({ serie }: { serie: Mes[] }) {
  const totales: Record<string, number> = {};
  for (const m of serie) for (const [k, n] of Object.entries(m.pares)) totales[k] = (totales[k] ?? 0) + n;
  const pares = Object.keys(totales).filter((k) => !k.startsWith(SIN + "|")).sort((a, b) => totales[b] - totales[a]).slice(0, PARES);
  const hoy = new Date().toISOString().slice(0, 7);
  const meses = completar(serie.filter((m) => m.periodo < hoy && m.titulares), "mes", { titulares: null, pares: {} });
  const datos = (k: string) => meses.map((m) => ({
    periodo: m.periodo, n: m.pares[k] ?? 0, titulares: m.titulares,
    dens: m.titulares ? (1e4 * (m.pares[k] ?? 0)) / m.titulares : null,
  }));
  const maxY = Math.max(0, ...pares.flatMap((k) => datos(k).map((d) => d.dens ?? 0)));
  return (
    <Panel id="evolucion" titulo={TEXTOS.evolucion.titulo} nota={TEXTOS.evolucion.nota}
      tabla={() => (
        <Tabla cabeceras={["Mes", ...pares.map((k) => k.split("|").map(nombrePartido).join(" → "))]}
          filas={[...meses].reverse().map((m) => [m.periodo, ...pares.map((k) => num(m.pares[k] ?? 0))])} />
      )}>
      <div className="mt-2 grid grid-cols-[repeat(auto-fit,minmax(min(100%,260px),1fr))] gap-x-6 gap-y-3.5">
        {pares.map((k) => {
          const [o, d] = k.split("|");
          return (
            <div key={k} style={teñido(o)}>
              <h3 className="mb-0.5 text-[13px] font-semibold text-texto-2">
                <MarcaPartido partido={o} />{nombrePartido(o)} → <MarcaPartido partido={d} />{nombrePartido(d)}
                <span className="font-normal"> · {num(totales[k])} en total</span>
              </h3>
              <LineChart datos={datos(k)} valor={(x) => x.dens} nombre={`Acusaciones de ${o} a ${d} por cada 10.000 titulares`}
                alto={150} maxY={maxY} fmt={(v) => num(v, 1)}
                filasTip={(x) => [[num(x.dens, 2), "por 10.000 titulares", colorPartido(o)], [num(x.n), "acusaciones"]]} />
            </div>
          );
        })}
      </div>
    </Panel>
  );
}

function AcusadoresPanel({ r }: { r: Resumen }) {
  const lista = r.acusadores.slice(0, 25);
  return (
    <Panel id="acusadores" titulo={TEXTOS.acusadores.titulo} nota={TEXTOS.acusadores.nota}>
      {lista.length ? (
        <div className="desliza max-h-[460px] overflow-auto">
          <table>
            <thead>
              <tr><th>Quién</th><th>Partido</th><th>Cómo se sabe</th><th className="text-right">Casos</th><th>A quién acusa sobre todo</th></tr>
            </thead>
            <tbody>
              {lista.map((a) => (
                <tr key={`${a.quien}|${a.partido}`}>
                  <td className="font-semibold">{a.quien}</td>
                  <td className="whitespace-nowrap"><Etiqueta p={a.partido} /></td>
                  <td className="text-texto-2">{VIAS[a.via]}</td>
                  <td className="text-right tabular-nums">{num(a.casos)}</td>
                  <td>{Object.entries(a.destinos).map(([p, n]) => `${nombrePartido(p)} (${num(n)})`).join(", ") || <span className="text-texto-2">—</span>}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : <Nota>Aún no hay datos suficientes.</Nota>}
    </Panel>
  );
}

function CasosPanel({ anio, soloNombrados, sel, quitar }: { anio: number | null; soloNombrados: boolean; sel: { fila: string; col: string } | null; quitar: () => void }) {
  const [casos, setCasos] = useState<Caso[]>([]);
  const [total, setTotal] = useState<number | null>(null);
  const [cargando, setCargando] = useState(false);
  const [desdeCero, setDesdeCero] = useState(true);  // la carga en curso empieza de nuevo (otro filtro), no añade
  const peticion = useRef(0);
  const params = { anio, solo_nombrados: soloNombrados ? "true" : null, origen: sel?.fila ?? null, destino: sel?.col ?? null };
  const clave = JSON.stringify(params);

  const cargar = (desde: number) => {
    const id = ++peticion.current;
    setCargando(true);
    setDesdeCero(desde === 0);
    api<{ total: number; casos: Caso[] }>("acusaciones/casos", { ...params, desde, limite: POR_PAGINA })
      .then((r) => { if (id !== peticion.current) return; setTotal(r.total); setCasos((c) => (desde ? [...c, ...r.casos] : r.casos)); })
      .finally(() => id === peticion.current && setCargando(false));
  };
  useEffect(() => { cargar(0); }, [clave]); // eslint-disable-line react-hooks/exhaustive-deps

  const titulo = sel
    ? `Acusaciones de ${sel.fila === SIN ? "quien no tiene partido" : nombrePartido(sel.fila)} a ${nombrePartido(sel.col)}`
    : "Las acusaciones, de la más reciente a la más antigua";
  return (
    <Panel id="casos" titulo={titulo} nota={<>Pulsa una celda de la matriz para ver solo las de ese par. {total != null && <>{num(total)} casos.</>}</>}
      accion={sel && <button type="button" onClick={quitar} className="cursor-pointer text-[13px] text-texto-2 underline decoration-eje underline-offset-2 hover:text-texto">Ver todas</button>}>
      {!casos.length && cargando && <CajaCargando alto={200} />}
      <Recargando activo={cargando && desdeCero && casos.length > 0}>
      <ul className="m-0 list-none p-0">
        {casos.map((c, i) => (
          <li key={`${c.url}|${i}`} className="border-b border-rejilla py-2.5 last:border-0">
            <a href={c.url} target="_blank" rel="noopener nofollow" className="font-semibold no-underline hover:underline">{c.titulo}</a>
            <div className="mt-1 flex flex-wrap items-center gap-x-3 gap-y-1 text-[13px] text-texto-2">
              <span>{fechaCorta(c.fecha)} · {c.medio}{c.medios > 1 && ` y ${num(c.medios - 1)} medio${c.medios > 2 ? "s" : ""} más`}</span>
              {c.acusadores.map((a, k) => (
                <span key={k} title={VIAS[a.via]}>
                  {a.partido && <MarcaPartido partido={a.partido} />}{a.quien}
                  {a.partido && !esElPartido(a) ? ` (${nombrePartido(a.partido)}${a.via === "nombrado" ? "" : "*"})` : ""}
                </span>
              ))}
              {c.destino.length > 0 && <span>→ {c.destino.map(nombrePartido).join(", ")}</span>}
            </div>
          </li>
        ))}
      </ul>
      </Recargando>
      {!casos.length && !cargando && <Nota>No hay casos con estos filtros.</Nota>}
      <Nota className="!mt-2">* Partido deducido por la IA (no lo dice el titular).</Nota>
      {total != null && casos.length < total && (
        <div className="mt-2 text-center"><Boton onClick={() => cargar(casos.length)} disabled={cargando}>Ver {POR_PAGINA} más</Boton></div>
      )}
    </Panel>
  );
}

function Metodo({ r }: { r: Resumen | null }) {
  const total = r ? Object.values(r.vias).reduce((s, n) => s + (n ?? 0), 0) : 0;
  return (
    <section id="metodo" className="mb-4 rounded-xl bg-superficie-1 px-5 py-[18px]">
      <h2 className="text-[17px] font-bold">Cómo se calcula</h2>
      <ol className="my-3 list-decimal space-y-1.5 pl-5">
        {TEXTOS.metodo.map(([t, x]) => <li key={t}><strong>{t}</strong> {x}</li>)}
      </ol>
      {r && total > 0 && (
        <p className="mb-3 text-sm">
          De los {num(total)} acusadores que la IA encuentra en los titulares:{" "}
          {(Object.keys(VIAS) as Via[]).map((v, i) => (
            <span key={v}>{i ? "; " : ""}<strong className="tabular-nums">{num((100 * (r.vias[v] ?? 0)) / total)} %</strong> {VIAS[v]}</span>
          ))}.
        </p>
      )}
      <p className="border-l-[3px] border-eje pl-3 text-texto-2">{TEXTOS.aviso}</p>
    </section>
  );
}
