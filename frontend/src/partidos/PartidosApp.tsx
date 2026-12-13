import { useEffect, useRef, useState } from "react";
import { BarrasApiladas, type Categoria } from "../components/graficos/BarrasApiladas";
import { LineChart } from "../components/graficos/LineChart";
import { Aviso, Boton, CajaCargando, Nota, Panel, PanelCargando, Recargando } from "../components/Panel";
import { Pagina, Pie } from "../components/Pie";
import { Tabla } from "../components/Tabla";
import { TooltipProvider } from "../components/Tooltip";
import { api } from "../lib/api";
import { completar, num } from "../lib/formato";
import { colorPartido, nombrePartido, teñido } from "../lib/partidos";
import type { Granularidad } from "../lib/tipos";
import { MarcaPartido } from "../paneles/PartidosPanel";
import { FASES, TEXTOS } from "./textos";

interface Mes { periodo: string; titulares: number | null; hechos: number; partidos: Record<string, number>; parcial: boolean }
interface GobiernoP { nombre: string; partidos: string; desde: string; hasta: string | null; hechos: number; casos: Record<string, number> }
interface Detalle {
  serie: Mes[];
  orden_fases: string[];
  fases: Record<string, Record<string, number>>;
  gobiernos: GobiernoP[];
  partidos: { partido: string; casos: number; acusaciones: number }[];
  total_hechos: number;
}
interface Caso { titulo: string; url: string; medio: string; fase: string | null; gravedad: number; partidos: string[]; medios: number; primera: string; ultima: string }

const MINIMO = 50;          // casos para que un partido tenga gráfico, barra y fila propios
const POR_PAGINA = 20;
const TONOS: Record<string, number | null> = { indicios: 18, investigacion: 36, imputacion: 56, juicio: 76, condena: 100, cerrado: null };

const fechaCorta = (f: string) => new Date(f + "T00:00:00").toLocaleDateString("es-ES", { day: "numeric", month: "short", year: "numeric" });

export function PartidosApp() {
  const [d, setD] = useState<Detalle | null>(null);
  const [error, setError] = useState(false);
  useEffect(() => { api<Detalle>("partidos/detalle").then(setD).catch(() => setError(true)); }, []);
  const lista = d ? d.partidos.filter((p) => p.casos >= MINIMO).map((p) => p.partido) : [];

  return (
    <TooltipProvider>
      <Pagina seccion="/partidos/">
        <header className="mb-5 max-w-[820px]">
          <h1 className="mb-2 text-[28px] font-bold tracking-tight">{TEXTOS.titulo}</h1>
          <p className="text-texto-2">{TEXTOS.entradilla}</p>
          {d && <p className="mt-2 text-sm"><strong className="tabular-nums">{num(d.total_hechos)}</strong> casos de corrupción que son hechos desde septiembre de 2019.</p>}
        </header>
        {error && <Aviso>No se han podido cargar los datos. Prueba a recargar la página.</Aviso>}
        {d ? <EvolucionPanel d={d} lista={lista} /> : <PanelCargando titulo={TEXTOS.evolucion.titulo} nota={TEXTOS.evolucion.nota} alto={520} />}
        {d ? <FasesPanel d={d} lista={lista} /> : <PanelCargando titulo={TEXTOS.fases.titulo} nota={TEXTOS.fases.nota} alto={300} />}
        {d ? <AcusacionesPanel d={d} lista={lista} /> : <PanelCargando titulo={TEXTOS.acusaciones.titulo} nota={TEXTOS.acusaciones.nota} alto={260} />}
        {d ? <GobiernosPanel d={d} lista={lista} /> : <PanelCargando titulo={TEXTOS.gobiernos.titulo} nota={TEXTOS.gobiernos.nota} alto={260} />}
        <CasosPanel lista={lista.length ? lista : ["PSOE", "PP"]} />
        <section id="metodo" className="mb-4 rounded-xl bg-superficie-1 px-5 py-[18px]">
          <h2 className="text-[17px] font-bold">Cómo se calcula</h2>
          <ol className="my-3 list-decimal space-y-1.5 pl-5">
            {TEXTOS.metodo.map(([t, x]) => <li key={t}><strong>{t}</strong> {x}</li>)}
          </ol>
          <p className="border-l-[3px] border-eje pl-3 text-texto-2">Ojo: esto mide en qué casos aparece cada partido en las noticias, no su culpabilidad. Toda persona es inocente mientras no se demuestre lo contrario en sentencia firme.</p>
        </section>
        <Pie />
      </Pagina>
    </TooltipProvider>
  );
}

