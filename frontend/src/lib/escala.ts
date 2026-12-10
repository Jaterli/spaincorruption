/** Cuatro tramos "redondos" (1; 1,5; 2; 2,5... × 10^n) que cubran el máximo */
export function escalaY(max: number) {
  const objetivo = (max || 1) / 4;
  const p = Math.pow(10, Math.floor(Math.log10(objetivo)));
  const paso = [1, 1.5, 2, 2.5, 3, 4, 5, 6, 7.5, 10].map((f) => f * p).find((v) => v >= objetivo) ?? 10 * p;
  return { tope: paso * 4, ticks: [0, paso, paso * 2, paso * 3, paso * 4] };
}

/** Índices del eje X que llevan etiqueta: los eneros en la vista mensual, espaciados para que quepan */
export function indicesEjeX(periodos: string[], ancho: number) {
  const n = periodos.length;
  const maxEtiquetas = Math.max(1, Math.floor(ancho / 56));
  if (periodos[0]?.length === 7) {
    const enero = periodos.map((p, i) => (p.endsWith("-01") ? i : -1)).filter((i) => i >= 0);
    const salto = Math.max(1, Math.ceil(enero.length / maxEtiquetas));
    const sel = enero.filter((_, k) => k % salto === 0);
    return sel.length ? sel : [0, n - 1];
  }
  const salto = Math.max(1, Math.ceil(n / maxEtiquetas));
  return periodos.map((_, i) => i).filter((i) => i % salto === 0);
}
