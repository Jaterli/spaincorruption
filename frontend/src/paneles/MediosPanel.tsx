import { useState } from "react";
import { EnfoqueChart } from "../components/graficos/EnfoqueChart";
import { Boton, Panel } from "../components/Panel";
import { Tabla } from "../components/Tabla";
import { num, signo } from "../lib/formato";
import type { Medios } from "../lib/tipos";

const INICIALES = 25;

export function MediosPanel({ datos }: { datos: Medios | null }) {
  const [todos, setTodos] = useState(false);
  if (!datos?.medios.length) return null;
  // Los más grandes (vienen ordenados por noticias) y, dentro de ellos, por inclinación
  const visibles = [...(todos ? datos.medios : datos.medios.slice(0, INICIALES))].sort((a, b) => b.inclinacion - a.inclinacion);
  return (
    <Panel id="panel-medios" titulo="Enfoque de cada medio"
      nota={<>Cuánto carga cada medio sus noticias de corrupción sobre el PP o sobre el PSOE, comparado con lo que cabría esperar si en las mismas fechas hubiera publicado lo mismo que la media de la prensa. Así no influye quién gobernaba cuando publicó. <strong>+10</strong> significa que la parte de sus noticias que implica al PP supera en 10 puntos a lo esperado, una vez restado lo mismo para el PSOE. La barra es el margen de error del 95 %: en rojo (PSOE) o azul (PP) los medios cuya inclinación lo supera; en gris, los que no se distinguen del azar. Un enfoque marcado no prueba sesgo por sí solo: también influyen la cobertura regional (un diario balear habla más del Gobierno balear) y la especialización de cada medio. Solo medios con al menos {num(datos.minimo)} noticias de corrupción.</>}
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