/** Un gráfico por partido, misma escala, con las bandas de cada Gobierno en la vista mensual */
function EvolucionPanel({ d, lista }: { d: Detalle; lista: string[] }) {
  const [gran, setGran] = useState<Granularidad>("mes");
  const completos = d.serie.filter((m) => !m.parcial && m.titulares);
  let filas = completos.map((m) => ({ ...m }));
  if (gran === "anio") {
    const anios = new Map<string, Mes>();
    for (const m of completos) {
      const a = anios.get(m.periodo.slice(0, 4)) ?? { periodo: m.periodo.slice(0, 4), titulares: 0, hechos: 0, partidos: {}, parcial: false };
      a.titulares = (a.titulares ?? 0) + (m.titulares ?? 0);
      a.hechos += m.hechos;
      for (const [p, n] of Object.entries(m.partidos)) a.partidos[p] = (a.partidos[p] ?? 0) + n;
      anios.set(a.periodo, a);
    }
    // Solo años completos (el primero, 2019, empieza en septiembre: se deja, avisado en la tabla)
    filas = [...anios.values()].filter((a) => a.periodo < new Date().getFullYear().toString());
  } else {
    filas = completar(filas, "mes", { titulares: null, hechos: 0, partidos: {}, parcial: false });
  }
  const datos = (p: string) => filas.map((m) => ({
    periodo: m.periodo, n: m.partidos[p] ?? 0, hechos: m.hechos,
    dens: m.titulares ? (1e4 * (m.partidos[p] ?? 0)) / m.titulares : null,
  }));
  const maxY = Math.max(0, ...lista.flatMap((p) => datos(p).map((x) => x.dens ?? 0)));
  const ultimo = filas.length ? filas[filas.length - 1].periodo : "";
  const bandas = gran === "mes"
    ? d.gobiernos.map((g) => ({ desde: g.desde.slice(0, 7), hasta: g.hasta ? g.hasta.slice(0, 7) : ultimo, nombre: g.nombre, titulo: `${g.nombre} (${g.partidos})` }))
    : [];
  return (
    <Panel id="evolucion" titulo={TEXTOS.evolucion.titulo} nota={TEXTOS.evolucion.nota}
      accion={
        <select aria-label="Periodo" value={gran} onChange={(e) => setGran(e.target.value as Granularidad)} className="!min-w-0 !py-0.5 text-[13px]">
          <option value="mes">Mensual</option>
          <option value="anio">Anual</option>
        </select>
      }
      tabla={() => (
        <Tabla cabeceras={["Periodo", "Casos (hechos)", ...lista.map(nombrePartido)]}
          filas={[...filas].reverse().map((m) => [m.periodo, num(m.hechos), ...lista.map((p) => num(m.partidos[p] ?? 0))])} />
      )}>
      <div className="mt-2 grid grid-cols-[repeat(auto-fit,minmax(min(100%,280px),1fr))] gap-x-6 gap-y-3.5">
        {lista.map((p) => (
          <div key={p} style={teñido(p)}>
            <h3 className="mb-0.5 text-[13px] font-semibold text-texto-2"><MarcaPartido partido={p} />{nombrePartido(p)}</h3>
            <LineChart key={gran} datos={datos(p)} valor={(x) => x.dens} nombre={`Casos con ${p} implicado por cada 10.000 titulares`}
              alto={170} maxY={maxY} fmt={(v) => num(v, 1)} bandas={bandas}
              filasTip={(x) => [[num(x.dens, 2), "por 10.000 titulares", colorPartido(p)], [num(x.n), `casos de ${num(x.hechos)}`]]} />
          </div>
        ))}
      </div>
    </Panel>
  );
}

