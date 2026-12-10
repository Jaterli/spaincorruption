import { LineChart } from "../components/graficos/LineChart";
import type { FilaTip } from "../components/Tooltip";
import { Panel } from "../components/Panel";
import { Tabla } from "../components/Tabla";
import { completar, num } from "../lib/formato";
import type { FilaContraste } from "../lib/tipos";

/** Desde el primer año con noticias o datos del CGPJ: los índices internacionales empiezan en 1996 y aplastarían el resto */
export function recortarContraste(filas: FilaContraste[]) {
  const primero = filas.find((d) => d.indice != null || d.procesados != null);
  if (!primero) return [];
  return completar(filas.filter((d) => d.periodo >= primero.periodo), "anio",
    { indice: null, casos: null, procesados: null, condenas: null, absoluciones: null, ipc: null, wgi: null });
}

const GRAFICOS: [keyof FilaContraste, string, string, (d: FilaContraste) => FilaTip[]][] = [
  ["indice", "Índice de noticias", "100 = media del periodo", (d) => [[num(d.indice, 1), "índice", true], [num(d.casos), "casos"]]],
  ["procesados", "Personas procesadas por corrupción", "CGPJ · auto de procesamiento o de apertura de juicio oral", (d) => [[num(d.procesados), "personas procesadas", true]]],
  ["condenas", "Sentencias condenatorias", "CGPJ · total o parcialmente condenatorias", (d) => [[num(d.condenas), "condenatorias", true], [num(d.absoluciones), "absolutorias"]]],
  ["ipc", "Índice de Percepción de la Corrupción", "Transparency International · 0–100, más alto = menos corrupción percibida", (d) => [[num(d.ipc), "de 100", true]]],
  ["wgi", "Control de la corrupción", "Banco Mundial (WGI) · 0–100, más alto = mejor control", (d) => [[num(d.wgi, 1), "de 100", true]]],
];

export function ContrastePanel({ filas }: { filas: FilaContraste[] }) {
  if (!filas.length) return null;
  return (
    <Panel id="panel-contraste" titulo="Noticias frente a datos oficiales"
      nota="¿El ruido en los medios se corresponde con procesos judiciales reales y con lo que miden los índices internacionales? Datos anuales; cada gráfico tiene su propia escala."
      tabla={() => (
        <Tabla cabeceras={["Año", "Índice noticias", "Procesados (CGPJ)", "Condenas (CGPJ)", "Absoluciones (CGPJ)", "IPC (TI)", "Control corrupción (BM)"]}
          filas={[...filas].reverse().map((d) => [d.periodo, num(d.indice, 1), num(d.procesados), num(d.condenas),
            num(d.absoluciones), num(d.ipc), num(d.wgi, 1)])} />
      )}>
      <div className="mt-2 grid grid-cols-[repeat(auto-fit,minmax(320px,1fr))] gap-x-7 gap-y-5">
        {GRAFICOS.map(([campo, titulo, detalle, filasTip]) => (
          <div key={campo}>
            <h3 className="mb-1.5 text-[13px] font-semibold text-texto-2">{titulo}</h3>
            <p className="-mt-1 mb-1 min-h-[2.6em] text-[11px] text-texto-2">{detalle}</p>
            <LineChart datos={filas} valor={(d) => d[campo] as number | null} nombre={titulo} alto={170}
              referencia={campo === "indice" ? 100 : undefined} filasTip={filasTip} />
          </div>
        ))}
      </div>
    </Panel>
  );
}
