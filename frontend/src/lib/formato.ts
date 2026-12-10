import type { Granularidad } from "./tipos";

const MESES = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"];

/** Número en español con `d` decimales; "–" si no hay dato */
export const num = (v: number | null | undefined, d = 0) =>
  v == null || Number.isNaN(v) ? "–" : Number(v).toLocaleString("es-ES", { maximumFractionDigits: d, minimumFractionDigits: d });

/** Con signo: +3,1 / −2,0 (el menos tipográfico) */
export const signo = (v: number, d = 1) => (v > 0 ? "+" : v < 0 ? "−" : "") + num(Math.abs(v), d);

/** "2024" → "2024"; "2024-03" → "mar 24" (o "mar 2024" si larga) */
export function etiquetaPeriodo(p: string, larga = false) {
  if (p.length === 4) return p;
  const [a, m] = p.split("-");
  return larga ? `${MESES[+m - 1]} ${a}` : `${MESES[+m - 1]} ${a.slice(2)}`;
}

/** Rellena los meses o años sin datos para que el eje temporal no se salte huecos */
export function completar<T extends { periodo: string }>(datos: T[], gran: Granularidad, vacio: Omit<T, "periodo">): T[] {
  if (!datos.length) return datos;
  const mapa = new Map(datos.map((d) => [d.periodo, d]));
  const relleno = (p: string) => mapa.get(p) ?? ({ periodo: p, ...vacio } as T);
  const out: T[] = [];
  if (gran === "anio") {
    for (let a = +datos[0].periodo; a <= +datos[datos.length - 1].periodo; a++) out.push(relleno(String(a)));
  } else {
    let [a, m] = datos[0].periodo.split("-").map(Number);
    const [af, mf] = datos[datos.length - 1].periodo.split("-").map(Number);
    while (a < af || (a === af && m <= mf)) {
      out.push(relleno(`${a}-${String(m).padStart(2, "0")}`));
      if (++m > 12) { m = 1; a++; }
    }
  }
  return out;
}
