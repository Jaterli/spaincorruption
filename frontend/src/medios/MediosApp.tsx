import { useEffect, useRef, useState } from "react";
import { BarChart } from "../components/graficos/BarChart";
import { EnfoqueChart } from "../components/graficos/EnfoqueChart";
import { Aviso, Boton, CajaCargando, Nota, Panel, PanelCargando, Recargando, Subtitulo } from "../components/Panel";
import { Pagina, Pie } from "../components/Pie";
import { Tabla } from "../components/Tabla";
import { TooltipProvider, useTooltip } from "../components/Tooltip";
import { api } from "../lib/api";
import { completar, num, signo } from "../lib/formato";
import { colorPartido, nombrePartido } from "../lib/partidos";
import type { Medios } from "../lib/tipos";
import { MarcaPartido } from "../paneles/PartidosPanel";
import { PANELES } from "../paneles/textos";
import { FASES, TEXTOS, TIPOS } from "./textos";

interface PerfilMedio {
  medio: string; noticias: number; hechos: number; acusaciones: number; opiniones: number; otros: number;
  desde: string; hasta: string; grandes: number; cubiertos: number;
}
interface Perfil { minimo: number; grandes: number; medios: PerfilMedio[] }
interface Ficha {
  medio: string;
  meses: { periodo: string; noticias: number; hechos: number }[];
  anios: { periodo: string; noticias: number; inclinacion: number; margen: number }[];
}
interface Titular { titulo: string; url: string; fecha: string; tipo: string; fase: string; partidos: string[] }

const MINIMOS = [100, 300, 1000];
const POR_PAGINA = 20;
const fechaCorta = (f: string) => new Date(f + "T00:00:00").toLocaleDateString("es-ES", { day: "numeric", month: "short", year: "numeric" });

export function MediosApp() {
  const [minimo, setMinimo] = useState(300);
  const [enfoque, setEnfoque] = useState<Medios | null>(null);
  const [perfil, setPerfil] = useState<Perfil | null>(null);
  const [medio, setMedio] = useState<string | null>(null);
  const [error, setError] = useState(false);
  useEffect(() => { api<Medios>("medios", { minimo }).then(setEnfoque).catch(() => setError(true)); }, [minimo]);
  useEffect(() => { api<Perfil>("medios/perfil", { minimo }).then(setPerfil).catch(() => setError(true)); }, [minimo]);
  // Medio de la ficha: el de la dirección (#medio=elmundo.es) o el que más publica
  useEffect(() => {
    const deUrl = new URLSearchParams(location.hash.slice(1)).get("medio");
    // Como lo devuelve el servidor (minúsculas, sin «www.»): si no, la ficha nunca «coincidiría»
    if (deUrl) setMedio(deUrl.trim().toLowerCase().replace(/^www\./, ""));
  }, []);
  useEffect(() => { if (!medio && perfil?.medios.length) setMedio(perfil.medios[0].medio); }, [perfil, medio]);
  const elegir = (m: string) => {
    setMedio(m);
    history.replaceState(null, "", `#medio=${encodeURIComponent(m)}`);
    document.getElementById("ficha")?.scrollIntoView({ behavior: "smooth", block: "start" });
  };

  return (
    <TooltipProvider>
      <Pagina seccion="/medios/">
        <header className="mb-5 max-w-[820px]">
          <h1 className="mb-2 text-[28px] font-bold tracking-tight">{TEXTOS.titulo}</h1>
          <p className="text-texto-2">{TEXTOS.entradilla}</p>
        </header>
        <label className="mb-4 flex items-center gap-2 text-sm">
          Medios con al menos
          <select value={minimo} onChange={(e) => setMinimo(+e.target.value)} className="!min-w-0">
            {MINIMOS.map((m) => <option key={m} value={m}>{num(m)} noticias de corrupción</option>)}
          </select>
        </label>
        {error && <Aviso>No se han podido cargar los datos. Prueba a recargar la página.</Aviso>}
        {enfoque ? <Recargando activo={enfoque.minimo !== minimo}><EnfoquePanel datos={enfoque} elegir={elegir} /></Recargando> : <PanelCargando titulo={TEXTOS.enfoque.titulo} nota={PANELES.medios.nota(minimo)} alto={620} />}
        {perfil ? <Recargando activo={perfil.minimo !== minimo}><PerfilPanel perfil={perfil} elegir={elegir} actual={medio} /></Recargando> : <PanelCargando titulo={TEXTOS.perfil.titulo} nota={TEXTOS.perfil.nota(20)} alto={420} />}
        <FichaPanel medio={medio} perfil={perfil} enfoque={enfoque} elegir={elegir} />
        <section id="metodo" className="mb-4 rounded-xl bg-superficie-1 px-5 py-[18px]">
          <h2 className="text-[17px] font-bold">Cómo se calcula</h2>
          <ol className="my-3 list-decimal space-y-1.5 pl-5">
            {TEXTOS.metodo.map(([t, x]) => <li key={t}><strong>{t}</strong> {x}</li>)}
          </ol>
        </section>
        <Pie />
      </Pagina>
    </TooltipProvider>
  );
}

