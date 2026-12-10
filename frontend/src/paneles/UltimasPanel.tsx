import { useEffect, useState } from "react";
import { api } from "../lib/api";
import { colorPartido } from "../lib/partidos";

interface Caso {
  id: string;
  resumen: string;
  ultima: string;
  fase: string | null;
  gravedad: number;
  medios: number;
  partidos: string[];
}

const fecha = (d: string) => new Date(d + "T12:00:00").toLocaleDateString("es-ES", { day: "numeric", month: "long" });

/** Adelanto de la sección de últimas noticias (/ultimas-noticias/, que genera el servidor) */
export function UltimasPanel() {
  const [casos, setCasos] = useState<Caso[] | null>(null);
  useEffect(() => {
    api<Caso[]>("ultimas", { limite: 5 }).then(setCasos).catch(() => setCasos([]));
  }, []);
  if (casos && !casos.length) return null;
  return (
    <section className="mb-4 rounded-xl bg-superficie-1 px-5 py-[18px]">
      <div className="mb-2 flex items-baseline justify-between gap-3">
        <h2 className="text-[17px] font-bold">Últimas noticias</h2>
        <a href="/ultimas-noticias/" className="text-[13px] text-texto-2">Ver todas →</a>
      </div>
      {!casos ? (
        <div className="h-48 animate-pulse rounded-lg bg-rejilla/40" aria-hidden="true" />
      ) : (
        <ul className="m-0 list-none divide-y divide-rejilla p-0">
          {casos.map((c) => (
            <li key={c.id} className="py-2.5">
              <a href={`/ultimas-noticias/#caso-${c.id}`} className="font-semibold no-underline hover:underline">{c.resumen}</a>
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
      )}
    </section>
  );
}
