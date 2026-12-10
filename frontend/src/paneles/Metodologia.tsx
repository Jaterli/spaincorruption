const PASOS: [string, string][] = [
  ["Noticias.", "Los ficheros del GKG de GDELT (los titulares de cientos de medios españoles, cada 15 minutos), los RSS de diez medios españoles (cada hora) y, cuando está activado, The Guardian. Se descargan solas y acumulan archivo desde que la app empezó a leerlas. El histórico del GKG, desde septiembre de 2019 (cuando GDELT empezó a guardar los titulares), sale de su copia en Google BigQuery."],
  ["Filtro.", "Se descartan titulares sin términos de corrupción, los que tratan de otros países y el ruido habitual (p. ej. «corrupción de menores»)."],
  ["Gravedad 1–10", "según la fase: 1–2 sospecha, 3–4 denuncia o investigación, 5 imputación o detención, 6–7 procesamiento o juicio, 8 condena, 9 sentencia firme. Suma +1 si hay un alto cargo y +1 si hay millones de euros."],
  ["Casos.", "Las noticias sobre el mismo hecho se agrupan en un caso, con la gravedad más alta: tanto la nota de agencia que publican decenas de medios como el mismo hecho contado con otras palabras en la misma semana (se comparan las palabras poco frecuentes, como nombres y lugares). El listado muestra un caso por fila. El mismo artículo publicado en varias direcciones de un medio se guarda una sola vez."],
  ["Partidos.", "Una IA (GLM-5.3 Flash) lee el titular de cada caso que nombra un cargo, un partido o un caso conocido y dice qué partido aparece como implicado (no el que denuncia). Si no se puede saber con seguridad, el caso queda sin partido."],
  ["Enfoque de cada medio.", "Para cada medio se compara el porcentaje de sus noticias de corrupción que implica a cada partido con el esperado: el que tendría si, en los mismos meses, hubiera publicado lo mismo que el conjunto de la prensa. La diferencia PP − PSOE va con su margen de error del 95 %."],
  ["Gobiernos.", "Las bandas de la gráfica siguen las tomas de posesión y ceses del presidente del Gobierno publicados en el BOE."],
  ["Densidad", "= suma de gravedad de los casos del periodo por cada 10.000 titulares de medios españoles. GDELT no recoge siempre la misma cantidad de prensa (en 2022, la mitad de titulares que en 2024); contar casos en bruto confundiría «menos prensa recogida» con «menos corrupción»."],
  ["Índice", "= densidad del periodo ÷ densidad media de todos los periodos × 100. Se calcula con los ficheros GKG, la única fuente que dice cuántos titulares hubo en total; con los RSS o The Guardian seleccionados se usa la suma de gravedad sin dividir."],
];

export function Metodologia() {
  return (
    <section id="metodo" className="mb-4 scroll-mt-4 rounded-xl bg-superficie-1 px-5 py-[18px]">
      <h2 className="text-[17px] font-bold">Cómo se calcula</h2>
      <ol className="my-3 list-decimal space-y-1.5 pl-5">
        {PASOS.map(([titulo, texto]) => <li key={titulo}><strong>{titulo}</strong> {texto}</li>)}
      </ol>
      <p className="mb-3">
        <strong>Datos de contraste.</strong>{" "}
        <a href="https://www.poderjudicial.es/cgpj/es/Temas/Transparencia/Repositorio-de-datos-sobre-procesos-por-corrupcion/" rel="noopener">Repositorio de procesos por corrupción del CGPJ</a> (informe anual),{" "}
        <a href="https://www.transparency.org/en/cpi" rel="noopener">Índice de Percepción de la Corrupción</a> de Transparency International (vía Our World in Data) y el indicador de{" "}
        <a href="https://data.worldbank.org/indicator/GOV_WGI_CC_SC" rel="noopener">Control de la Corrupción del Banco Mundial</a> (CC BY 4.0).
      </p>
      <p className="border-l-[3px] border-eje pl-3 text-texto-2">
        Ojo: esto mide la <em>corrupción que aparece en las noticias</em>, no la corrupción real. Influyen la agenda de los medios, los ciclos electorales, lo lentos que son los juicios y cuántos medios cubre cada fuente en cada año.
      </p>
    </section>
  );
}
