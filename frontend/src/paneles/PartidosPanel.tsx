import { LineChart } from "../components/graficos/LineChart";
import { Aviso, Panel } from "../components/Panel";
import { Tabla } from "../components/Tabla";
import { num } from "../lib/formato";
import { colorPartido, nombrePartido, teñido } from "../lib/partidos";
import type { AnioPartidos } from "../lib/tipos";

/** Años cerrados y partidos con al menos 20 casos, de más a menos */
function preparar(partidos: AnioPartidos[]) {
  const anios = partidos.filter((a) => !a.parcial && a.clasificados > 0);
  const totales: Record<string, number> = {};
  for (const a of anios) for (const [p, n] of Object.entries(a.partidos)) totales[p] = (totales[p] ?? 0) + n;
  const lista = Object.keys(totales).filter((p) => totales[p] >= 20).sort((a, b) => totales[b] - totales[a]);
  return { anios, lista };
}

export const MarcaPartido = ({ partido }: { partido: string }) => (
  <span className="mr-1.5 inline-block size-2 rounded-full align-[1px]" style={{ background: colorPartido(partido) }} />
);

/** Un gráfico pequeño por partido, todos con la misma escala y el color de cada uno */
export function PartidosPanel({ partidos }: { partidos: AnioPartidos[] }) {
  const { anios, lista } = preparar(partidos);
  if (!lista.length) return null;
  const casos = anios.reduce((s, a) => s + a.casos, 0), hechos = anios.reduce((s, a) => s + a.clasificados, 0);
  const datos = (p: string) => anios.map((a) => ({
    periodo: a.periodo, pct: (100 * (a.partidos[p] ?? 0)) / a.clasificados, n: a.partidos[p] ?? 0, total: a.clasificados,
  }));
  const maxY = Math.max(...lista.flatMap((p) => datos(p).map((d) => d.pct)));
  return (
    <Panel id="panel-partidos" titulo="Partidos implicados en los casos"
      nota={<>Porcentaje de los casos de corrupción de cada año cuyo titular presenta como <strong>implicado</strong> a cada partido: el de las personas o instituciones investigadas, acusadas o condenadas, no el que denuncia. Un caso puede implicar a varios partidos, y en la mayoría no se nombra ninguno. Lo clasifica una IA (GLM-5.3 Flash) leyendo el titular: en una muestra de 296 casos coincidió en el 92 % con una clasificación independiente hecha por otra IA (Claude); en la mayoría de las diferencias, uno de los dos prefirió dejar el caso sin partido. Mide presencia en las noticias, no culpabilidad: un partido que gobierna más instituciones tiene más ocasiones de aparecer. Todos los gráficos usan la misma escala.</>}
      tabla={() => (
        <Tabla cabeceras={["Año", "Casos", ...lista.map(nombrePartido)]}
          filas={[...anios].reverse().map((a) => [a.periodo, num(a.clasificados),
            ...lista.map((p) => `${num(a.partidos[p] ?? 0)} (${num((100 * (a.partidos[p] ?? 0)) / a.clasificados, 1)} %)`)])} />
      )}>
      {hechos < casos && <Aviso>Clasificación en curso: {num((100 * hechos) / casos)} % de los casos revisados. Las cifras pueden cambiar.</Aviso>}
      <div className="mt-2 grid grid-cols-[repeat(auto-fit,minmax(240px,1fr))] gap-x-6 gap-y-3.5">
        {lista.map((p) => (
          <div key={p} style={teñido(p)}>
            <h3 className="mb-0.5 text-[13px] font-semibold text-texto-2"><MarcaPartido partido={p} />{nombrePartido(p)}</h3>
            <LineChart datos={datos(p)} valor={(d) => d.pct} nombre={`Casos con ${p} implicado`} alto={150} maxY={maxY}
              fmt={(v) => `${num(v)} %`}
              filasTip={(d) => [[`${num(d.pct, 1)} %`, "de los casos", colorPartido(p)], [num(d.n), `casos de ${num(d.total)}`]]} />
          </div>
        ))}
      </div>
    </Panel>
  );
}
