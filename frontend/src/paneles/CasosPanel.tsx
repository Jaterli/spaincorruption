import { BarChart } from "../components/graficos/BarChart";
import { LineChart } from "../components/graficos/LineChart";
import { Panel, Subtitulo } from "../components/Panel";
import { num } from "../lib/formato";
import type { PuntoSerie } from "../lib/tipos";

export function CasosPanel({ serie, alPulsar }: { serie: PuntoSerie[]; alPulsar: (d: PuntoSerie) => void }) {
  return (
    <Panel titulo="Casos distintos y gravedad media" nota="Un mismo titular publicado en varios medios cuenta como un caso.">
      <div className="grid grid-cols-1 gap-6 md:grid-cols-2">
        <div>
          <Subtitulo>Casos por periodo</Subtitulo>
          <BarChart datos={serie} valor={(d) => d.historias} nombre="Casos" alPulsar={alPulsar}
            filasTip={(d) => [[num(d.historias), "casos", true], [num(d.noticias), "noticias"]]} />
        </div>
        <div>
          <Subtitulo>Gravedad media (1–10)</Subtitulo>
          <LineChart datos={serie} valor={(d) => (d.historias ? d.gravedad : null)} nombre="Gravedad media" alto={200}
            fmt={(v) => num(v, v % 1 ? 1 : 0)} filasTip={(d) => [[num(d.gravedad, 2), "gravedad media", true]]} />
        </div>
      </div>
    </Panel>
  );
}
