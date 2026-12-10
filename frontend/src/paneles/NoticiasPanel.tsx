import { forwardRef, useCallback, useEffect, useRef, useState } from "react";
import { Boton, BotonEnlace } from "../components/Panel";
import { api } from "../lib/api";
import { etiquetaPeriodo, num } from "../lib/formato";
import type { Noticia } from "../lib/tipos";
import { Campo } from "./Cabecera";

const POR_PAGINA = 20;
const TITULOS = { graves: "Noticias más graves", recientes: "Noticias más recientes", difundidos: "Noticias más difundidas" };

interface Props { periodo: string | null; onQuitarPeriodo: () => void }

/** Casos de 20 en 20 (un caso por fila: el mismo titular en varios medios va junto) */
export const NoticiasPanel = forwardRef<HTMLHeadingElement, Props>(function NoticiasPanel({ periodo, onQuitarPeriodo }, refTitulo) {
  const [minGravedad, setMinGravedad] = useState("8");
  const [orden, setOrden] = useState<"graves" | "recientes" | "difundidos">("graves");
  const [texto, setTexto] = useState("");
  const [busqueda, setBusqueda] = useState("");
  const [filas, setFilas] = useState<Noticia[]>([]);
  const [total, setTotal] = useState<number | null>(null);
  // true de entrada: en el HTML prerenderizado no debe salir «No hay noticias» antes de cargarlas
  const [cargando, setCargando] = useState(true);
  const peticion = useRef(0);

  // La búsqueda espera a que se deje de escribir
  useEffect(() => {
    const t = setTimeout(() => setBusqueda(texto.trim()), 300);
    return () => clearTimeout(t);
  }, [texto]);

  const cargar = useCallback(async (desde: number) => {
    const yo = ++peticion.current;  // si llega antes la respuesta de una búsqueda anterior, se ignora
    setCargando(true);
    try {
      const nuevas = await api<Noticia[]>("noticias", { periodo, min_gravedad: minGravedad, q: busqueda, orden, limite: POR_PAGINA, desde });
      if (yo !== peticion.current) return;
      setFilas((prev) => (desde ? [...prev, ...nuevas] : nuevas));
      const t = Number(nuevas[0]?.total);
      if (Number.isFinite(t)) setTotal(t);
      else if (!desde) setTotal(null);
    } finally {
      if (yo === peticion.current) setCargando(false);
    }
  }, [periodo, minGravedad, busqueda, orden]);

  useEffect(() => { void cargar(0); }, [cargar]);

  const conTotal = total != null && total > 0;
  const quedan = conTotal ? total - filas.length : filas.length && filas.length % POR_PAGINA === 0 ? POR_PAGINA : 0;

  return (
    <section className="mb-4 rounded-xl bg-superficie-1 px-5 py-[18px]">
      <div className="mb-1 flex items-baseline justify-between gap-3">
        <h2 ref={refTitulo} className="scroll-mt-4 text-[17px] font-bold">
          {periodo ? `Noticias de ${etiquetaPeriodo(periodo, true)}` : TITULOS[orden]}
        </h2>
        {periodo && <BotonEnlace onClick={onQuitarPeriodo}>Ver todos los periodos</BotonEnlace>}
      </div>
      <div className="my-[18px] flex flex-wrap items-end gap-4">
        <Campo etiqueta="Gravedad mínima">
          <select value={minGravedad} onChange={(e) => setMinGravedad(e.target.value)}>
            <option value="1">1</option><option value="5">5 (imputación)</option>
            <option value="8">8 (condena)</option><option value="9">9 (firme)</option>
          </select>
        </Campo>
        <Campo etiqueta="Ordenar por">
          <select value={orden} onChange={(e) => setOrden(e.target.value as typeof orden)}
            title="Más graves: gravedad y, a igualdad, los que publicaron más medios. Más recientes: la última noticia de cada caso. Más difundidos: cuántos medios lo publicaron.">
            <option value="graves">Más graves</option>
            <option value="recientes">Más recientes</option>
            <option value="difundidos">Más difundidos</option>
          </select>
        </Campo>
        <Campo etiqueta="Buscar en el titular">
          <input type="search" className="min-w-60" value={texto} onChange={(e) => setTexto(e.target.value)} placeholder="p. ej. ERE, Gürtel, Koldo" />
        </Campo>
      </div>
      <table>
        <thead><tr><th>Grav.</th><th>Fecha</th><th>Titular</th><th>Fase</th><th>Medios</th></tr></thead>
        <tbody>
          {!filas.length && !cargando && <tr><td colSpan={5}>No hay noticias con estos filtros.</td></tr>}
          {filas.map((n) => <Fila key={n.url} n={n} reciente={orden === "recientes"} />)}
        </tbody>
      </table>
      <div className="mt-4 flex flex-col items-center gap-2.5">
        {conTotal && <p className="m-0 text-[13px] text-texto-2" aria-live="polite">{num(filas.length)} de {num(total)} casos</p>}
        {quedan > 0 && (
          <Boton disabled={cargando} onClick={() => void cargar(filas.length)}>
            {conTotal ? `Ver ${num(Math.min(POR_PAGINA, quedan))} más` : "Ver más"}
          </Boton>
        )}
      </div>
    </section>
  );
});

function Fila({ n, reciente }: { n: Noticia; reciente: boolean }) {
  // Algunos medios meten el texto del artículo en el título de la página: se recorta
  const largo = n.titulo.length > 200;
  const titulo = largo ? n.titulo.slice(0, 200).replace(/\s+\S*$/, "") + "…" : n.titulo;
  const alta = n.gravedad >= 8;
  return (
    <tr>
      <td>
        <span title={n.motivo ?? ""}
          className={`inline-block min-w-[26px] rounded px-1 text-center font-semibold ${alta ? "border border-texto bg-texto text-superficie-1" : "border border-eje"}`}>
          {num(n.gravedad)}
        </span>
      </td>
      {/* En «más recientes», la fecha de la última noticia del caso (la que manda en el orden) */}
      <td className="whitespace-nowrap tabular-nums">{reciente && n.ultima ? n.ultima : n.fecha}</td>
      <td><a href={n.url} target="_blank" rel="noopener noreferrer" title={largo ? n.titulo : undefined}>{titulo}</a></td>
      <td>{n.fase ?? ""}</td>
      <td className="whitespace-nowrap text-texto-2">
        {n.medio}
        {n.medios > 1 && (
          <span className="cursor-help border-b border-dotted border-current"
            title={n.lista_medios.join(", ") + (n.medios > n.lista_medios.length ? "…" : "")}>
            {` y ${n.medios - 1} más`}
          </span>
        )}
      </td>
    </tr>
  );
}
