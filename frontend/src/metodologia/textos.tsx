import type { ReactNode } from "react";

/** Textos de la página /metodologia/ (van en el HTML prerenderizado) */
export const TEXTOS = {
  titulo: "Metodología: cómo se mide la corrupción en la prensa",
  entradilla:
    "De dónde salen los datos, cómo se decide qué es corrupción y cuánto pesa cada caso, qué precisión tiene la clasificación con inteligencia artificial, cómo se compara el índice con los datos oficiales y qué limitaciones tiene. Esta web mide la corrupción que aparece en las noticias, no la corrupción real.",
};

/** Pasos del cálculo, en orden */
export const PASOS: [string, ReactNode][] = [
  ["Noticias.", "Los ficheros del GKG de GDELT (los titulares de cientos de medios españoles, cada 15 minutos), los RSS de diez medios españoles (cada hora) y, cuando está activado, The Guardian. El histórico del GKG, desde septiembre de 2019 (cuando GDELT empezó a guardar los titulares), sale de su copia en Google BigQuery. El mismo artículo publicado en varias direcciones de un medio se guarda una sola vez."],
  ["Filtro.", "Unas reglas por palabras clave descartan los titulares sin términos de corrupción, los que tratan de otros países y el ruido habitual («corrupción de menores», «caja b» dentro de otra palabra…). Es un primer filtro amplio: deja pasar dudosos para que los juzgue la IA."],
  ["Casos.", "Las noticias sobre el mismo hecho se agrupan en un caso: tanto la nota de agencia que publican decenas de medios como el mismo hecho contado con otras palabras en la misma semana (se comparan las palabras poco frecuentes, como nombres y lugares; un grupo no abarca más de siete días)."],
  ["Clasificación con IA.", "Una IA (GLM-5.3 Flash, en la inferencia de DigitalOcean) lee hasta cinco titulares de cada caso, una sola vez, y dice si trata de corrupción en España, qué tipo de noticia es (un hecho judicial, policial o administrativo; una acusación política; una opinión; u otra cosa), en qué fase judicial está, qué partidos aparecen implicados y, en las acusaciones, quién acusa y de qué partido es. Si al caso le llegan noticias nuevas en los 30 días siguientes, se vuelve a clasificar (la fase puede avanzar)."],
  ["Gravedad 1–10.", "La calcula un programa, no la IA, a partir de la fase: 2 sospecha, 3 denuncia, 4 investigación, 5 imputación o detención, 6 procesamiento, 7 juicio, 8 condena, 9 sentencia firme. Suma +1 si hay un alto cargo y +1 si hay millones de euros. Las acusaciones entre políticos cuentan 1; las absoluciones y los archivos, 2. Las opiniones, las noticias de otro tipo (reformas legales, debates…) y lo que no es corrupción en España no cuentan."],
  ["Densidad.", "Suma de la gravedad de los casos del periodo por cada 10.000 titulares de medios españoles. GDELT no recoge siempre la misma cantidad de prensa (en 2022, la mitad de titulares que en 2024); contar casos en bruto confundiría «menos prensa recogida» con «menos corrupción»."],
  ["Índice.", "Densidad del periodo ÷ densidad media de todos los periodos completos × 100: 100 es el nivel medio; 150, un 50 % por encima. Se calcula con los ficheros GKG, la única fuente que dice cuántos titulares hubo en total. El mes o año en curso no se dibuja hasta que termina."],
  ["Gobiernos.", "Las bandas de las gráficas siguen las tomas de posesión y ceses del presidente del Gobierno publicados en el BOE."],
  ["Partidos.", <>Los que la IA ve implicados (el de las personas investigadas, acusadas ante un juez o condenadas, no el que denuncia), solo en los casos que son hechos. Un cargo cuenta para su partido solo si la IA lo sabe con seguridad para esa fecha. Detalle en <a href="/partidos/">partidos</a>.</>],
  ["Acusaciones.", <>En las acusaciones políticas, quién acusa (y cómo se sabe su partido: lo nombra el titular, es un cargo conocido o un Gobierno) y a qué partido. Una lista de correcciones corrige los errores repetidos del modelo con personas concretas (cargos recientes o que cambiaron de partido). Detalle en <a href="/acusaciones/">quién acusa a quién</a>.</>],
  ["Medios.", <>Para cada medio se compara el porcentaje de sus noticias de hechos que implica a cada partido con el que tendría si, en los mismos meses, hubiera publicado lo mismo que el conjunto de la prensa, con su margen de error del 95 %. Detalle en <a href="/medios/">medios</a>.</>],
];

