/**
 * Metadatos de cada página para buscadores y redes sociales. Los usa vite.config.ts al
 * compilar (rellena los __MARCADORES__ de cada HTML). Sin JSX: lo carga la configuración de Vite.
 */
export const SITIO = "https://spaincorruption.jaterli.com";
export const NOMBRE = "Índice de corrupción en España";
export const AUTOR = { nombre: "Jaime Terciado", url: "https://jaterli.com" };

export type PaginaSeo = "index" | "tribunales" | "partidos" | "medios" | "metodologia" | "acusaciones" | "aviso-legal" | "privacidad" | "cookies";

/** imagen: la de compartir (1200×630, de scripts/og.py); miga: nombre corto en las migas de pan */
interface Meta { titulo: string; descripcion: string; ruta: string; imagen: string; miga: string }

// Títulos de 60 caracteres como mucho y descripciones de 155: Google corta lo que pasa de ahí.
// Sin el sufijo « · Índice de corrupción en España» (33 caracteres): el nombre va en los datos estructurados
export const META: Record<PaginaSeo, Meta> = {
  index: {
    titulo: "Índice de corrupción en España: casos y partidos desde 2019",
    descripcion: "Cuánta corrupción publica la prensa española cada mes desde 2019: índice, casos y su gravedad, partidos implicados, enfoque de cada medio y datos del CGPJ.",
    ruta: "/",
    imagen: "/og/portada.jpg",
    miga: "Inicio",
  },
  partidos: {
    titulo: "Partidos implicados en casos de corrupción en España",
    descripcion: "Qué partidos aparecen implicados en casos de corrupción desde 2019: evolución mensual, fase judicial, casos con cada Gobierno y acusaciones recibidas.",
    ruta: "/partidos/",
    imagen: "/og/partidos.jpg",
    miga: "Partidos",
  },
  medios: {
    titulo: "Cómo cuenta la corrupción cada medio español",
    descripcion: "Qué medios españoles cargan sus noticias de corrupción sobre el PP o el PSOE, qué parte son hechos u opinión y la ficha de cada medio, desde 2019.",
    ruta: "/medios/",
    imagen: "/og/medios.jpg",
    miga: "Medios",
  },
  tribunales: {
    titulo: "Lo que dicen los tribunales sobre la corrupción",
    descripcion: "Sentencias, imputaciones y juicios por corrupción comunicados por los tribunales (CGPJ), con enlace a la noticia oficial y a cómo la contó la prensa.",
    ruta: "/tribunales/",
    imagen: "/og/tribunales.jpg",
    miga: "Tribunales",
  },
  metodologia: {
    titulo: "Metodología del Índice de corrupción en España",
    descripcion: "Cómo se calcula el Índice de corrupción en España: fuentes, clasificación con IA y su precisión, gravedad judicial, datos oficiales y datos abiertos.",
    ruta: "/metodologia/",
    imagen: "/og/metodologia.jpg",
    miga: "Metodología",
  },
  acusaciones: {
    titulo: "Quién acusa a quién de corrupción en España",
    descripcion: "Las acusaciones de corrupción entre partidos en la prensa española desde 2019: quién acusa a quién, cuánto, cuándo y los principales acusadores.",
    ruta: "/acusaciones/",
    imagen: "/og/acusaciones.jpg",
    miga: "Acusaciones",
  },
  "aviso-legal": {
    titulo: `Aviso legal · ${NOMBRE}`,
    descripcion: "Quién está detrás del Índice de corrupción en España, qué mide (la corrupción en la prensa, no la real) y en qué condiciones se ofrece.",
    ruta: "/aviso-legal/",
    imagen: "/og/portada.jpg",
    miga: "Aviso legal",
  },
  privacidad: {
    titulo: `Política de privacidad · ${NOMBRE}`,
    descripcion: "Qué datos personales trata el Índice de corrupción en España: sin registro, sin cookies y sin analítica. Derechos y cómo pedir la retirada de un titular.",
    ruta: "/privacidad/",
    imagen: "/og/portada.jpg",
    miga: "Privacidad",
  },
  cookies: {
    titulo: `Política de cookies · ${NOMBRE}`,
    descripcion: "El Índice de corrupción en España no usa cookies ni guarda nada en tu navegador.",
    ruta: "/cookies/",
    imagen: "/og/portada.jpg",
    miga: "Cookies",
  },
};

const AUTOR_LD = { "@type": "Person", name: AUTOR.nombre, url: AUTOR.url };

