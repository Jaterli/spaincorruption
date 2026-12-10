export function SinDatos({ texto = "Sin datos todavía" }: { texto?: string }) {
  return (
    <div className="rounded-lg border border-dashed border-rejilla py-10 text-center text-xs text-texto-2">{texto}</div>
  );
}
