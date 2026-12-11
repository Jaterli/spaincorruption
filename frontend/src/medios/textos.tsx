/** Textos de la página /medios/ (van en el HTML prerenderizado) */
export const TEXTOS = {
  titulo: "Cómo cuenta la corrupción cada medio",
  entradilla:
    "Cuánta corrupción publica cada medio español desde 2019, de qué tipo (hechos judiciales, acusaciones entre políticos u opinión), qué parte de los grandes casos cubre y sobre qué partido carga sus noticias en comparación con el resto de la prensa. Solo medios que recoge GDELT con suficientes noticias.",
  enfoque: {
    titulo: "Enfoque de cada medio: ¿más sobre el PP o sobre el PSOE?",
  },
  perfil: {
    titulo: "Qué tipo de corrupción publica cada medio",
    nota: (grandes: number) => `Reparto de las noticias de corrupción de cada medio según la clasificación con IA: hechos (pasos judiciales, policiales o administrativos), acusaciones entre políticos, opinión (columnas, entrevistas, análisis) y otro (leyes, reformas, informes). «Grandes casos cubiertos»: de los casos que publicaron al menos ${grandes} medios en los meses en que el medio aparece en GDELT, qué parte publicó él. GDELT no recoge todas las noticias de cada medio, así que esa cifra es un mínimo. Pulsa una cabecera para ordenar y un medio para ver su ficha.`,
  },
  ficha: {
    titulo: "Ficha de un medio",
    nota: "Sus noticias de corrupción mes a mes, cómo ha cambiado su enfoque cada año y sus últimos titulares.",
  },
  metodo: [
    ["Noticias.", "Titulares de cientos de medios españoles en el GKG de GDELT que unas reglas por palabras clave señalan como posible corrupción y que una IA (GLM-5.3 Flash) confirma como corrupción en España. Cada medio es su dominio web (elmundo.es, eldiario.es…)."],
    ["Enfoque.", "Para cada medio se compara la parte de sus noticias de hechos que implica al PP y la que implica al PSOE con la que tendría si, en los mismos meses, hubiera publicado lo mismo que el conjunto de la prensa. Así no influye quién gobernaba ni cuándo empezó GDELT a recoger el medio. La diferencia PP − PSOE va con su margen de error del 95 %."],
    ["Tipo de noticia.", "La misma clasificación con IA de la portada: hecho, acusación política, opinión u otro. Una proporción alta de acusaciones u opinión indica una cobertura más política que judicial."],
    ["Qué no mide.", "Si un medio es veraz o tiene sesgo. Un enfoque marcado puede deberse a su ámbito regional (un diario balear habla más del Gobierno balear), a su especialización o a que GDELT recoge solo parte de sus noticias."],
  ] as [string, string][],
};

/** Tipos de noticia (casos_ia.tipo) */
export const TIPOS: Record<string, string> = { hecho: "Hecho", acusacion: "Acusación política", opinion: "Opinión", otro: "Otro" };

/** Fases (casos_ia.fase) */
export const FASES: Record<string, string> = {
  sospecha: "sospecha", denuncia: "denuncia", investigacion: "investigación", imputacion: "imputación",
  procesamiento: "procesamiento", juicio: "juicio", condena: "condena", firme: "sentencia firme",
  absolucion: "absolución", archivo: "archivo",
};