function FasesPanel({ d, lista }: { d: Detalle; lista: string[] }) {
  const categorias: Categoria[] = d.orden_fases.map((k) => ({ clave: k, nombre: FASES[k].nombre, detalle: FASES[k].detalle, tono: TONOS[k] }));
  return (
    <Panel id="fases" titulo={TEXTOS.fases.titulo} nota={TEXTOS.fases.nota}
      tabla={() => (
        <Tabla cabeceras={["Partido", ...categorias.map((c) => c.nombre), "Total"]}
          filas={lista.map((p) => {
            const v = d.fases[p] ?? {};
            const total = Object.values(v).reduce((s, n) => s + n, 0);
            return [nombrePartido(p), ...categorias.map((c) => `${num(v[c.clave] ?? 0)} (${num((100 * (v[c.clave] ?? 0)) / (total || 1))} %)`), num(total)];
          })} />
      )}>
      <BarrasApiladas categorias={categorias}
        filas={lista.map((p) => ({ clave: p, nombre: nombrePartido(p), etiqueta: <><MarcaPartido partido={p} />{nombrePartido(p)}</>, valores: d.fases[p] ?? {} }))} />
      <Nota className="!mt-3 !mb-0">A la derecha, los casos de cada partido. {categorias.map((c) => `${c.nombre}: ${c.detalle}`).join(". ")}.</Nota>
    </Panel>
  );
}

