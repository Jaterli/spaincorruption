import { useEffect, useState } from "react";
import { api } from "../lib/api";
import { etiquetaPeriodo, num } from "../lib/formato";
import type { Estado, PuntoSerie } from "../lib/tipos";

const MESES = 36;

/**
 * Cabecera de la portada. Fondo azul marino con una textura de puntos y, a la derecha, una
 * imagen ilustrativa generada con IA (data/spaincorruption-hero.jpeg): dos manos se pasan un
 * sobre con billetes en un despacho oficial. Sin caras ni nombres, a propósito: en una web
 * sobre corrupción, un rostro o un nombre podrían leerse como alusión a una persona real.
 * Recortada para que el sobre quede a la izquierda de la imagen y la tarjeta del índice no lo tape.
 * Se sirve en dos tamaños (srcset). Sobre la imagen, la evolución REAL del índice en los
 * últimos meses. El azul es fijo, igual en los temas
 * claro y oscuro: es la franja de marca de la web.
 */
export function Hero({ estado }: { estado: Estado | null }) {
  const fecha = estado?.ultima_actualizacion
    ? new Date(estado.ultima_actualizacion).toLocaleString("es-ES", { dateStyle: "long", timeStyle: "short" })
    : null;
  const texto = fecha
    ? `Datos actualizados el ${fecha}. Se actualizan automáticamente cada día.`
    : estado?.estado === "actualizando" ? "Descargando datos por primera vez…" : "";
  return (
    <header className="relative isolate overflow-hidden rounded-2xl bg-[#0d1828] text-white">
      {/* Textura de puntos, como la red de la imagen original */}
      <div aria-hidden="true" className="absolute inset-0 -z-20 [background-image:radial-gradient(rgba(150,182,230,.22)_1px,transparent_1.5px)] [background-size:22px_22px]" />
      {/* Imagen: en escritorio, a la derecha y fundida con el azul; en móvil, de fondo y atenuada */}
      <img src="/hero/sobre-1600.webp" srcSet="/hero/sobre-800.webp 800w, /hero/sobre-1600.webp 1600w"
        sizes="(min-width: 768px) 60vw, 100vw" alt="" aria-hidden="true" width={1600} height={804}
        className="absolute inset-0 -z-10 h-full w-full object-cover object-[40%_50%] opacity-35 md:left-auto md:w-[62%] md:opacity-95 md:[mask-image:linear-gradient(to_right,transparent,black_42%)]" />
      <div aria-hidden="true" className="absolute inset-0 -z-10 bg-gradient-to-b from-[#0d1828]/40 to-[#0d1828]/90 md:bg-gradient-to-r md:from-[#0d1828] md:from-35% md:via-[#0d1828]/45 md:via-60% md:to-transparent" />

      <div className="grid gap-6 px-6 py-7 sm:px-9 sm:py-9 md:grid-cols-[minmax(0,1fr)_auto] md:items-center">
        <div className="max-w-[600px]">
          <p className="mb-2.5 text-[12px] font-semibold tracking-[.12em] text-[#9db6da] uppercase">Desde septiembre de 2019 · cada día</p>
          {/* El nombre de la web ya está en el menú: el título dice qué mide */}
          <h1 className="mb-2.5 text-[26px]/tight font-bold tracking-tight text-white sm:text-[34px]/tight">
            Cuánta corrupción publica la prensa española, mes a mes
          </h1>
          <p className="mb-5 text-[15px]/relaxed text-[#c9d5e6] sm:text-[16px]/relaxed">
            Casos y su gravedad, partidos implicados, enfoque de cada medio y comparación con los datos del CGPJ.
          </p>
          <ResumenDia />
          <div className="flex flex-wrap gap-3">
            <a href="#titulo-datos" className="rounded-full bg-white px-5 py-2.5 text-sm font-semibold text-[#0d1828] no-underline transition-colors hover:bg-[#dfe8f5] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-white">
              Ver el índice
            </a>
            <a href="/ultimas-noticias/" className="rounded-full border border-white/40 px-5 py-2.5 text-sm font-semibold text-white no-underline transition-colors hover:border-white hover:bg-white/10 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-white">
              Últimas noticias
            </a>
          </div>
          {texto && <p className="mt-4 mb-0 text-xs text-[#9db6da]">{texto}</p>}
        </div>
        <TarjetaIndice />
      </div>
    </header>
  );
}

