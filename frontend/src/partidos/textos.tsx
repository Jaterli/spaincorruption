/** Textos de la página /partidos/ (van en el HTML prerenderizado) */
export const TEXTOS = {
  titulo: "Partidos implicados en casos de corrupción",
  entradilla:
    "Qué partidos aparecen implicados en los casos de corrupción que publica la prensa española desde septiembre de 2019, en qué fase judicial están esos casos y cuánto pesa cada partido con cada Gobierno. Solo cuentan los hechos (investigaciones, imputaciones, juicios, condenas…), no las acusaciones entre políticos ni las opiniones. Aparecer implicado no significa ser culpable: muchas investigaciones terminan en archivo o absolución.",
  evolucion: {
    titulo: "Casos de cada partido, mes a mes",
    nota: "Casos con cada partido implicado por cada 10.000 titulares de prensa publicados en el periodo (como el índice de la portada: así no cuenta cuánta prensa recoge GDELT cada año). Un caso que sigue en las noticias varios meses cuenta en cada uno. Las bandas marcan cada Gobierno. Todos los gráficos usan la misma escala.",
  },
  fases: {
    titulo: "En qué fase están los casos de cada partido",
    nota: "Fase más avanzada que recogen los titulares de cada caso. No es lo mismo un caso en investigación que una condena: un partido puede acumular muchas investigaciones y pocas condenas, o al revés (los casos antiguos ya han llegado a juicio; los recientes, no).",
  },
  acusaciones: {
    titulo: "Casos frente a acusaciones recibidas",
    nota: <>Para cada partido, sus casos (hechos con el partido implicado) y las acusaciones políticas de corrupción que recibe de otros (de la página <a href="/acusaciones/">quién acusa a quién</a>). Muchas acusaciones por caso indica que se le acusa más de lo que aparece implicado en hechos; pocas, lo contrario. Influye quién gobierna: al Gobierno se le acusa más.</>,
  },
  gobiernos: {
    titulo: "Casos de cada partido con cada Gobierno",
    nota: "Casos con cada partido implicado en las noticias publicadas durante cada Gobierno, y qué porcentaje son del total de casos de ese periodo. Un caso puede implicar a varios partidos, y en la mayoría no se nombra ninguno, así que los porcentajes no suman 100.",
  },
  casos: {
    titulo: "Los casos de cada partido",
    nota: "Un titular por caso (el de la fase más avanzada) con el número de medios que lo publicaron. Los titulares son los de los medios, con enlace a la noticia original.",
  },
  metodo: [
    ["Casos.", "Titulares de cientos de medios españoles (GKG de GDELT) que unas reglas por palabras clave señalan como posible corrupción, agrupados en casos (el mismo hecho contado por varios medios cuenta una vez)."],
    ["Hechos.", "Una IA (GLM-5.3 Flash) lee los titulares de cada caso y dice si es corrupción en España, si es un hecho (un paso policial, judicial, fiscal o administrativo), una acusación política o una opinión, y en qué fase está. Aquí solo cuentan los hechos."],
    ["Partido implicado.", "El de las personas o instituciones investigadas, acusadas ante un juez o condenadas, no el que denuncia. Un cargo cuenta para su partido solo si la IA lo sabe con seguridad para esa fecha; si no, el caso queda sin partido. En una muestra de 240 casos clasificada aparte por otra IA (Claude), coincidió en el 92 % en el tipo de noticia y en el 71–76 % en la fase exacta."],
    ["Qué no mide.", "Cuánta corrupción hay en cada partido. Un partido que gobierna más instituciones, o desde hace más tiempo, tiene más ocasiones de aparecer; y los medios no cubren por igual todos los casos."],
  ] as [string, string][],
};

/** Grupos de fase (corrupcion/indice.py, GRUPOS_FASE) */
export const FASES: Record<string, { nombre: string; detalle: string }> = {
  indicios: { nombre: "Indicios o denuncia", detalle: "revelaciones, sospechas, denuncias o querellas" },
  investigacion: { nombre: "Investigación", detalle: "diligencias, registros, la UCO o la Fiscalía investigan" },
  imputacion: { nombre: "Imputación o procesamiento", detalle: "investigados, detenidos, procesados" },
  juicio: { nombre: "Juicio", detalle: "en el banquillo, petición de penas" },
  condena: { nombre: "Condena", detalle: "condena recurrible o firme" },
  cerrado: { nombre: "Absolución o archivo", detalle: "absueltos, causa archivada o sobreseída" },
};
