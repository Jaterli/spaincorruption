/** Textos de la página /acusaciones/ (van en el HTML prerenderizado) */
export const TEXTOS = {
  titulo: "Quién acusa a quién de corrupción",
  entradilla:
    "Las acusaciones de corrupción entre partidos que publica la prensa española desde septiembre de 2019: quién acusa, a qué partido acusa y cuánto pesa cada par. No son casos judiciales, sino declaraciones, críticas y debate político. Mide la presión que un partido ejerce sobre otro en las noticias, no si las acusaciones son ciertas.",
  matriz: {
    titulo: "Matriz de acusaciones",
    nota: "Cada fila es quien acusa; cada columna, el partido acusado. Cada celda cuenta las acusaciones (casos distintos) de ese par: cuanto más oscura, más acusaciones. Pulsa una celda para ver sus titulares.",
    pie: "Total: acusaciones distintas en las que ese partido acusa (fila) o es acusado (columna), incluidas aquellas en las que no se identifica a la otra parte; por eso no coincide con la suma de la fila. Una acusación puede tener varios acusadores y varios acusados. Solo aparecen los partidos que más acusan (al menos 10 acusaciones) y los 10 más acusados; el resto está en «Ver tabla». «Sin partido» agrupa a jueces, periodistas, sindicatos, asociaciones, empresas y ciudadanos.",
  },
  evolucion: {
    titulo: "Los pares con más acusaciones, mes a mes",
    nota: "Acusaciones de cada par por cada 10.000 titulares de prensa publicados ese mes (como el índice de la portada: así no cuenta cuánta prensa recoge GDELT cada año). Todos los gráficos usan la misma escala. Las acusaciones se concentran en campañas electorales y en los momentos en que estalla un caso.",
  },
  acusadores: {
    titulo: "Quién acusa más",
    nota: "Personas e instituciones que más acusaciones protagonizan (los partidos como tales, «el PP pide…», solo cuentan en la matriz). El partido de una persona lo deduce la IA por su cargo en la fecha de la noticia, o lo dice el propio titular («Buruaga (PP)»). «Feijóo» y «Alberto Núñez Feijóo» cuentan juntos; dos personas del mismo partido con el mismo apellido («Óscar López», «Patxi López») van por separado, y si el titular solo da el apellido, el caso queda en una fila propia.",
  },
  metodo: [
    ["Acusaciones.", "Son los casos que la clasificación con IA de la portada marca como acusación política: declaraciones, críticas, debate parlamentario o mítines, no pasos judiciales. Los titulares repetidos en varios medios cuentan una vez."],
    ["Quién acusa.", "La misma IA que clasifica los casos (GLM-5.3 Flash), al leer los titulares de cada acusación, dice quién acusa (hasta tres) y cómo sabe su partido: porque el titular nombra al partido («el PP exige…»), porque es una persona que era dirigente, cargo o portavoz de ese partido en esa fecha, o porque es un Gobierno, que se atribuye al partido que lo preside. Quien se defiende de una acusación o habla de la corrupción en general no cuenta como acusador."],
    ["Partido acusado.", "El de las personas, Gobiernos o instituciones a los que se acusa de corrupción o de taparla. Si se acusa a alguien sin partido (un juez, una empresa, una federación), la acusación no tiene destino y no entra en la matriz."],
    ["Lo deducido.", "Atribuir una persona a un partido es una deducción de la IA, que se puede equivocar con cargos poco conocidos o con quien cambió de partido. La casilla «Solo los partidos que nombra el titular» deja solo lo que dice el propio titular. En una muestra de 60 acusaciones revisada por otra IA (Claude), el origen y el destino coincidieron en 55."],
  ] as [string, string][],
  aviso:
    "Ojo: esto mide cuánto se acusan los partidos en las noticias, no si las acusaciones son ciertas ni cuánta corrupción hay. Influyen la agenda de los medios, quién gobierna (se acusa más al que gobierna) y lo que cada medio elige contar.",
};
