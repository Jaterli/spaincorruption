import type { ReactNode } from "react";

/** Títulos y explicaciones de los paneles: los usan los paneles con datos y su versión
 *  «cargando» (que es la que va en el HTML prerenderizado, para buscadores) */
export const PANELES = {
  indice: {
    titulo: "Histórico del nivel de corrupción",
    nota: "100 = nivel medio de todo el periodo. Suma la gravedad de los casos de cada mes o año, la divide entre los titulares de prensa publicados ese periodo y la compara con esa media. Las bandas marcan cada Gobierno (en la vista mensual). Pulsa un punto para ver sus noticias. El mes o año en curso se añade cuando termina.",
    alto: 400,
  },
  casos: {
    titulo: "Casos distintos y gravedad media",
    nota: "Un mismo titular publicado en varios medios cuenta como un caso.",
    alto: 240,
  },
  partidos: {
    titulo: "Partidos implicados en los casos",
    nota: <>Porcentaje de los casos de corrupción de cada año cuyos titulares presentan como <strong>implicado</strong> a cada partido: el de las personas o instituciones investigadas, acusadas ante un juez o condenadas, no el que denuncia. Solo cuentan los hechos (investigaciones, juicios, condenas…), no las acusaciones entre políticos (están en <a href="/acusaciones/">quién acusa a quién</a>) ni las opiniones. Un caso puede implicar a varios partidos, y en la mayoría no se nombra ninguno. Lo clasifica una IA (GLM-5.3 Flash) leyendo los titulares de cada caso. Mide presencia en las noticias, no culpabilidad: un partido que gobierna más instituciones tiene más ocasiones de aparecer. Todos los gráficos usan la misma escala.</>,
    alto: 520,
  },
  medios: {
    titulo: "Enfoque de cada medio",
    nota: (minimo: number): ReactNode => <>Cuánto carga cada medio sus noticias de corrupción sobre el PP o sobre el PSOE, comparado con lo que cabría esperar si en las mismas fechas hubiera publicado lo mismo que la media de la prensa. Así no influye quién gobernaba cuando publicó. <strong>+10</strong> significa que la parte de sus noticias que implica al PP supera en 10 puntos a lo esperado, una vez restado lo mismo para el PSOE. La barra es el margen de error del 95 %: en rojo (PSOE) o azul (PP) los medios cuya inclinación lo supera; en gris, los que no se distinguen del azar. Un enfoque marcado no prueba sesgo por sí solo: también influyen la cobertura regional (un diario balear habla más del Gobierno balear) y la especialización de cada medio. Solo medios con al menos {minimo.toLocaleString("es-ES")} noticias de corrupción.</>,
    alto: 620,
  },
  contraste: {
    titulo: "Noticias frente a datos oficiales",
    nota: "¿El ruido en los medios se corresponde con procesos judiciales reales y con lo que miden los índices internacionales? Datos anuales del CGPJ, Transparency International y el Banco Mundial; cada gráfico tiene su propia escala.",
    alto: 480,
  },
  cobertura: {
    titulo: "Peso de la corrupción en la prensa española",
    nota: "Porcentaje de los titulares de medios españoles recogidos por GDELT (unos 10.000 al día) que tratan de corrupción. Como está dividido entre el total, no depende de cuántos medios se lean cada día.",
    alto: 280,
  },
} as const;
