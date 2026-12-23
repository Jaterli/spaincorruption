import { useRef, useState, type KeyboardEvent } from "react";
import { CajaCargando } from "../components/Panel";
import { api } from "../lib/api";
import { useRefresco } from "../lib/useRefresco";
import { colorPartido } from "../lib/partidos";
import { TarjetaNota, type NotaOficial } from "../tribunales/TribunalesApp";

interface Caso {
  id: string;
  resumen: string;
  ultima: string;
  fase: string | null;
  gravedad: number;
  medios: number;
  partidos: string[];
  url: string;
}

/** Alto de la lista: lo que no cabe se ve desplazándose dentro de la tarjeta */
const ALTO = 300;
const ULTIMAS = 20;
const NOTAS = 10;
/** Con la portada abierta, las dos listas se recargan cada hora (los datos cambian cada 15 minutos) */
const REFRESCO = 60 * 60 * 1000;

const PESTANAS = [
  { id: "ultimas", titulo: "Últimas noticias", corto: "Últimas noticias", enlace: "/ultimas-noticias/", nota: null },
  // En móvil, «Tribunales»: el título entero no cabe junto a la otra pestaña y «Ver todas»
  { id: "tribunales", titulo: "Lo que dicen los tribunales", corto: "Tribunales", enlace: "/tribunales/",
    nota: "Sentencias, imputaciones y juicios de corrupción comunicados por el Consejo General del Poder Judicial." },
] as const;
type Pestana = (typeof PESTANAS)[number]["id"];

const fecha = (d: string) => new Date(d + "T12:00:00").toLocaleDateString("es-ES", { day: "numeric", month: "long" });

/**
 * Actualidad en la portada: una tarjeta con dos pestañas (las últimas noticias de la prensa,
 * por defecto, y lo que dicen los tribunales), con alto fijo y desplazamiento vertical.
 * Las dos listas se cargan a la vez y la oculta se conserva: al cambiar de pestaña no hay
 * espera ni se pierde la posición. Pestañas accesibles: flechas, Inicio y Fin para moverse.
 */
export function ActualidadPanel() {
  const [activa, setActiva] = useState<Pestana>("ultimas");
  const botones = useRef<Record<string, HTMLButtonElement | null>>({});
  const actual = PESTANAS.find((p) => p.id === activa)!;

  const teclado = (ev: KeyboardEvent) => {
    const i = PESTANAS.findIndex((p) => p.id === activa);
    const n = PESTANAS.length;
    const destino = { ArrowRight: (i + 1) % n, ArrowLeft: (i - 1 + n) % n, Home: 0, End: n - 1 }[ev.key];
    if (destino === undefined) return;
    ev.preventDefault();
    setActiva(PESTANAS[destino].id);
    botones.current[PESTANAS[destino].id]?.focus();
  };

  return (
    <section className="mb-4 rounded-xl bg-superficie-1 px-5 pt-3 pb-3">
      <div className="mb-2 flex items-end justify-between gap-3 border-b border-rejilla">
        <div role="tablist" aria-label="Actualidad" className="-mb-px flex gap-x-5 overflow-x-auto" onKeyDown={teclado}>
          {PESTANAS.map((p) => {
            const sel = p.id === activa;
            return (
              <button key={p.id} type="button" role="tab" id={`pestana-${p.id}`} aria-selected={sel} aria-controls={`panel-${p.id}`}
                tabIndex={sel ? 0 : -1} ref={(el) => { botones.current[p.id] = el; }} onClick={() => setActiva(p.id)}
                className={`cursor-pointer whitespace-nowrap border-b-2 pt-1.5 pb-2 text-[16px] transition-colors focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-serie ${sel ? "border-texto font-bold text-texto" : "border-transparent text-texto-2 hover:text-texto"}`}>
                <span className="sm:hidden">{p.corto}</span><span className="hidden sm:inline">{p.titulo}</span>
              </button>
            );
          })}
        </div>
        <a href={actual.enlace} className="mb-2 shrink-0 text-[13px] text-texto-2">Ver todas →</a>
      </div>
      {PESTANAS.map((p) => (
        <div key={p.id} role="tabpanel" id={`panel-${p.id}`} aria-labelledby={`pestana-${p.id}`} hidden={p.id !== activa}>
          {p.nota && <p className="mb-1 text-[13px] text-texto-2">{p.nota}</p>}
          {/* tabIndex: con teclado también se puede desplazar la lista */}
          <div tabIndex={0} style={{ height: ALTO }}
            className="-mr-3 overflow-y-auto pr-3 [scrollbar-width:thin] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-serie">
            {p.id === "ultimas" ? <ListaUltimas /> : <ListaTribunales />}
          </div>
        </div>
      ))}
    </section>
  );
}

function ListaUltimas() {
  const [casos, setCasos] = useState<Caso[] | null>(null);
  // Si ya había casos y falla una recarga, se conservan
  useRefresco(() => { api<Caso[]>("ultimas", { limite: ULTIMAS }).then(setCasos).catch(() => setCasos((c) => c ?? [])); }, REFRESCO);
  if (!casos) return <CajaCargando alto={ALTO - 16} className="mt-2" />;
  if (!casos.length) return <p className="py-3 text-[13px] text-texto-2">No hay casos de corrupción en los últimos días.</p>;
  return (
    <ul className="m-0 list-none divide-y divide-rejilla p-0">
      {casos.map((c) => (
        <li key={c.id} className="py-2.5">
          <a href={c.url} className="font-semibold no-underline hover:underline">{c.resumen}</a>
          <div className="mt-0.5 flex flex-wrap items-center gap-x-3 text-xs text-texto-2">
            <span>{fecha(c.ultima)}</span>
            <span>{c.fase ? c.fase[0].toUpperCase() + c.fase.slice(1) : "Mención"}</span>
            {c.partidos.map((p) => (
              <span key={p} className="inline-flex items-center gap-1">
                <span className="inline-block size-2 rounded-full" style={{ background: colorPartido(p) }} />{p === "Otro" ? "Otros" : p}
              </span>
            ))}
            <span>{c.medios === 1 ? "1 medio" : `${c.medios} medios`}</span>
          </div>
        </li>
      ))}
    </ul>
  );
}

function ListaTribunales() {
  const [notas, setNotas] = useState<NotaOficial[] | null>(null);
  useRefresco(() => {
    api<{ notas: NotaOficial[] }>("tribunales", { limite: NOTAS }).then((r) => setNotas(r.notas)).catch(() => setNotas((n) => n ?? []));
  }, REFRESCO);
  if (!notas) return <CajaCargando alto={ALTO - 16} className="mt-2" />;
  if (!notas.length) return <p className="py-3 text-[13px] text-texto-2">Todavía no hay noticias judiciales de corrupción.</p>;
  return <>{notas.map((n) => <TarjetaNota key={n.id} n={n} breve />)}</>;
}
