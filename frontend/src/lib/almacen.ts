/**
 * Preferencias del visitante en localStorage. Puede no estar disponible (navegación privada,
 * almacenamiento bloqueado o lleno): entonces se usan los valores por defecto sin más.
 */
export function leer<T>(clave: string): Partial<T> | null {
  try {
    const bruto = localStorage.getItem(clave);
    return bruto ? (JSON.parse(bruto) as Partial<T>) : null;
  } catch {
    return null;
  }
}

export function guardar(clave: string, valor: unknown) {
  try {
    localStorage.setItem(clave, JSON.stringify(valor));
  } catch {
    /* sin almacenamiento: la preferencia no se recuerda */
  }
}
