import { useState } from "react";
import { EnfoqueChart } from "../components/graficos/EnfoqueChart";
import { Boton, Panel } from "../components/Panel";
import { Tabla } from "../components/Tabla";
import { num, signo } from "../lib/formato";
import type { Medios } from "../lib/tipos";
import { PANELES } from "./textos";

const INICIALES = 25;

export function MediosPanel({ datos }: { datos: Medios | null }) {
  const [todos, setTodos] = useState(false);
  if (!datos?.medios.length) return null;
  // Los más grandes (vienen ordenados por noticias) y, dentro de ellos, por inclinación
  const visibles = [...(todos ? datos.medios : datos.medios.slice(0, INICIALES))].sort((a, b) => b.inclinacion - a.inclinacion);
  return (
    <Panel id="panel-medios" titulo={PANELES.medios.titulo} nota={PANELES.medios.nota(datos.minimo)}
      tabla={() => (
        <Tabla cabeceras={["Medio", "Noticias", "PP − PSOE", ...datos.partidos.map((p) => `${p} (dif.)`)]}
          filas={visibles.map((d) => [d.medio, num(d.noticias), `${signo(d.inclinacion)} ± ${num(d.margen, 1)}`,
            ...datos.partidos.map((p) => (d.partidos[p] ? `${signo(d.partidos[p].delta)} (${num(d.partidos[p].obs, 1)} %)` : "–"))])} />
      )}>
      <EnfoqueChart medios={visibles} />
      {datos.medios.length > INICIALES && (
        <div className="mt-4 flex justify-center">
          <Boton onClick={() => setTodos((t) => !t)}>
            {todos ? `Ver solo los ${INICIALES} con más noticias` : `Ver los ${datos.medios.length} medios`}
          </Boton>
        </div>
      )}
    </Panel>
  );
}