/** Los últimos meses del índice real (serie mensual, sin el mes en curso), como una línea mínima */
function TarjetaIndice() {
  const [serie, setSerie] = useState<PuntoSerie[] | null>(null);
  useEffect(() => {
    api<PuntoSerie[]>("serie", { granularidad: "mes" })
      .then((s) => setSerie(s.filter((d) => !d.parcial && d.indice != null).slice(-MESES)))
      .catch(() => setSerie([]));
  }, []);
  if (!serie || serie.length < 2) return <div className="hidden h-[150px] w-[280px] md:block" aria-hidden="true" />;
  const ultimo = serie[serie.length - 1];
  const W = 248, H = 48, vals = serie.map((d) => d.indice as number);
  const max = Math.max(...vals, 100) * 1.08, min = Math.min(...vals, 100) * 0.9;
  const x = (i: number) => (i / (serie.length - 1)) * W;
  const y = (v: number) => H - ((v - min) / (max - min)) * H;
  const linea = vals.map((v, i) => `${i ? "L" : "M"}${x(i).toFixed(1)},${y(v).toFixed(1)}`).join("");
  // Abajo a la derecha (self-end), sobre la mesa: el sobre con el dinero, a media altura, queda a la vista
  return (
    <a href="#titulo-datos" className="block w-full max-w-[260px] self-end rounded-xl border border-white/15 bg-[#0d1828]/70 p-4 text-white no-underline backdrop-blur-sm transition-colors hover:border-white/40 md:w-[260px]">
      <div className="flex items-baseline justify-between gap-3">
        <span className="text-[12px] text-[#9db6da]">Índice · últimos {serie.length} meses</span>
        <span className="text-[12px] text-[#9db6da]">{etiquetaPeriodo(ultimo.periodo, true)}</span>
      </div>
      <div className="mt-1 flex items-baseline gap-2">
        <strong className="text-[30px]/none font-bold tabular-nums">{num(ultimo.indice)}</strong>
        <span className="text-[12px] text-[#9db6da]">100 = media desde 2019</span>
      </div>
      <svg viewBox={`-4 -6 ${W + 8} ${H + 12}`} className="mt-2 block h-auto w-full" role="img"
        aria-label={`Índice de corrupción de los últimos ${serie.length} meses; el último, ${num(ultimo.indice)}`}>
        <defs>
          <linearGradient id="hero-area" x1="0" x2="0" y1="0" y2="1">
            <stop offset="0" stopColor="#8ec5ff" stopOpacity=".35" />
            <stop offset="1" stopColor="#8ec5ff" stopOpacity="0" />
          </linearGradient>
        </defs>
        <line x1={0} x2={W} y1={y(100)} y2={y(100)} stroke="#9db6da" strokeOpacity=".5" strokeDasharray="3 3" />
        <path d={`${linea}L${W},${H}L0,${H}Z`} fill="url(#hero-area)" />
        <path d={linea} fill="none" stroke="#8ec5ff" strokeWidth={2} strokeLinejoin="round" strokeLinecap="round" />
        <circle cx={W} cy={y(vals[vals.length - 1])} r={3.5} fill="#8ec5ff" stroke="#0d1828" strokeWidth={2} />
      </svg>
    </a>
  );
}

declare global { interface Window { __RESUMEN_DIA__?: string } }

/**
 * Las cifras del día en una frase («En noviembre de 2026, el índice… fue de 123…»), para que estén
 * en el HTML que leen los buscadores y las vistas previas, sin esperar a JavaScript. La escribe el
 * servidor al enviar la portada (corrupcion/portada.py), dentro de este <p data-resumen-dia>, y la
 * deja también en window.__RESUMEN_DIA__: así el primer dibujado de React da el mismo texto y no
 * hay desajuste al hidratar. Al compilar (y en `npm run dev`) no hay frase y el párrafo queda oculto.
 */
function ResumenDia() {
  const [texto] = useState(() => (typeof window === "undefined" ? "" : window.__RESUMEN_DIA__ ?? ""));
  return (
    <p data-resumen-dia="1" className="-mt-2 mb-5 text-[14px]/relaxed font-medium text-white empty:hidden">{texto}</p>
  );
}