/** Precisión: [métrica, IA, reglas por palabras clave] */
export const PRECISION: [string, string, string][] = [
  ["¿Es corrupción en España?", "97 %", "90 %"],
  ["Tipo de noticia (hecho, acusación, opinión, otro)", "92 %", "—"],
  ["Fase judicial exacta", "71–76 %", "43 %"],
  ["Error medio de gravedad (puntos sobre 10)", "0,4–0,65", "1,80"],
  ["Acusaciones: mismo acusador y acusado (por partido)", "51 de 59", "—"],
];

export const PRECISION_NOTA =
  "Medido sobre una muestra de 240 casos de todo el periodo y otra de 60 acusaciones, clasificadas aparte por otra IA (Claude); los intervalos recogen varias ejecuciones. No es una revisión humana: indica el orden de magnitud del error, no una cifra exacta. La IA se equivoca sobre todo entre fases vecinas (investigación o imputación) y al atribuir partido a personas poco conocidas o que cambiaron de partido.";

export const LIMITACIONES: ReactNode[] = [
  "Mide la corrupción que aparece en las noticias, no la corrupción real: influyen la agenda de los medios, los ciclos electorales, la duración de los procesos judiciales y quién gobierna (al Gobierno se le acusa más).",
  "GDELT no recoge todas las noticias de cada medio, y su cobertura cambia con los años. Por eso el índice divide entre el total de titulares; aun así, la composición de medios recogidos también cambia.",
  "Solo se leen los titulares (los ficheros GKG no traen el texto). Un titular ambiguo puede clasificarse mal.",
  "La agrupación en casos compara titulares: el mismo hecho contado con palabras muy distintas puede quedar como casos separados, y dos hechos parecidos de la misma semana pueden juntarse.",
  "La clasificación con IA tiene errores (ver la precisión). Atribuir una persona a un partido es una deducción del modelo; en la página de acusaciones se puede ver solo lo que nombra el titular.",
  "Los datos del CGPJ son anuales y llegan con retraso, así que la comparación con el índice solo es posible para años cerrados.",
];

export const ACTUALIZACION: [string, string][] = [
  ["Cada 15 minutos", "ficheros GKG de GDELT, agrupación de casos, clasificación con IA de los nuevos y titulares propios de la sección de últimas noticias"],
  ["Cada hora", "RSS de los medios españoles"],
  ["Cada día", "actualización completa de las fuentes"],
  ["Cada semana", "datos del CGPJ, del Índice de Percepción de la Corrupción y del Banco Mundial"],
];

/** Datos abiertos: [ruta, descripción] */
export const API: [string, string][] = [
  ["/api/serie?granularidad=mes", "Serie del índice (mes o anio): casos, gravedad, densidad e índice"],
  ["/api/gobiernos", "Índice medio de cada Gobierno"],
  ["/api/partidos?granularidad=anio", "Casos por partido implicado y año"],
  ["/api/partidos/detalle", "Partidos: serie mensual, fases, Gobiernos y acusaciones recibidas"],
  ["/api/acusaciones", "Matriz de quién acusa a quién y principales acusadores"],
  ["/api/medios", "Enfoque de cada medio (PP − PSOE y por partido)"],
  ["/api/medios/perfil", "Tipo de noticias de cada medio y cobertura de los grandes casos"],
  ["/api/contraste", "Índice frente a datos del CGPJ, IPC y Banco Mundial, por año"],
  ["/api/cobertura?granularidad=mes", "Peso de la corrupción en los titulares de GDELT"],
  ["/api/noticias?orden=graves&limite=50", "Casos con su titular, gravedad, fase y medios"],
];
