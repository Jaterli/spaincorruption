import { useEffect, useState } from "react";
import { Panel } from "../components/Panel";
import { api } from "../lib/api";
import { TarjetaNota, type NotaOficial } from "../tribunales/TribunalesApp";

const EN_PORTADA = 3;

/** Las últimas noticias judiciales de corrupción (CGPJ), con enlace a la sección */
export function TribunalesPanel() {
  const [notas, setNotas] = useState<NotaOficial[] | null>(null);
  useEffect(() => { api<{ notas: NotaOficial[] }>("tribunales", { limite: EN_PORTADA }).then((r) => setNotas(r.notas)).catch(() => setNotas([])); }, []);
  if (notas && !notas.length) return null;
  return (
    <Panel id="panel-tribunales" titulo="Lo que dicen los tribunales"
      nota="Las últimas sentencias, imputaciones y juicios de corrupción comunicados por el Consejo General del Poder Judicial."
      accion={<a href="/tribunales/" className="text-[13px]">Ver todas →</a>}>
      {notas ? notas.map((n) => <TarjetaNota key={n.id} n={n} breve />) : <div className="h-40 animate-pulse rounded-lg bg-rejilla/40" aria-hidden="true" />}
    </Panel>
  );
}
