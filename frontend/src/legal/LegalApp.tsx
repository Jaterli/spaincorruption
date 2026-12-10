import { Fragment } from "react";
import { Pagina, Pie, type PaginaLegal } from "../components/Pie";
import { ACTUALIZADO, LEGAL } from "./textos";

/** Aviso legal, privacidad y cookies: la página la dice el HTML de entrada (data-pagina) */
export function LegalApp({ pagina }: { pagina: PaginaLegal }) {
  const t = LEGAL[pagina];
  return (
    <Pagina>
      <main className="max-w-[760px] [&_li]:mb-1 [&_li]:leading-relaxed [&_p]:mb-3 [&_p]:leading-relaxed [&_ul]:mb-3 [&_ul]:list-disc [&_ul]:pl-[1.2em]">
        <a href="/" className="mb-[18px] inline-block text-sm no-underline">← Índice de corrupción en España</a>
        <h1 className="mb-1.5 text-[28px] font-bold tracking-tight">{t.titulo}</h1>
        <p className="!mb-7 text-texto-2">{t.resumen} Última actualización: {ACTUALIZADO}.</p>
        {t.secciones.map(([h, cuerpo]) => (
          <Fragment key={h}>
            <h2 className="mt-7 mb-2 text-lg font-bold">{h}</h2>
            {cuerpo}
          </Fragment>
        ))}
      </main>
      <Pie actual={pagina} />
    </Pagina>
  );
}