function EnfoquePanel({ datos, elegir }: { datos: Medios; elegir: (m: string) => void }) {
  const visibles = [...datos.medios].sort((a, b) => b.inclinacion - a.inclinacion);
  return (
    <Panel id="enfoque" titulo={TEXTOS.enfoque.titulo} nota={PANELES.medios.nota(datos.minimo)}
      tabla={() => (
        <Tabla cabeceras={["Medio", "Noticias", "PP − PSOE", ...datos.partidos.map((p) => `${p} (dif.)`)]}
          filas={visibles.map((d) => [d.medio, num(d.noticias), `${signo(d.inclinacion)} ± ${num(d.margen, 1)}`,
            ...datos.partidos.map((p) => (d.partidos[p] ? `${signo(d.partidos[p].delta)} (${num(d.partidos[p].obs, 1)} %)` : "–"))])} />
      )}>
      {visibles.length ? <EnfoqueChart medios={visibles} alPulsar={(m) => elegir(m.medio)} /> : <Nota>No hay medios con tantas noticias.</Nota>}
    </Panel>
  );
}

type Columna = "medio" | "noticias" | "hechos" | "acusaciones" | "opiniones" | "otros" | "grandes";

function PerfilPanel({ perfil, elegir, actual }: { perfil: Perfil; elegir: (m: string) => void; actual: string | null }) {
  const [orden, setOrden] = useState<Columna>("noticias");
  const pct = (m: PerfilMedio, k: "hechos" | "acusaciones" | "opiniones" | "otros") => (100 * m[k]) / (m.noticias || 1);
  const cobertura = (m: PerfilMedio) => (m.grandes ? (100 * m.cubiertos) / m.grandes : 0);
  const clave = (m: PerfilMedio) =>
    orden === "medio" ? 0 : orden === "noticias" ? m.noticias : orden === "grandes" ? cobertura(m) : pct(m, orden);
  const filas = [...perfil.medios].sort((a, b) => (orden === "medio" ? a.medio.localeCompare(b.medio) : clave(b) - clave(a)));
  const max = (k: "hechos" | "acusaciones" | "opiniones" | "otros") => Math.max(...perfil.medios.map((m) => pct(m, k)));
  const cols: [Columna, string][] = [["medio", "Medio"], ["noticias", "Noticias"], ["hechos", "Hechos"], ["acusaciones", "Acusaciones"],
    ["opiniones", "Opinión"], ["otros", "Otro"], ["grandes", "Grandes casos cubiertos"]];
  return (
    <Panel id="perfil" titulo={TEXTOS.perfil.titulo} nota={TEXTOS.perfil.nota(perfil.grandes)}>
      <div className="desliza max-h-[560px] overflow-auto">
        <table>
          <thead className="sticky top-0 bg-superficie-1">
            <tr>
              {cols.map(([k, t], i) => (
                <th key={k} className={i ? "text-right" : ""} aria-sort={orden === k ? (k === "medio" ? "ascending" : "descending") : undefined}>
                  <button type="button" onClick={() => setOrden(k)} className={`cursor-pointer ${orden === k ? "text-texto underline" : ""}`}>{t}{orden === k ? " ↓" : ""}</button>
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {filas.map((m) => (
              <tr key={m.medio} className={m.medio === actual ? "bg-superficie-0" : ""}>
                <td><button type="button" onClick={() => elegir(m.medio)} className="cursor-pointer text-left underline decoration-eje underline-offset-2 hover:decoration-current">{m.medio}</button></td>
                <td className="text-right tabular-nums">{num(m.noticias)}</td>
                {(["hechos", "acusaciones", "opiniones", "otros"] as const).map((k) => (
                  <td key={k} className="text-right tabular-nums">
                    <Celda pct={pct(m, k)} max={max(k)} />
                  </td>
                ))}
                <td className="text-right tabular-nums">
                  <Celda pct={cobertura(m)} max={100} />
                  <div className="text-[11px] text-texto-2">{num(m.cubiertos)} de {num(m.grandes)}</div>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </Panel>
  );
}

/** Porcentaje con una barra fina debajo (la longitud, relativa al máximo de la columna) */
const Celda = ({ pct, max }: { pct: number; max: number }) => (
  <div className="ml-auto w-[76px]">
    {num(pct)} %
    <div className="mt-0.5 h-[3px] rounded-full bg-rejilla"><div className="h-full rounded-full bg-serie" style={{ width: `${(100 * pct) / (max || 1)}%` }} /></div>
  </div>
);

function FichaPanel({ medio, perfil, enfoque, elegir }: { medio: string | null; perfil: Perfil | null; enfoque: Medios | null; elegir: (m: string) => void }) {
  const [ficha, setFicha] = useState<Ficha | null>(null);
  useEffect(() => { if (medio) api<Ficha>("medios/ficha", { medio }).then(setFicha).catch(() => setFicha(null)); }, [medio]);
  const lista = perfil?.medios.map((m) => m.medio).sort() ?? [];
  // Mientras llega la ficha de otro medio se sigue viendo la anterior (atenuada), con su nombre y sus datos
  const visto = ficha?.medio ?? medio;
  const p = perfil?.medios.find((m) => m.medio === visto);
  const e = enfoque?.medios.find((m) => m.medio === visto);
  const meses = ficha?.meses.length ? completar(ficha.meses, "mes", { noticias: 0, hechos: 0 }) : [];
  return (
    <Panel id="ficha" titulo={TEXTOS.ficha.titulo} nota={TEXTOS.ficha.nota}
      accion={lista.length > 0 && (
        <select aria-label="Medio" value={medio ?? ""} onChange={(ev) => elegir(ev.target.value)} className="!py-0.5 text-[13px]">
          {medio && !lista.includes(medio) && <option value={medio}>{medio}</option>}
          {lista.map((m) => <option key={m} value={m}>{m}</option>)}
        </select>
      )}>
      {!medio || !ficha ? <CajaCargando alto={240} /> : (
        <Recargando activo={ficha.medio !== medio}>
          <h3 className="mb-3 text-xl font-bold">{ficha.medio}</h3>
          {p && (
            <p className="mb-4 text-sm">
              <strong className="tabular-nums">{num(p.noticias)}</strong> noticias de corrupción entre {fechaCorta(p.desde)} y {fechaCorta(p.hasta)}:
              {" "}{num((100 * p.hechos) / p.noticias)} % hechos, {num((100 * p.acusaciones) / p.noticias)} % acusaciones políticas, {num((100 * p.opiniones) / p.noticias)} % opinión.
              {p.grandes > 0 && <> Publicó {num(p.cubiertos)} de los {num(p.grandes)} grandes casos de su periodo ({num((100 * p.cubiertos) / p.grandes)} %).</>}
            </p>
          )}
          <div className="grid gap-x-8 gap-y-5 md:grid-cols-2">
            <div>
              <Subtitulo>Noticias de corrupción por mes</Subtitulo>
              <BarChart datos={meses} valor={(d) => d.noticias} nombre={`Noticias de corrupción de ${ficha.medio}`} alto={190}
                filasTip={(d) => [[num(d.noticias), "noticias"], [num(d.hechos), "de ellas, hechos"]]} />
            </div>
            <div>
              <Subtitulo>Enfoque PP − PSOE cada año</Subtitulo>
              <Diverge anios={ficha.anios} />
            </div>
          </div>
          {e && enfoque && (
            <div className="mt-5">
              <Subtitulo>Partidos en sus noticias de hechos, frente a lo esperado</Subtitulo>
              <div className="grid grid-cols-[repeat(auto-fill,minmax(min(100%,210px),1fr))] gap-x-6 gap-y-1 text-[13px]">
                {enfoque.partidos.filter((pt) => e.partidos[pt]).map((pt) => {
                  const d = e.partidos[pt];
                  const fuera = Math.abs(d.delta) > d.margen;
                  return (
                    <div key={pt} className="flex items-baseline justify-between gap-2 border-b border-rejilla py-1">
                      <span><MarcaPartido partido={pt} />{nombrePartido(pt)}</span>
                      <span className="tabular-nums">{num(d.obs, 1)} % <span className="text-texto-2">(esperado {num(d.esp, 1)} %)</span>{" "}
                        <strong className={fuera ? "" : "font-normal text-texto-2"}>{signo(d.delta)}</strong></span>
                    </div>
                  );
                })}
              </div>
              <Nota className="!mt-2 !mb-0">En negrita, las diferencias mayores que su margen de error del 95 %.</Nota>
            </div>
          )}
          <Titulares medio={ficha.medio} />
        </Recargando>
      )}
    </Panel>
  );
}

/** Barras divergentes por año: hacia la izquierda (PSOE) o la derecha (PP), con el margen de error */
function Diverge({ anios }: { anios: Ficha["anios"] }) {
  const tooltip = useTooltip();
  const ext = Math.max(10, Math.ceil(Math.max(...anios.map((a) => Math.abs(a.inclinacion) + a.margen)) / 10) * 10);
  const pos = (v: number) => 50 + (50 * v) / ext;
  return (
    <div className="text-[12px]">
      <div className="mb-1 flex justify-between text-[11px] text-texto-2"><span style={{ color: colorPartido("PSOE") }}>← más sobre el PSOE</span><span style={{ color: colorPartido("PP") }}>más sobre el PP →</span></div>
      {anios.map((a) => {
        const fuera = Math.abs(a.inclinacion) > a.margen;
        const color = !fuera ? "var(--axis)" : colorPartido(a.inclinacion > 0 ? "PP" : "PSOE");
        return (
          <div key={a.periodo} className="grid grid-cols-[40px_1fr_52px] items-center gap-2 py-[3px]"
            onMouseMove={(ev) => tooltip.mostrar(ev, a.periodo, [[signo(a.inclinacion), "puntos PP − PSOE"], [`± ${num(a.margen, 1)}`, "margen de error"], [num(a.noticias), "noticias de hechos"]])}
            onMouseLeave={tooltip.ocultar}>
            <span className="tabular-nums text-texto-2">{a.periodo}</span>
            <div className="relative h-4">
              <div className="absolute inset-y-0 left-1/2 w-px bg-eje" />
              <div className="absolute top-1/2 h-px bg-texto-2" style={{ left: `${pos(a.inclinacion - a.margen)}%`, width: `${pos(a.inclinacion + a.margen) - pos(a.inclinacion - a.margen)}%` }} />
              <div className="absolute inset-y-[3px]" style={{ left: `${Math.min(50, pos(a.inclinacion))}%`, width: `${Math.abs(pos(a.inclinacion) - 50)}%`, background: color, borderRadius: 3 }} />
            </div>
            <span className="text-right tabular-nums">{signo(a.inclinacion)}</span>
          </div>
        );
      })}
      <p className="mt-1 text-[11px] text-texto-2">En gris, los años en que la diferencia no supera el margen de error (la línea fina).</p>
    </div>
  );
}

function Titulares({ medio }: { medio: string }) {
  const [lista, setLista] = useState<Titular[]>([]);
  const [total, setTotal] = useState<number | null>(null);
  const [cargando, setCargando] = useState(false);
  const [desdeCero, setDesdeCero] = useState(true);  // la carga en curso empieza de nuevo (otro filtro), no añade
  const peticion = useRef(0);
  const cargar = (desde: number) => {
    const id = ++peticion.current;
    setCargando(true);
    setDesdeCero(desde === 0);
    api<{ total: number; noticias: Titular[] }>("medios/noticias", { medio, desde, limite: POR_PAGINA })
      .then((r) => { if (id !== peticion.current) return; setTotal(r.total); setLista((l) => (desde ? [...l, ...r.noticias] : r.noticias)); })
      .finally(() => id === peticion.current && setCargando(false));
  };
  useEffect(() => { cargar(0); }, [medio]); // eslint-disable-line react-hooks/exhaustive-deps
  return (
    <div className="mt-6">
      <Subtitulo>Sus últimos titulares de corrupción {total != null && <span className="font-normal">({num(total)})</span>}</Subtitulo>
      {!lista.length && cargando && <CajaCargando alto={200} />}
      <Recargando activo={cargando && desdeCero && lista.length > 0}>
      <ul className="m-0 list-none p-0">
        {lista.map((t, i) => (
          <li key={`${t.url}|${i}`} className="border-b border-rejilla py-2 last:border-0">
            <a href={t.url} target="_blank" rel="noopener nofollow" className="no-underline hover:underline">{t.titulo}</a>
            <div className="mt-0.5 flex flex-wrap gap-x-3 text-[12px] text-texto-2">
              <span>{fechaCorta(t.fecha)}</span>
              <span>{TIPOS[t.tipo] ?? t.tipo}{t.tipo === "hecho" && FASES[t.fase] ? ` · ${FASES[t.fase]}` : ""}</span>
              {t.partidos.length > 0 && <span>{t.partidos.map((pt) => <span key={pt} className="mr-2"><MarcaPartido partido={pt} />{nombrePartido(pt)}</span>)}</span>}
            </div>
          </li>
        ))}
      </ul>
      </Recargando>
      {total != null && lista.length < total && (
        <div className="mt-2 text-center"><Boton onClick={() => cargar(lista.length)} disabled={cargando}>Ver {POR_PAGINA} más</Boton></div>
      )}
    </div>
  );
}
