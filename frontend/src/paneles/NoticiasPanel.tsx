import { forwardRef, useCallback, useEffect, useRef, useState } from "react";
import { Boton, BotonEnlace, CajaCargando, Recargando } from "../components/Panel";
import { guardar, leer } from "../lib/almacen";
import { api } from "../lib/api";
import { etiquetaPeriodo, num } from "../lib/formato";
import type { Noticia } from "../lib/tipos";
import { Campo } from "./Cabecera";

const POR_PAGINA = 20;
const TITULOS = { graves: "Noticias más graves", recientes: "Noticias más recientes", difundidos: "Noticias más difundidas" };
type Orden = keyof typeof TITULOS;

/** Los filtros del panel se recuerdan en el navegador (no el periodo: es una selección puntual
 *  desde el gráfico). Valores fuera de las opciones se descartan */
// Se cambia la clave al cambiar un valor por defecto: con la anterior, quien ya había entrado
// conservaría el antiguo guardado sin haberlo elegido. v2: orden «Más recientes»; v3: gravedad desde 1
const CLAVE_FILTROS = "noticias-filtros-v3";
const GRAVEDADES = ["1", "5", "8", "9"];
interface Filtros { gravedad: string; orden: Orden; texto: string }

interface Props { periodo: string | null; onQuitarPeriodo: () => void }

/** Casos de 20 en 20 (un caso por fila: el mismo titular en varios medios va junto) */
export const NoticiasPanel = forwardRef<HTMLHeadingElement, Props>(function NoticiasPanel({ periodo, onQuitarPeriodo }, refTitulo) {
  // Valores por defecto en el primer render (igual que el HTML prerenderizado); los guardados se
  // recuperan justo después, y hasta entonces no se piden noticias (listo)
  const [minGravedad, setMinGravedad] = useState("1");
  const [orden, setOrden] = useState<Orden>("recientes");
  const [texto, setTexto] = useState("");
  const [busqueda, setBusqueda] = useState("");
  const [listo, setListo] = useState(false);
  useEffect(() => {
    const g = leer<Filtros>(CLAVE_FILTROS);
    if (g) {
      if (g.gravedad && GRAVEDADES.includes(g.gravedad)) setMinGravedad(g.gravedad);
      if (g.orden && g.orden in TITULOS) setOrden(g.orden);
      if (typeof g.texto === "string") { setTexto(g.texto); setBusqueda(g.texto.trim()); }
    }
    setListo(true);
  }, []);
  useEffect(() => {
    if (listo) guardar(CLAVE_FILTROS, { gravedad: minGravedad, orden, texto } satisfies Filtros);
  }, [listo, minGravedad, orden, texto]);
  const [filas, setFilas] = useState<Noticia[]>([]);
  const [total, setTotal] = useState<number | null>(null);
  // true de entrada: en el HTML prerenderizado no debe salir «No hay noticias» antes de cargarlas
  const [cargando, setCargando] = useState(true);
  const [desdeCero, setDesdeCero] = useState(true);  // la carga en curso empieza de nuevo (otro filtro), no añade
  const peticion = useRef(0);

  // La búsqueda espera a que se deje de escribir
  useEffect(() => {
    const t = setTimeout(() => setBusqueda(texto.trim()), 300);
    return () => clearTimeout(t);
  }, [texto]);

  const cargar = useCallback(async (desde: number) => {
    const yo = ++peticion.current;  // si llega antes la respuesta de una búsqueda anterior, se ignora
    setCargando(true);
    setDesdeCero(desde === 0);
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

  useEffect(() => { if (listo) void cargar(0); }, [cargar, listo]);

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
          <select value={orden} onChange={(e) => setOrden(e.target.value as Orden)}
            title="Más graves: gravedad y, a igualdad, los que publicaron más medios. Más recientes: la última noticia de cada caso. Más difundidos: cuántos medios lo publicaron.">
            <option value="graves">Más graves</option>
            <option value="recientes">Más recientes</option>
            <option value="difundidos">Más difundidos</option>
          </select>
        </Campo>
        <Campo etiqueta="Buscar en el titular" className="w-full sm:w-auto">
          <input type="search" className="w-full min-w-0 sm:w-auto sm:min-w-60" value={texto} onChange={(e) => setTexto(e.target.value)} placeholder="p. ej. ERE, Gürtel, Koldo" />
        </Campo>
      </div>
      {/* Tabla en pantallas medianas y grandes; en móvil, una tarjeta por caso (la tabla no cabe) */}
      {!filas.length && cargando && <CajaCargando alto={200} />}
      <Recargando activo={cargando && desdeCero && filas.length > 0}>
      <table className="hidden md:table">
        <thead><tr><th>Grav.</th><th>Fecha</th><th>Titular</th><th>Fase</th><th>Medios</th></tr></thead>
        <tbody>
          {!filas.length && !cargando && <tr><td colSpan={5}>No hay noticias con estos filtros.</td></tr>}
          {filas.map((n) => <Fila key={n.url} n={n} reciente={orden === "recientes"} />)}
        </tbody>
      </table>
      <ul className="m-0 list-none p-0 md:hidden">
        {!filas.length && !cargando && <li className="py-2 text-texto-2">No hay noticias con estos filtros.</li>}
        {filas.map((n) => <Tarjeta key={n.url} n={n} reciente={orden === "recientes"} />)}
      </ul>
      </Recargando>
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

/** Algunos medios meten el texto del artículo en el título de la página: se recorta */
function recortar(t: string) {
  const largo = t.length > 200;
  return { largo, titulo: largo ? t.slice(0, 200).replace(/\s+\S*$/, "") + "…" : t };
}

const Gravedad = ({ n }: { n: Noticia }) => (
  <span title={n.motivo ?? ""}
    className={`inline-block min-w-[26px] rounded px-1 text-center font-semibold ${n.gravedad >= 8 ? "border border-texto bg-texto text-superficie-1" : "border border-eje"}`}>
    {num(n.gravedad)}
  </span>
);

function Tarjeta({ n, reciente }: { n: Noticia; reciente: boolean }) {
  const { titulo } = recortar(n.titulo);
  return (
    <li className="border-b border-rejilla py-3 last:border-0">
      <a href={n.url} target="_blank" rel="noopener noreferrer" className="font-semibold leading-snug">{titulo}</a>
      <div className="mt-1.5 flex flex-wrap items-center gap-x-2.5 gap-y-1 text-[12px] text-texto-2">
        <Gravedad n={n} />
        <span className="tabular-nums">{reciente && n.ultima ? n.ultima : n.fecha}</span>
        {n.fase && <span>{n.fase}</span>}
        <span>{n.medio}{n.medios > 1 && ` y ${n.medios - 1} más`}</span>
      </div>
    </li>
  );
}

function Fila({ n, reciente }: { n: Noticia; reciente: boolean }) {
  const { largo, titulo } = recortar(n.titulo);
  return (
    <tr>
      <td><Gravedad n={n} /></td>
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
