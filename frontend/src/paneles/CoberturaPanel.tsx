import { LineChart } from "../components/graficos/LineChart";
import { Panel } from "../components/Panel";
import { num } from "../lib/formato";
import type { PuntoCobertura } from "../lib/tipos";
import { PANELES } from "./textos";

export function CoberturaPanel({ datos }: { datos: PuntoCobertura[] }) {
  if (!datos.length) return null;
  return (
    <Panel id="panel-cobertura" titulo={PANELES.cobertura.titulo} nota={PANELES.cobertura.nota}>
      <LineChart datos={datos} valor={(d) => d.volumen} nombre="Cobertura" fmt={(v) => `${num(v, v < 1 ? 2 : 1)} %`}
        filasTip={(d) => [[`${num(d.volumen, 3)} %`, "de los artículos", true], [num(d.tono, 2), "tono medio"]]} />
    </Panel>
  );
}
