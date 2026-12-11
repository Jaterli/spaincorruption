const PASOS: [string, string][] = [
  ["Noticias.", "Los ficheros del GKG de GDELT (los titulares de cientos de medios españoles, cada 15 minutos), los RSS de diez medios españoles (cada hora) y, cuando está activado, The Guardian. Se descargan solas y acumulan archivo desde que la app empezó a leerlas. El histórico del GKG, desde septiembre de 2019 (cuando GDELT empezó a guardar los titulares), sale de su copia en Google BigQuery."],
  ["Filtro.", "Primero, unas reglas por palabras clave descartan los titulares sin términos de corrupción, los que tratan de otros países y el ruido habitual (p. ej. «corrupción de menores»)."],
  ["Clasificación con IA.", "Después, una IA (GLM-5.3 Flash) lee los titulares de cada caso y dice si trata de corrupción en España, qué tipo de noticia es (un hecho, una acusación política, una opinión u otra cosa), en qué fase judicial está y qué partidos aparecen implicados. Comparada con una muestra de 240 casos clasificados aparte por otra IA (Claude), coincidió en el 97 % si era corrupción en España, en el 92 % el tipo de noticia y en el 71 % la fase exacta (las reglas por palabras clave, en el 43 %). Se equivoca, sobre todo, entre fases vecinas."],
  ["Gravedad 1–10", "la calcula un programa, no la IA, según la fase: 2 sospecha, 3 denuncia, 4 investigación, 5 imputación o detención, 6 procesamiento, 7 juicio, 8 condena, 9 sentencia firme. Suma +1 si hay un alto cargo y +1 si hay millones de euros. Las acusaciones entre políticos cuentan 1; las absoluciones y los archivos, 2. Las opiniones, las noticias de otro tipo (reformas legales, debates…) y lo que no es corrupción en España no cuentan."],
  ["Casos.", "Las noticias sobre el mismo hecho se agrupan en un caso, con la gravedad más alta: tanto la nota de agencia que publican decenas de medios como el mismo hecho contado con otras palabras en la misma semana (se comparan las palabras poco frecuentes, como nombres y lugares). El listado muestra un caso por fila. El mismo artículo publicado en varias direcciones de un medio se guarda una sola vez."],
  ["Partidos.", "Son los que la IA ve implicados (no el que denuncia), y solo en los casos que son hechos: una acusación de un partido a otro no implica al acusado. Si no se puede saber con seguridad, el caso queda sin partido."],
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
