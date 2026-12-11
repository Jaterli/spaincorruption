import { useEffect, useRef, useState } from "react";
import { PanelCargando } from "./components/Panel";
import { Pagina, Pie } from "./components/Pie";
import { TooltipProvider } from "./components/Tooltip";
import { api } from "./lib/api";
import { completar } from "./lib/formato";
import type { AnioPartidos, Estado, FilaContraste, Gobierno, Granularidad, Medios, PuntoCobertura, PuntoSerie, Resumen } from "./lib/tipos";
import { Cabecera, Filtros, Kpis } from "./paneles/Cabecera";
import { CasosPanel } from "./paneles/CasosPanel";
import { CoberturaPanel } from "./paneles/CoberturaPanel";
import { ContrastePanel, recortarContraste } from "./paneles/ContrastePanel";
import { IndicePanel } from "./paneles/IndicePanel";
import { MediosPanel } from "./paneles/MediosPanel";
import { Metodologia } from "./paneles/Metodologia";
import { NoticiasPanel } from "./paneles/NoticiasPanel";
import { PartidosPanel } from "./paneles/PartidosPanel";
import { UltimasPanel } from "./paneles/UltimasPanel";
import { PANELES } from "./paneles/textos";

interface Datos {
  resumen: Resumen;
  estado: Estado;
  serie: PuntoSerie[];
  enCurso: PuntoSerie | null;
  cobertura: PuntoCobertura[];
  contraste: FilaContraste[];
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
      const [resumen, serie, cobertura, estado, contraste, gobiernos, partidos, medios] = await Promise.all([
        api<Resumen>("resumen"),
        api<PuntoSerie[]>("serie", { granularidad, fuente }),
        api<PuntoCobertura[]>("cobertura", { granularidad }),
        api<Estado>("estado"),
        api<FilaContraste[]>("contraste", { fuente }),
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
        cobertura: completar(cobertura, granularidad, { volumen: null, tono: null }),
        contraste: recortarContraste(contraste),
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
        {(error || (datos && !hayDatos && !datos.resumen.total)) && (
          <div className="mb-4 rounded-xl bg-superficie-1 p-5">
            <h2 className="text-[17px] font-bold">Estamos preparando los datos</h2>
            <p>La primera descarga de noticias está en marcha. Vuelve a entrar dentro de un rato.</p>
          </div>
        )}
        {!datos && !error && (
          // Mientras cargan (y en el HTML prerenderizado): títulos y explicaciones, sin saltos al llegar los datos
          (["indice", "casos", "partidos", "medios", "contraste", "cobertura"] as const).map((k) => {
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
            <ContrastePanel filas={datos.contraste} />
            <CoberturaPanel datos={datos.cobertura} />
          </>
        )}
        <NoticiasPanel ref={tituloNoticias} periodo={periodo} onQuitarPeriodo={() => setPeriodo(null)} />
        <Metodologia />
        <Pie />
      </Pagina>
    </TooltipProvider>
  );
}
