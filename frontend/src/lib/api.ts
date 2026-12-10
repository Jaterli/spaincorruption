/** GET /api/<ruta>?<params>, sin los parámetros vacíos */
export async function api<T>(ruta: string, params: Record<string, string | number | null | undefined> = {}): Promise<T> {
  const q = new URLSearchParams();
  for (const [k, v] of Object.entries(params)) if (v !== "" && v != null) q.set(k, String(v));
  const r = await fetch(`/api/${ruta}?${q}`);
  if (!r.ok) throw new Error(`${ruta}: ${r.status}`);
  return r.json() as Promise<T>;
}
