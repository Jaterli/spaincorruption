/**
 * Menú común de todas las páginas. La sección de últimas noticias la genera el servidor
 * (corrupcion/plantillas/base.html) y repite este mismo HTML: si cambias los enlaces o las
 * clases, cámbialos también allí.
 */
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

export function Menu({ actual }: { actual?: Seccion }) {
  return (
    <nav aria-label="Secciones" className="mb-6 flex flex-wrap items-center justify-between gap-x-6 gap-y-2 border-b border-rejilla pb-3">
      <a href="/" className="text-[15px] font-bold text-texto no-underline">Índice de corrupción en España</a>
      <ul className="m-0 -mb-px flex list-none gap-x-5 overflow-x-auto p-0 text-sm">
        {SECCIONES.map(([url, texto]) => (
          <li key={url}>
            <a href={url} aria-current={url === actual ? "page" : undefined}
              className={`${enlace} ${url === actual ? "!border-texto font-semibold !text-texto" : ""}`}>{texto}</a>
          </li>
        ))}
      </ul>
    </nav>
  );
}
