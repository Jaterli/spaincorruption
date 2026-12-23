import { useEffect, useRef, useState } from "react";
import { Aviso, Boton, CajaCargando, Nota } from "../components/Panel";
import { Pagina, Pie } from "../components/Pie";
import { api } from "../lib/api";
import { num } from "../lib/formato";
import { nombrePartido } from "../lib/partidos";
import { FASES } from "../medios/textos";
import { MarcaPartido } from "../paneles/PartidosPanel";
import { TEXTOS } from "./textos";

export interface NotaOficial {
  id: number; url: string; titulo: string; extracto: string | null; fecha: string; organo: string | null;
  tipo: string | null; fase: string | null; partidos: string[] | null;
  medios: number | null; enlaces: { medio: string; url: string; titulo: string }[] | null;
}

const POR_PAGINA = 20;
const fechaLarga = (f: string) => new Date(f).toLocaleDateString("es-ES", { day: "numeric", month: "long", year: "numeric" });

/** Una nota del CGPJ: titular y extracto (los del RSS), enlace al original y, si la hay, la prensa que lo contó */
export function TarjetaNota({ n, breve = false }: { n: NotaOficial; breve?: boolean }) {
  const fase = n.fase && FASES[n.fase];
  return (
    <article className="border-b border-rejilla py-4 last:border-0">
      <div className="mb-1 flex flex-wrap items-center gap-x-3 gap-y-1 text-[12px] text-texto-2">
        <time dateTime={n.fecha}>{fechaLarga(n.fecha)}</time>
        {n.organo && <span>{n.organo}</span>}
        {fase && <span className="rounded border border-eje px-1.5 py-px text-texto">{fase[0].toUpperCase() + fase.slice(1)}</span>}
        {(n.partidos ?? []).map((p) => <span key={p}><MarcaPartido partido={p} />{nombrePartido(p)}</span>)}
      </div>
      <h2 className={`m-0 font-bold ${breve ? "text-[15px]" : "text-[17px]"}`}>
        <a href={n.url} target="_blank" rel="noopener" className="no-underline hover:underline">{n.titulo}</a>
      </h2>
      {!breve && n.extracto && <p className="mt-2 mb-2 whitespace-pre-line text-[14px] leading-relaxed">{n.extracto}</p>}
      <div className="mt-1.5 text-[13px]">
        <a href={n.url} target="_blank" rel="noopener">Leer la noticia completa en poderjudicial.es</a>
        <span className="text-texto-2"> · Fuente: Consejo General del Poder Judicial</span>
      </div>
      {!breve && n.enlaces && n.enlaces.length > 0 && (
        <div className="mt-2.5 rounded-lg bg-superficie-0 px-3 py-2 text-[13px]">
          <span className="text-texto-2">Así lo contó la prensa{n.medios ? ` (${num(n.medios)} medio${n.medios > 1 ? "s" : ""})` : ""}: </span>
          {n.enlaces.map((e, i) => (
            <span key={e.url}>{i > 0 && <span className="mx-1.5 text-eje">·</span>}<a href={e.url} target="_blank" rel="noopener nofollow" title={e.titulo}>{e.medio}</a></span>
          ))}
        </div>
      )}
    </article>
  );
}

export function TribunalesApp() {
  const [notas, setNotas] = useState<NotaOficial[]>([]);
  const [total, setTotal] = useState<number | null>(null);
  const [cargando, setCargando] = useState(false);
  const [error, setError] = useState(false);
  const peticion = useRef(0);
  const cargar = (desde: number) => {
    const id = ++peticion.current;
    setCargando(true);
    api<{ total: number; notas: NotaOficial[] }>("tribunales", { desde, limite: POR_PAGINA })
      .then((r) => { if (id !== peticion.current) return; setTotal(r.total); setNotas((l) => (desde ? [...l, ...r.notas] : r.notas)); })
      .catch(() => setError(true))
      .finally(() => id === peticion.current && setCargando(false));
  };
  useEffect(() => { cargar(0); }, []); // eslint-disable-line react-hooks/exhaustive-deps

  return (
    <Pagina seccion="/tribunales/">
      <main>
        <header className="mb-5 max-w-[820px]">
          <h1 className="mb-2 text-[28px] font-bold tracking-tight">{TEXTOS.titulo}</h1>
          <p className="mb-3 text-texto-2">{TEXTOS.entradilla}</p>
          <p className="m-0 border-l-[3px] border-eje pl-3 text-[13px] text-texto-2">{TEXTOS.aviso}</p>
        </header>
        {error && <Aviso>No se han podido cargar las noticias. Prueba a recargar la página.</Aviso>}
        <section className="rounded-xl bg-superficie-1 px-5 py-1">
          {notas.map((n) => <TarjetaNota key={n.id} n={n} />)}
          {!notas.length && (cargando || total == null) && <CajaCargando alto={240} className="my-4" />}
          {!notas.length && !cargando && total === 0 && <Nota className="!my-4">Todavía no hay noticias judiciales de corrupción.</Nota>}
        </section>
        {total != null && notas.length < total && (
          <div className="mt-4 text-center"><Boton onClick={() => cargar(notas.length)} disabled={cargando}>Ver {POR_PAGINA} más</Boton></div>
        )}
        <section id="metodo" className="mt-4 mb-4 rounded-xl bg-superficie-1 px-5 py-[18px]">
          <h2 className="text-[17px] font-bold">Cómo se hace</h2>
          <ol className="my-3 list-decimal space-y-1.5 pl-5">
            {TEXTOS.metodo.map(([t, x]) => <li key={t}><strong>{t}</strong> {x}</li>)}
          </ol>
        </section>
      </main>
      <Pie />
    </Pagina>
  );
}
