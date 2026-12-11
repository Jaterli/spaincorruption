import { Menu, type Seccion } from "./Menu";

const LEGALES = [["aviso-legal", "Aviso legal"], ["privacidad", "Privacidad"], ["cookies", "Cookies"]] as const;
export type PaginaLegal = (typeof LEGALES)[number][0];

const enlace = "text-texto-2 no-underline border-b border-transparent transition-colors hover:text-texto hover:border-current focus-visible:text-texto focus-visible:border-current";

/** Pie de todas las páginas: aviso, crédito y enlaces legales (los separadores van en el HTML) */
export function Pie({ actual }: { actual?: PaginaLegal }) {
  return (
    <footer className="mt-12 border-t border-rejilla pt-5 text-[13px]/relaxed text-texto-2">
      <p className="mb-3.5 max-w-[760px]">
        Este índice mide la corrupción que aparece en las noticias, no la corrupción real. Los titulares son los que publicaron los medios: aparecer en ellos no implica culpabilidad, y rige la presunción de inocencia.
      </p>
      <div className="flex flex-col items-start gap-x-8 gap-y-2.5 sm:flex-row sm:flex-wrap sm:items-center sm:justify-between">
        <p className="m-0">
          Un proyecto de <a className={enlace} href="https://jaterli.com" target="_blank" rel="noopener">Jaterli</a>
          <span className="mx-2 text-eje" aria-hidden="true">·</span>
          Datos: GDELT, CGPJ, Transparency International y Banco Mundial
        </p>
        <nav aria-label="Información legal">
          <ul className="m-0 flex list-none flex-wrap items-center p-0">
            {LEGALES.map(([url, texto], i) => (
              <li key={url}>
                {i > 0 && <span className="mx-2 text-eje" aria-hidden="true">·</span>}
                <a href={`/${url}/`} aria-current={url === actual ? "page" : undefined}
                  className={`${enlace} ${url === actual ? "font-semibold text-texto" : ""}`}>{texto}</a>
              </li>
            ))}
          </ul>
        </nav>
      </div>
    </footer>
  );
}

/** Contenedor común de todas las páginas, con el menú arriba (seccion = la página actual) */
export const Pagina = ({ seccion, children }: { seccion?: Seccion; children: React.ReactNode }) => (
  <div className="mx-auto min-h-screen max-w-[1180px] bg-superficie-0 px-[clamp(16px,4vw,48px)] pt-5 pb-16">
    <Menu actual={seccion} />
    {children}
  </div>
);
