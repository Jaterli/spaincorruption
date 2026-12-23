import { Fragment } from "react";
import { Pagina, Pie, type PaginaLegal } from "../components/Pie";
import { ACTUALIZADO, LEGAL } from "./textos";

/** Aviso legal, privacidad y cookies: la página la dice el HTML de entrada (data-pagina) */
export function LegalApp({ pagina }: { pagina: PaginaLegal }) {
  const t = LEGAL[pagina];
  return (
    <Pagina>
      {/* Cabecera con ancho de lectura y el texto en una tarjeta a todo el ancho del menú, como Metodología;
          dentro, los párrafos con un ancho de lectura cómodo */}
      <main>
        <header className="mb-5 max-w-[820px]">
          <h1 className="mb-2 text-[28px] font-bold tracking-tight">{t.titulo}</h1>
          <p className="m-0 text-texto-2">{t.resumen} Última actualización: {ACTUALIZADO}.</p>
        </header>
        <section className="mb-4 rounded-xl bg-superficie-1 px-5 py-[18px] sm:px-7">
          <div className="max-w-[820px] [&_li]:mb-1 [&_li]:leading-relaxed [&_p]:mb-3 [&_p]:leading-relaxed [&_ul]:mb-3 [&_ul]:list-disc [&_ul]:pl-[1.2em]">
            {t.secciones.map(([h, cuerpo], i) => (
              <Fragment key={h}>
                <h2 className={`${i ? "mt-7" : "mt-1"} mb-2 text-lg font-bold`}>{h}</h2>
                {cuerpo}
              </Fragment>
            ))}
          </div>
        </section>
      </main>
      <Pie actual={pagina} />
    </Pagina>
  );
}
