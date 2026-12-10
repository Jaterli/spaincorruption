import { LineChart } from "../components/graficos/LineChart";
import { Panel } from "../components/Panel";
import { num } from "../lib/formato";
import type { PuntoCobertura } from "../lib/tipos";

export function CoberturaPanel({ datos }: { datos: PuntoCobertura[] }) {
  if (!datos.length) return null;
  return (
    <Panel id="panel-cobertura" titulo="Peso de la corrupción en la prensa española"
      nota="Porcentaje de los titulares de medios españoles recogidos por GDELT (unos 10.000 al día) que tratan de corrupción. Como está dividido entre el total, no depende de cuántos medios se lean cada día.">
      <LineChart datos={datos} valor={(d) => d.volumen} nombre="Cobertura" fmt={(v) => `${num(v, v < 1 ? 2 : 1)} %`}
        filasTip={(d) => [[`${num(d.volumen, 3)} %`, "de los artículos", true], [num(d.tono, 2), "tono medio"]]} />
    </Panel>
  );
}
