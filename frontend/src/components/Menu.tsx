/**
 * Menú común de todas las páginas. La sección de últimas noticias la genera el servidor
 * (corrupcion/plantillas/base.html) y repite este mismo HTML: si cambias los enlaces o las
 * clases, cámbialos también allí.
 *
 * En pantallas anchas (lg), los enlaces en línea; en estrechas, un botón de hamburguesa que
 * despliega la lista. Es un <details>: se abre y se cierra sin JavaScript, así que funciona
 * igual en el HTML prerenderizado y en la plantilla del servidor.
 */
import { useEffect, useRef } from "react";

export const SECCIONES = [
  ["/", "Índice"],
  ["/ultimas-noticias/", "Últimas noticias"],
  ["/tribunales/", "Tribunales"],
  ["/partidos/", "Partidos"],
  ["/acusaciones/", "Acusaciones"],
  ["/medios/", "Medios"],
  ["/metodologia/", "Metodología"],
] as const;

export type Seccion = (typeof SECCIONES)[number][0];

const enlace = "whitespace-nowrap border-b-2 border-transparent py-1 text-texto-2 no-underline transition-colors hover:text-texto focus-visible:text-texto";
const enlaceMovil = "block rounded-md px-3 py-2.5 text-[15px] text-texto no-underline hover:bg-superficie-0";

/** Compacto al bajar más de 40 px; vuelve al tamaño grande al subir por encima de 8 px. Con un
 *  solo umbral, el cambio de alto del propio menú lo haría oscilar justo en el borde */
export function alDesplazar(nav: HTMLElement) {
  const ajustar = () => {
    const y = window.scrollY;
    if (y > 40) nav.setAttribute("data-compacto", "");
    else if (y < 8) nav.removeAttribute("data-compacto");
  };
  window.addEventListener("scroll", ajustar, { passive: true });
  ajustar();
  return () => window.removeEventListener("scroll", ajustar);
}

export function Menu({ actual }: { actual?: Seccion }) {
  const ref = useRef<HTMLElement>(null);
  useEffect(() => (ref.current ? alDesplazar(ref.current) : undefined), []);
  return (
    <nav ref={ref} aria-label="Secciones" className="menu mb-6 flex items-center justify-between gap-x-6 border-b border-rejilla">
      <a href="/" className="menu-marca flex items-center gap-2.5 font-bold text-texto no-underline">
        {/* El mismo dibujo que el favicon; alt vacío: el nombre ya está al lado */}
        <img src="/favicon.svg" alt="" width={36} height={36} className="shrink-0" />
        <span>Índice de corrupción en España</span>
      </a>
      <ul className="m-0 -mb-px hidden list-none gap-x-5 p-0 text-sm lg:flex">
        {SECCIONES.map(([url, texto]) => (
          <li key={url}>
            <a href={url} aria-current={url === actual ? "page" : undefined}
              className={`${enlace} ${url === actual ? "!border-texto font-semibold !text-texto" : ""}`}>{texto}</a>
          </li>
        ))}
      </ul>
      <details className="group lg:hidden">
        <summary aria-label="Menú" className="-my-1 flex size-10 cursor-pointer list-none items-center justify-center rounded-md text-texto hover:bg-superficie-1 [&::-webkit-details-marker]:hidden">
          <svg viewBox="0 0 24 24" className="size-6 group-open:hidden" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" aria-hidden="true"><path d="M4 7h16M4 12h16M4 17h16" /></svg>
          <svg viewBox="0 0 24 24" className="hidden size-6 group-open:block" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" aria-hidden="true"><path d="M6 6l12 12M18 6L6 18" /></svg>
        </summary>
        <ul className="absolute top-full right-0 left-0 z-30 m-0 mt-px list-none rounded-b-xl border border-t-0 border-rejilla bg-superficie-1 p-2 shadow-[0_8px_24px_rgba(0,0,0,.18)]">
          {SECCIONES.map(([url, texto]) => (
            <li key={url}>
              <a href={url} aria-current={url === actual ? "page" : undefined}
                className={`${enlaceMovil} ${url === actual ? "bg-superficie-0 font-semibold" : ""}`}>{texto}</a>
            </li>
          ))}
        </ul>
      </details>
    </nav>
  );
}
