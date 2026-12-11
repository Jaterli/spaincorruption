import { LineChart } from "../components/graficos/LineChart";
import { Aviso, Panel } from "../components/Panel";
import { Tabla } from "../components/Tabla";
import { etiquetaPeriodo, num } from "../lib/formato";
import type { Estado, Gobierno, Granularidad, PuntoSerie } from "../lib/tipos";
import { PANELES } from "./textos";

interface Props {
  serie: PuntoSerie[];
  gobiernos: Gobierno[];
  granularidad: Granularidad;
  estado: Estado | null;
  alPulsar: (d: PuntoSerie) => void;
}

export function IndicePanel({ serie, gobiernos, granularidad, estado, alPulsar }: Props) {
  const relleno = estado && !estado.historico_completo && estado.historico_desde
    ? new Date(estado.historico_desde).toLocaleDateString("es-ES", { month: "long", year: "numeric" })
    : null;
  return (
    <Panel id="panel-indice" titulo={PANELES.indice.titulo} nota={PANELES.indice.nota}
      tabla={() => (
        <Tabla cabeceras={["Periodo", "Índice", "Casos", "Noticias", "Gravedad media", "Condenas (≥8)", "Titulares (GKG)"]}
          filas={[...serie].reverse().map((d) => [etiquetaPeriodo(d.periodo, true), num(d.indice, 1), num(d.historias),
            num(d.noticias), num(d.gravedad, 1), num(d.graves), num(d.titulares)])} />
      )}>
      {relleno && <Aviso>Histórico en construcción: ya hay datos desde {relleno}. Se irá completando en los próximos días.</Aviso>}
      <LineChart datos={serie} valor={(d) => d.indice} nombre="Índice" referencia={100} alPulsar={alPulsar}
        bandas={granularidad === "mes"
          ? gobiernos.map((g) => ({ desde: g.primer_mes, hasta: g.ultimo_mes, nombre: g.nombre, titulo: `${g.nombre} (${g.partidos})` }))
          : []}
        filasTip={(d) => [[num(d.indice, 1), "índice", true], [num(d.historias), "casos"], [num(d.graves), "condenas (≥8)"],
          ...(d.titulares ? [[num(d.titulares), "titulares de prensa"] as [string, string]] : [])]} />
      <Gobiernos gobiernos={gobiernos} />
    </Panel>
  );
}

/** Índice medio de cada Gobierno, bajo la gráfica principal */
function Gobiernos({ gobiernos }: { gobiernos: Gobierno[] }) {
  const filas = gobiernos.filter((g) => g.indice != null);
  if (!filas.length) return null;
  return (
    <div className="mt-3.5">
      <h3 className="mb-2 text-[13px] font-semibold">Índice medio por Gobierno</h3>
      <ul className="m-0 grid list-none grid-cols-[repeat(auto-fill,minmax(min(100%,230px),1fr))] gap-x-[18px] gap-y-1.5 p-0">
        {filas.map((g) => (
          <li key={g.nombre} className="grid grid-cols-[auto_1fr] items-baseline gap-x-2.5">
            <strong className="row-span-2 min-w-[2.2em] text-right text-xl tabular-nums">{num(g.indice)}</strong>
            <span className="text-[13px] font-semibold">{g.nombre}</span>
            <span className="text-xs text-texto-2">
              {g.partidos} · {etiquetaPeriodo(g.primer_mes, true)} – {etiquetaPeriodo(g.ultimo_mes, true)}
              {g.parcial ? " · en curso" : g.meses < 12 ? ` · solo ${g.meses} meses con datos` : ""}
            </span>
          </li>
        ))}
      </ul>
    </div>
  );
}