/** Datos estructurados de la portada: el sitio y el conjunto de datos (Google Dataset Search) */
export function jsonLdPortada() {
  const autor = AUTOR_LD;
  return [
    { "@context": "https://schema.org", "@type": "WebSite", name: NOMBRE, url: `${SITIO}/`, inLanguage: "es", author: autor },
    {
      "@context": "https://schema.org",
      "@type": "Dataset",
      name: "Índice de corrupción en la prensa española",
      description: "Serie mensual desde septiembre de 2019 de la corrupción que publican los medios españoles: casos de corrupción por mes (titulares de cientos de medios, vía el GKG de GDELT), su gravedad según la fase judicial, el índice relativo a la media (100 = media del periodo), los partidos que aparecen como implicados según una clasificación con IA, el enfoque de cada medio y la comparación con los datos del Consejo General del Poder Judicial, el Índice de Percepción de la Corrupción y el indicador del Banco Mundial. Mide la corrupción que aparece en las noticias, no la corrupción real.",
      url: `${SITIO}/`,
      inLanguage: "es",
      creator: autor,
      isAccessibleForFree: true,
      temporalCoverage: "2019-09/..",
      spatialCoverage: { "@type": "Country", name: "España" },
      keywords: ["corrupción", "España", "prensa", "partidos políticos", "medios de comunicación", "GDELT", "CGPJ"],
      variableMeasured: [
        "Índice de corrupción en la prensa (100 = media del periodo)",
        "Casos de corrupción distintos por mes",
        "Gravedad media de los casos (1-10)",
        "Porcentaje de casos con cada partido implicado",
        "Porcentaje de titulares de medios españoles que tratan de corrupción",
      ],
      isBasedOn: ["https://www.gdeltproject.org", "https://www.poderjudicial.es", "https://www.transparency.org/en/cpi", "https://data.worldbank.org/indicator/GOV_WGI_CC_SC"],
      distribution: [
        { "@type": "DataDownload", encodingFormat: "application/json", contentUrl: `${SITIO}/api/serie?granularidad=mes`, name: "Serie mensual del índice" },
        { "@type": "DataDownload", encodingFormat: "application/json", contentUrl: `${SITIO}/api/partidos`, name: "Casos por partido implicado y año" },
        { "@type": "DataDownload", encodingFormat: "application/json", contentUrl: `${SITIO}/api/medios`, name: "Enfoque de cada medio" },
      ],
    },
  ];
}


/** Migas de pan «Inicio › Sección» (Google las muestra en lugar de la URL) */
export function migas(nombre: string, url: string) {
  return {
    "@context": "https://schema.org",
    "@type": "BreadcrumbList",
    itemListElement: [
      { "@type": "ListItem", position: 1, name: "Inicio", item: `${SITIO}/` },
      { "@type": "ListItem", position: 2, name: nombre, item: url },
    ],
  };
}

/** Conjunto de datos de una sección, con sus descargas en JSON */
function conjunto(pagina: PaginaSeo, nombre: string, descripcion: string, variables: string[], descargas: [string, string][]) {
  return {
    "@context": "https://schema.org",
    "@type": "Dataset",
    name: nombre,
    description: descripcion,
    url: SITIO + META[pagina].ruta,
    inLanguage: "es",
    creator: AUTOR_LD,
    isAccessibleForFree: true,
    temporalCoverage: "2019-09/..",
    spatialCoverage: { "@type": "Country", name: "España" },
    variableMeasured: variables,
    isPartOf: { "@type": "Dataset", name: "Índice de corrupción en la prensa española", url: `${SITIO}/` },
    distribution: descargas.map(([ruta, titulo]) => ({ "@type": "DataDownload", encodingFormat: "application/json", contentUrl: SITIO + ruta, name: titulo })),
  };
}

const DATASETS: Partial<Record<PaginaSeo, object>> = {
  partidos: conjunto(
    "partidos",
    "Partidos implicados en casos de corrupción en la prensa española",
    "Porcentaje de los casos de corrupción publicados cada mes por la prensa española en los que aparece implicado cada partido político, desde septiembre de 2019, según una clasificación con IA de los titulares. Incluye la fase judicial de los casos y las acusaciones que recibe cada partido. Mide lo que publica la prensa, no la corrupción real.",
    ["Porcentaje de casos con cada partido implicado", "Casos por fase judicial y partido", "Acusaciones recibidas por partido"],
    [["/api/partidos/detalle", "Casos por partido y mes"], ["/api/partidos?granularidad=anio", "Casos por partido y año"]],
  ),
  medios: conjunto(
    "medios",
    "Enfoque de los medios españoles en las noticias de corrupción",
    "Para cada medio español, cuántos de sus titulares de corrupción implican al PP o al PSOE y qué parte son hechos judiciales u opinión, desde septiembre de 2019, según una clasificación con IA de los titulares.",
    ["Saldo PP − PSOE de los casos de corrupción de cada medio", "Reparto por tipo de noticia (hechos, acusación, opinión)", "Titulares de corrupción por medio"],
    [["/api/medios", "Enfoque de cada medio"], ["/api/medios/perfil", "Perfil de cada medio por tipo de noticia"]],
  ),
  acusaciones: conjunto(
    "acusaciones",
    "Acusaciones de corrupción entre partidos en la prensa española",
    "Quién acusa a quién de corrupción en los titulares de la prensa española desde septiembre de 2019: partido acusador, partido acusado y número de casos por mes, según una clasificación con IA de los titulares.",
    ["Acusaciones por partido acusador y acusado", "Acusaciones por mes"],
    [["/api/acusaciones", "Matriz de acusaciones entre partidos"], ["/api/acusaciones/serie", "Acusaciones por mes"]],
  ),
};

/** Datos estructurados de cada página: la portada, o migas de pan más el conjunto de datos de la sección */
export function jsonLdPagina(pagina: PaginaSeo): object[] {
  if (pagina === "index") return jsonLdPortada();
  const m = META[pagina];
  const dataset = DATASETS[pagina];
  return [migas(m.miga, SITIO + m.ruta), ...(dataset ? [dataset] : [])];
}