function AcusacionesPanel({ d, lista }: { d: Detalle; lista: string[] }) {
  const filas = d.partidos.filter((p) => lista.includes(p.partido));
  const max = Math.max(1, ...filas.map((f) => f.acusaciones / (f.casos || 1)));
  return (
    <Panel id="acusaciones" titulo={TEXTOS.acusaciones.titulo} nota={TEXTOS.acusaciones.nota}>
      <div className="desliza">
        <table>
          <thead>
            <tr><th>Partido</th><th className="text-right">Casos</th><th className="text-right">Acusaciones recibidas</th><th className="w-[45%]">Acusaciones por caso</th></tr>
          </thead>
          <tbody>
            {filas.map((f) => {
              const r = f.acusaciones / (f.casos || 1);
              return (
                <tr key={f.partido}>
                  <td className="whitespace-nowrap"><MarcaPartido partido={f.partido} />{nombrePartido(f.partido)}</td>
                  <td className="text-right tabular-nums">{num(f.casos)}</td>
                  <td className="text-right tabular-nums">{num(f.acusaciones)}</td>
                  <td>
                    <div className="flex items-center gap-2">
                      <div className="h-3 rounded-r" style={{ width: `${(70 * r) / max}%`, background: colorPartido(f.partido) }} />
                      <span className="tabular-nums">{num(r, 2)}</span>
                    </div>
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </Panel>
  );
}

function GobiernosPanel({ d, lista }: { d: Detalle; lista: string[] }) {
  return (
    <Panel id="gobiernos" titulo={TEXTOS.gobiernos.titulo} nota={TEXTOS.gobiernos.nota}>
      <div className="desliza">
        <table>
          <thead>
            <tr>
              <th>Partido</th>
              {d.gobiernos.map((g) => <th key={g.nombre} className="text-right" title={g.partidos}>{g.nombre}<div className="font-normal">{num(g.hechos)} casos</div></th>)}
            </tr>
          </thead>
          <tbody>
            {lista.map((p) => (
              <tr key={p}>
                <td className="whitespace-nowrap"><MarcaPartido partido={p} />{nombrePartido(p)}</td>
                {d.gobiernos.map((g) => {
                  const n = g.casos[p] ?? 0;
                  return <td key={g.nombre} className="text-right tabular-nums">{num(n)} <span className="text-texto-2">({num((100 * n) / (g.hechos || 1), 1)} %)</span></td>;
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </Panel>
  );
}

function CasosPanel({ lista }: { lista: string[] }) {
  const [partido, setPartido] = useState(lista[0]);
  const [orden, setOrden] = useState("difundidos");
  const [casos, setCasos] = useState<Caso[]>([]);
  const [total, setTotal] = useState<number | null>(null);
  const [cargando, setCargando] = useState(false);
  const [desdeCero, setDesdeCero] = useState(true);  // la carga en curso empieza de nuevo (otro filtro), no añade
  const peticion = useRef(0);
  const cargar = (desde: number) => {
    const id = ++peticion.current;
    setCargando(true);
    setDesdeCero(desde === 0);
    api<{ total: number; casos: Caso[] }>("partidos/casos", { partido, orden, desde, limite: POR_PAGINA })
      .then((r) => { if (id !== peticion.current) return; setTotal(r.total); setCasos((c) => (desde ? [...c, ...r.casos] : r.casos)); })
      .finally(() => id === peticion.current && setCargando(false));
  };
  useEffect(() => { cargar(0); }, [partido, orden]); // eslint-disable-line react-hooks/exhaustive-deps
  return (
    <Panel id="casos" titulo={TEXTOS.casos.titulo} nota={TEXTOS.casos.nota}>
      <div className="mb-3 flex flex-wrap items-center gap-x-5 gap-y-2">
        <div className="flex flex-wrap gap-1.5" role="group" aria-label="Partido">
          {lista.map((p) => (
            <button key={p} type="button" aria-pressed={p === partido} onClick={() => setPartido(p)}
              className={`cursor-pointer rounded-full border px-3 py-1 text-[13px] transition-colors ${p === partido ? "border-texto bg-superficie-0 font-semibold" : "border-eje hover:border-texto-2"}`}>
              <MarcaPartido partido={p} />{nombrePartido(p)}
            </button>
          ))}
        </div>
        <label className="flex items-center gap-2 text-[13px]">
          Ordenar
          <select value={orden} onChange={(e) => setOrden(e.target.value)} className="!min-w-0 !py-0.5">
            <option value="difundidos">Más difundidos</option>
            <option value="recientes">Más recientes</option>
            <option value="graves">Más graves</option>
          </select>
        </label>
        {total != null && <span className="text-[13px] text-texto-2">{num(total)} casos</span>}
      </div>
      {!casos.length && cargando && <CajaCargando alto={200} />}
      <Recargando activo={cargando && desdeCero && casos.length > 0}>
      <ul className="m-0 list-none p-0">
        {casos.map((c, i) => (
          <li key={`${c.url}|${i}`} className="border-b border-rejilla py-2.5 last:border-0">
            <a href={c.url} target="_blank" rel="noopener nofollow" className="font-semibold no-underline hover:underline">{c.titulo}</a>
            <div className="mt-1 flex flex-wrap gap-x-3 text-[13px] text-texto-2">
              <span>{fechaCorta(c.primera)}{c.ultima !== c.primera && ` – ${fechaCorta(c.ultima)}`}</span>
              <span>{c.medio}{c.medios > 1 && ` y ${num(c.medios - 1)} medio${c.medios > 2 ? "s" : ""} más`}</span>
              {c.fase && <span>{c.fase[0].toUpperCase() + c.fase.slice(1)}</span>}
              {c.partidos.length > 1 && <span>También: {c.partidos.filter((p) => p !== partido).map(nombrePartido).join(", ")}</span>}
            </div>
          </li>
        ))}
      </ul>
      </Recargando>
      {!casos.length && !cargando && <Nota>No hay casos.</Nota>}
      {total != null && casos.length < total && (
        <div className="mt-2 text-center"><Boton onClick={() => cargar(casos.length)} disabled={cargando}>Ver {POR_PAGINA} más</Boton></div>
      )}
    </Panel>
  );
}
