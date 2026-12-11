import { useEffect, useState, type ReactNode } from "react";
import { PanelCargando } from "../components/Panel";
import { Pagina, Pie } from "../components/Pie";
import { TooltipProvider } from "../components/Tooltip";
import { api } from "../lib/api";
import { completar } from "../lib/formato";
import type { FilaContraste, PuntoCobertura } from "../lib/tipos";
import { CoberturaPanel } from "../paneles/CoberturaPanel";
import { ContrastePanel, recortarContraste } from "../paneles/ContrastePanel";
import { PANELES } from "../paneles/textos";
import { ACTUALIZACION, API, LIMITACIONES, PASOS, PRECISION, PRECISION_NOTA, TEXTOS } from "./textos";

const Seccion = ({ id, titulo, children }: { id: string; titulo: string; children: ReactNode }) => (
  <section id={id} className="mb-4 scroll-mt-4 rounded-xl bg-superficie-1 px-5 py-[18px]">
    <h2 className="mb-2 text-[17px] font-bold">{titulo}</h2>
    {children}
  </section>
);

export function MetodologiaApp() {
  const [contraste, setContraste] = useState<FilaContraste[] | null>(null);
  const [cobertura, setCobertura] = useState<PuntoCobertura[] | null>(null);
  useEffect(() => {
    api<FilaContraste[]>("contraste").then((f) => setContraste(recortarContraste(f))).catch(() => setContraste([]));
    api<PuntoCobertura[]>("cobertura", { granularidad: "mes" })
      .then((c) => setCobertura(completar(c, "mes", { volumen: null, tono: null }))).catch(() => setCobertura([]));
  }, []);

  return (
    <TooltipProvider>
      <Pagina seccion="/metodologia/">
        <header className="mb-5 max-w-[820px]">
          <h1 className="mb-2 text-[28px] font-bold tracking-tight">{TEXTOS.titulo}</h1>
          <p className="text-texto-2">{TEXTOS.entradilla}</p>
          <nav aria-label="En esta página" className="mt-3 flex flex-wrap gap-x-4 gap-y-1 text-sm">
            {[["#calculo", "Cómo se calcula"], ["#precision", "Precisión de la IA"], ["#contraste", "Datos oficiales"],
              ["#cobertura", "Peso en la prensa"], ["#limitaciones", "Limitaciones"], ["#datos", "Datos abiertos"]].map(([h, t]) => (
              <a key={h} href={h}>{t}</a>
            ))}
          </nav>
        </header>

        <Seccion id="calculo" titulo="Cómo se calcula">
          <ol className="my-2 list-decimal space-y-1.5 pl-5">
            {PASOS.map(([t, x]) => <li key={t}><strong>{t}</strong> {x}</li>)}
          </ol>
        </Seccion>

        <Seccion id="precision" titulo="Precisión de la clasificación con IA">
          <div className="overflow-x-auto">
            <table className="max-w-[720px]">
              <thead><tr><th>Qué se mide</th><th className="text-right">IA</th><th className="text-right">Reglas por palabras clave</th></tr></thead>
              <tbody>
                {PRECISION.map(([m, ia, reglas]) => (
                  <tr key={m}><td>{m}</td><td className="text-right font-semibold tabular-nums">{ia}</td><td className="text-right tabular-nums text-texto-2">{reglas}</td></tr>
                ))}
              </tbody>
            </table>
          </div>
          <p className="mt-3 mb-0 text-[13px] text-texto-2">{PRECISION_NOTA}</p>
        </Seccion>

        <div id="contraste" className="scroll-mt-4">
          {contraste ? <ContrastePanel filas={contraste} /> : <PanelCargando titulo={PANELES.contraste.titulo} nota={PANELES.contraste.nota} alto={PANELES.contraste.alto} />}
        </div>
        <div id="cobertura" className="scroll-mt-4">
          {cobertura ? <CoberturaPanel datos={cobertura} /> : <PanelCargando titulo={PANELES.cobertura.titulo} nota={PANELES.cobertura.nota} alto={PANELES.cobertura.alto} />}
        </div>

        <Seccion id="limitaciones" titulo="Limitaciones">
          <ul className="my-2 list-disc space-y-1.5 pl-5">
            {LIMITACIONES.map((l, i) => <li key={i}>{l}</li>)}
          </ul>
        </Seccion>

        <Seccion id="actualizacion" titulo="Cada cuánto se actualiza">
          <dl className="my-2 grid grid-cols-[max-content_1fr] gap-x-5 gap-y-1.5">
            {ACTUALIZACION.map(([c, q]) => <div key={c} className="contents"><dt className="font-semibold">{c}</dt><dd className="m-0">{q}</dd></div>)}
          </dl>
        </Seccion>

        <Seccion id="datos" titulo="Datos abiertos">
          <p className="mb-2">Todos los datos de la web se pueden descargar en JSON, sin registro. Si los usas, cita la fuente y recuerda que miden la corrupción en las noticias, no la corrupción real.</p>
          <ul className="m-0 list-none space-y-1 p-0 text-[13px]">
            {API.map(([ruta, d]) => (
              <li key={ruta}><a href={ruta} className="font-mono">{ruta}</a> <span className="text-texto-2">— {d}</span></li>
            ))}
          </ul>
        </Seccion>
        <Pie />
      </Pagina>
    </TooltipProvider>
  );
}
