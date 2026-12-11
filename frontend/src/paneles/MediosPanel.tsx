import { EnfoqueChart } from "../components/graficos/EnfoqueChart";
import { Panel } from "../components/Panel";
import { Tabla } from "../components/Tabla";
import { num, signo } from "../lib/formato";
import type { Medios } from "../lib/tipos";
import { PANELES } from "./textos";

/** En la portada, los que más noticias publican: el resto y la ficha de cada uno, en /medios/ */
const EN_PORTADA = 12;

export function MediosPanel({ datos }: { datos: Medios | null }) {
  if (!datos?.medios.length) return null;
  // Los más grandes (vienen ordenados por noticias) y, dentro de ellos, por inclinación
  const visibles = [...datos.medios.slice(0, EN_PORTADA)].sort((a, b) => b.inclinacion - a.inclinacion);
  return (
    <Panel id="panel-medios" titulo={PANELES.medios.titulo} nota={PANELES.medios.nota(datos.minimo)}
      accion={<a href="/medios/" className="text-[13px]">Los {datos.medios.length} medios y su ficha →</a>}
      tabla={() => (
        <Tabla cabeceras={["Medio", "Noticias", "PP − PSOE", ...datos.partidos.map((p) => `${p} (dif.)`)]}
          filas={visibles.map((d) => [d.medio, num(d.noticias), `${signo(d.inclinacion)} ± ${num(d.margen, 1)}`,
            ...datos.partidos.map((p) => (d.partidos[p] ? `${signo(d.partidos[p].delta)} (${num(d.partidos[p].obs, 1)} %)` : "–"))])} />
      )}>
      <EnfoqueChart medios={visibles} alPulsar={(m) => { location.href = `/medios/#medio=${encodeURIComponent(m.medio)}`; }} />
    </Panel>
  );
}
