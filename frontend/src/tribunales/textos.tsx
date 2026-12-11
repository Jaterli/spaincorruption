/** Textos de la página /tribunales/ (van en el HTML prerenderizado) */
export const TEXTOS = {
  titulo: "Lo que dicen los tribunales",
  entradilla:
    "Las sentencias, imputaciones, juicios y archivos de casos de corrupción tal como los comunican los propios tribunales, a través del Consejo General del Poder Judicial, y al lado cómo los contó la prensa. Es la fuente primaria de muchas de las noticias que mide el índice.",
  aviso: (
    <>
      Se muestran el titular y el extracto que el CGPJ distribuye en su canal RSS «Noticias Judiciales», con enlace a la noticia completa en poderjudicial.es. El CGPJ no publica condiciones de reutilización de sus textos, así que no reproducimos el texto completo.
    </>
  ),
  metodo: [
    ["Fuente.", "El canal RSS «Noticias Judiciales» del CGPJ, que reúne las comunicaciones del Tribunal Supremo, la Audiencia Nacional, los tribunales superiores de justicia y las audiencias provinciales. Se lee cada hora; el canal solo trae el último mes, así que el archivo crece desde que la web empezó a leerlo."],
    ["Qué es corrupción.", "Cada noticia pasa por la misma clasificación con IA que los casos de la prensa: si es corrupción en España, en qué fase está y qué partido aparece implicado. Aquí solo se muestran las de corrupción (en torno a una de cada diez noticias judiciales)."],
    ["Cómo lo contó la prensa.", "Se busca el caso de la prensa que cuenta lo mismo: publicado entre dos días antes y cuatro después, con las mismas palabras distintivas (nombres de personas, lugares, casos). Si no aparece, puede que la prensa no lo recogiera o que lo contara con otras palabras."],
    ["Otras fuentes revisadas.", "La Fiscalía prohíbe reproducir sus contenidos sin autorización y sus notas son sobre todo institucionales. El Congreso permite reutilizar su información citando la fuente, pero su web rechaza las descargas automáticas. El Tribunal de Cuentas permite reproducir sin fines comerciales, pero publica informes de fiscalización, no sentencias ni imputaciones."],
  ] as [string, string][],
};
