import type { CSSProperties } from "react";

/** Variable CSS (styles.css) con el color de cada partido */
const VARIABLE: Record<string, string> = {
  PP: "--pp", PSOE: "--psoe", Vox: "--vox", Podemos: "--podemos", Sumar: "--sumar", Junts: "--junts",
  ERC: "--erc", PNV: "--pnv", Bildu: "--bildu", Cs: "--cs", CC: "--cc", BNG: "--bng", IU: "--iu",
  "Compromís": "--compromis", UPN: "--upn", Otro: "--otro",
};

export const colorPartido = (p: string) => `var(${VARIABLE[p] ?? "--otro"})`;

export const nombrePartido = (p: string) => (p === "Otro" ? "Otros partidos" : p);

/** Estilo que tiñe los gráficos de un contenedor con el color de un partido */
export function teñido(p: string): CSSProperties {
  const c = colorPartido(p);
  return { "--series-1": c, "--series-1-soft": `color-mix(in srgb, ${c} 16%, transparent)` } as CSSProperties;
}
