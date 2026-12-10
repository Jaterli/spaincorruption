/** Tabla de datos: la primera columna, texto; las demás, números alineados a la derecha */
export function Tabla({ cabeceras, filas }: { cabeceras: string[]; filas: (string | number)[][] }) {
  const num = (i: number) => (i ? "text-right tabular-nums" : "");
  return (
    <table>
      <thead>
        <tr>{cabeceras.map((c, i) => <th key={c} className={num(i)}>{c}</th>)}</tr>
      </thead>
      <tbody>
        {filas.map((f, k) => (
          <tr key={k}>{f.map((v, i) => <td key={i} className={num(i)}>{v}</td>)}</tr>
        ))}
      </tbody>
    </table>
  );
}
