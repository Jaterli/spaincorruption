import { useEffect, useRef, useState } from "react";
import { PanelCargando } from "./components/Panel";
import { Pagina, Pie } from "./components/Pie";
import { TooltipProvider } from "./components/Tooltip";
import { api } from "./lib/api";
import { completar } from "./lib/formato";
import type { AnioPartidos, Estado, Gobierno, Granularidad, Medios, PuntoSerie, Resumen } from "./lib/tipos";
import { Cabecera, Filtros, Kpis } from "./paneles/Cabecera";
import { CasosPanel } from "./paneles/CasosPanel";
import { IndicePanel } from "./paneles/IndicePanel";
import { MediosPanel } from "./paneles/MediosPanel";
import { NoticiasPanel } from "./paneles/NoticiasPanel";
import { PartidosPanel } from "./paneles/PartidosPanel";
import { TribunalesPanel } from "./paneles/TribunalesPanel";
import { UltimasPanel } from "./paneles/UltimasPanel";
import { PANELES } from "./paneles/textos";

interface Datos {
  resumen: Resumen;
  estado: Estado;
  serie: PuntoSerie[];
  enCurso: PuntoSerie | null;
  gobiernos: Gobierno[];
  partidos: AnioPartidos[];
  medios: Medios | null;
}

const VACIO_SERIE = { historias: 0, noticias: 0, carga: 0, gravedad: null, graves: 0, indice: 0 };

export function App() {
  const [granularidad, setGranularidad] = useState<Granularidad>("mes");
  const [fuente, setFuente] = useState("");
  const [periodo, setPeriodo] = useState<string | null>(null);
  const [datos, setDatos] = useState<Datos | null>(null);
  const [error, setError] = useState(false);
  const tituloNoticias = useRef<HTMLHeadingElement>(null);

  useEffect(() => {
    let vigente = true;
    (async () => {
      const [resumen, serie, estado, gobiernos, partidos, medios] = await Promise.all([
        api<Resumen>("resumen"),
        api<PuntoSerie[]>("serie", { granularidad, fuente }),
        api<Estado>("estado"),
        api<Gobierno[]>("gobiernos", { fuente }),
        api<AnioPartidos[]>("partidos", { fuente }),
        api<Medios>("medios").catch(() => null),
      ]);
      if (!vigente) return;
      setDatos({
        resumen, estado, gobiernos, partidos, medios,
        // El periodo en curso no se dibuja: un mes a medias parecería una caída
        enCurso: serie.find((d) => d.parcial) ?? null,
        serie: completar(serie.filter((d) => !d.parcial), granularidad, VACIO_SERIE),
      });
      setError(false);
    })().catch((e) => { console.error(e); if (vigente) setError(true); });
    return () => { vigente = false; };
  }, [granularidad, fuente]);

  const irAlPeriodo = (d: { periodo: string }) => {
    setPeriodo(d.periodo);
    tituloNoticias.current?.scrollIntoView({ behavior: "smooth" });
  };
  const hayDatos = !!datos?.serie.length;

  return (
    <TooltipProvider>
      <Pagina seccion="/">
        <Cabecera estado={datos?.estado ?? null} />
        <Filtros granularidad={granularidad} fuente={fuente}
          onGranularidad={(g) => { setGranularidad(g); setPeriodo(null); }} onFuente={setFuente} />
        {datos && <Kpis resumen={datos.resumen} serie={datos.serie} enCurso={datos.enCurso} />}
        <UltimasPanel />
        <TribunalesPanel />
        {(error || (datos && !hayDatos && !datos.resumen.total)) && (
          <div className="mb-4 rounded-xl bg-superficie-1 p-5">
            <h2 className="text-[17px] font-bold">Estamos preparando los datos</h2>
            <p>La primera descarga de noticias está en marcha. Vuelve a entrar dentro de un rato.</p>
          </div>
        )}
        {!datos && !error && (
          // Mientras cargan (y en el HTML prerenderizado): títulos y explicaciones, sin saltos al llegar los datos
          (["indice", "casos", "partidos", "medios"] as const).map((k) => {
            const p = PANELES[k];
            return <PanelCargando key={k} titulo={p.titulo} nota={typeof p.nota === "function" ? p.nota(300) : p.nota} alto={p.alto} />;
          })
        )}
        {datos && hayDatos && (
          <>
            <IndicePanel serie={datos.serie} gobiernos={datos.gobiernos} granularidad={granularidad} estado={datos.estado} alPulsar={irAlPeriodo} />
            <CasosPanel serie={datos.serie} alPulsar={irAlPeriodo} />
          </>
        )}
        {datos && (
          <>
            <PartidosPanel partidos={datos.partidos} />
            <MediosPanel datos={datos.medios} />
          </>
        )}
        <NoticiasPanel ref={tituloNoticias} periodo={periodo} onQuitarPeriodo={() => setPeriodo(null)} />
        <section id="metodo" className="mb-4 rounded-xl bg-superficie-1 px-5 py-[18px]">
          <h2 className="text-[17px] font-bold">Cómo se calcula</h2>
          <p className="mt-2 mb-0">
            Titulares de cientos de medios españoles (GDELT y RSS), filtrados por palabras clave y agrupados en casos. Una IA clasifica cada caso (si es corrupción en España, si es un hecho, una acusación o una opinión, su fase judicial y los partidos implicados) y un programa le da una gravedad de 1 a 10 según la fase. El índice suma la gravedad de cada mes por cada 10.000 titulares y la compara con la media. Mide la corrupción que aparece en las noticias, no la corrupción real.{" "}
            <a href="/metodologia/">Metodología completa, precisión de la IA y comparación con los datos oficiales →</a>
          </p>
        </section>
        <Pie />
      </Pagina>
    </TooltipProvider>
  );
}
