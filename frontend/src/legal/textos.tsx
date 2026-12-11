import type { ReactNode } from "react";
import type { PaginaLegal } from "../components/Pie";

export const TITULAR = "Jaime Terciado Lirola";
export const EMAIL = "jaime.terciado@gmail.com";
/** Cambia al modificar cualquiera de los textos */
export const ACTUALIZADO = "10 de diciembre de 2026";

const Correo = () => <a href={`mailto:${EMAIL}`}>{EMAIL}</a>;
const Ext = ({ href, children }: { href: string; children: ReactNode }) => <a href={href} rel="noopener">{children}</a>;

interface Texto { titulo: string; resumen: string; secciones: [string, ReactNode][] }

export const LEGAL: Record<PaginaLegal, Texto> = {
  "aviso-legal": {
    titulo: "Aviso legal",
    resumen: "Quién está detrás de esta web, qué mide y en qué condiciones se ofrece.",
    secciones: [
      ["Titular", <>
        <p>En cumplimiento del artículo 10 de la Ley 34/2002, de servicios de la sociedad de la información y de comercio electrónico (LSSI-CE), se informa de que el titular de spaincorruption.jaterli.com es {TITULAR}, particular residente en España. Contacto: <Correo />.</p>
        <p>Es un proyecto personal sin ánimo de lucro: se usa gratis, sin registro y sin publicidad.</p>
      </>],
      ["Objeto", <p>La web elabora un índice de la corrupción en España <strong>tal como aparece en la prensa</strong>. Recoge de forma automática los titulares de medios españoles, filtra los que tratan de corrupción, les asigna una gravedad según la fase judicial y los agrega por meses y años. Los compara con datos oficiales: los del Consejo General del Poder Judicial, el Índice de Percepción de la Corrupción de Transparency International y el indicador de control de la corrupción del Banco Mundial.</p>],
      ["Qué mide y qué no", <p>El índice mide cuánto y con qué gravedad hablan los medios de corrupción, <strong>no la corrupción real</strong>. En él influyen la agenda de los medios, los ciclos electorales, la duración de los procesos judiciales y la cantidad de prensa que recogen las fuentes en cada periodo. No es un estudio oficial ni académico, y no debe usarse como prueba de la culpabilidad de nadie.</p>],
      ["Personas y partidos que aparecen en los titulares", <>
        <p>Los titulares que se muestran son los que publicaron los medios citados, sin modificar, y enlazan con la noticia original. Que una persona, una institución o un partido aparezca en ellos —o en los gráficos de partidos implicados y de enfoque de cada medio— solo refleja que un medio lo publicó. No implica que haya cometido delito alguno: toda persona es inocente mientras no se demuestre lo contrario en sentencia firme, y muchas investigaciones terminan en archivo o absolución.</p>
        <p>Si apareces en un titular o en un caso de la sección de últimas noticias y quieres que se retire o se corrija (por ejemplo, si el caso se archivó o terminó en absolución), escribe a <Correo /> indicando cuál. Se atenderá cuanto antes, y en todo caso en el plazo de un mes.</p>
      </>],
      ["Contenido automático e inteligencia artificial", <p>Todo el proceso es automático y sin revisión humana. Unas reglas por palabras clave hacen un primer filtro de los titulares. Después, un modelo de inteligencia artificial lee los titulares de cada caso y decide si trata de corrupción en España, qué tipo de noticia es, en qué fase judicial está y qué partido aparece implicado. La gravedad se calcula a partir de esa fase. En las acusaciones políticas, el modelo dice también quién acusa y deduce su partido por el cargo que ocupaba en esa fecha (página «Quién acusa a quién»), una deducción que puede fallar con personas poco conocidas o que cambiaron de partido. El titular de cada caso de la sección de últimas noticias lo redacta ese mismo modelo a partir de los titulares de los medios citados, con enlace a cada noticia original. Una segunda revisión automática descarta los titulares que añaden o cambian algún dato respecto a los originales, pero no es infalible. En una muestra clasificada aparte por otra inteligencia artificial, el modelo coincidió en la fase judicial exacta en el 71 % de los casos, lo que significa que también se equivoca. Puede haber noticias mal clasificadas, gravedades incorrectas, casos agrupados por error o atribuidos al partido equivocado.</p>],
      ["Responsabilidad", <p>El titular no garantiza que la información sea exacta, completa o esté actualizada, ni que la web esté siempre disponible. Tampoco responde de los daños que puedan derivarse de su uso, de errores en los datos de las fuentes o en su tratamiento automático, ni de interrupciones del servicio. El contenido de cada noticia es responsabilidad del medio que la publicó.</p>],
      ["Enlaces", <p>La web enlaza con las noticias originales y con las fuentes de datos. El titular no controla esos sitios ni responde de sus contenidos o de sus políticas.</p>],
      ["Propiedad intelectual", <>
        <p>El diseño, los textos y el código de la web pertenecen a {TITULAR}, salvo que se indique otra cosa. Los titulares pertenecen a los medios que los publicaron y se muestran solo como cita breve y enlace a la fuente. Los datos proceden de:</p>
        <ul>
          <li><Ext href="https://www.gdeltproject.org">The GDELT Project</Ext>: titulares de la prensa española. Uso libre citando la fuente.</li>
          <li><Ext href="https://www.poderjudicial.es/cgpj/es/Temas/Transparencia/Repositorio-de-datos-sobre-procesos-por-corrupcion/">Consejo General del Poder Judicial</Ext>: repositorio de datos sobre procesos por corrupción.</li>
          <li><Ext href="https://www.transparency.org/en/cpi">Transparency International</Ext>, a través de <Ext href="https://ourworldindata.org">Our World in Data</Ext>: Índice de Percepción de la Corrupción.</li>
          <li><Ext href="https://data.worldbank.org/indicator/GOV_WGI_CC_SC">Banco Mundial</Ext>: indicadores de gobernanza, con licencia <Ext href="https://creativecommons.org/licenses/by/4.0/">CC BY 4.0</Ext>.</li>
          <li>Los canales RSS de los propios medios.</li>
        </ul>
        <p>Puedes citar y enlazar la web indicando la fuente. Para reproducir su contenido de forma sistemática, pide permiso antes.</p>
      </>],
      ["Legislación aplicable", <p>Este aviso legal se rige por la legislación española. Consulta también la <a href="/privacidad/">política de privacidad</a> y la <a href="/cookies/">política de cookies</a>.</p>],
    ],
  },

  privacidad: {
    titulo: "Política de privacidad",
    resumen: "Qué datos personales se tratan al usar esta web y qué derechos tienes.",
    secciones: [
      ["Responsable", <>
        <p>{TITULAR}, particular residente en España. Para cualquier cuestión sobre tus datos: <Correo />.</p>
        <p>En pocas palabras: la web no tiene registro, formularios, cookies ni analítica, y no te pide ningún dato. Solo se tratan los datos técnicos que cualquier servidor web recibe al visitarlo.</p>
      </>],
      ["Registros del servidor", <>
        <p>Cada vez que visitas una página, el servidor anota tu dirección IP, la fecha y hora, la dirección pedida, el navegador que usas y la página de la que vienes.</p>
        <ul>
          <li><strong>Para qué:</strong> que la web funcione, protegerla de abusos y ataques y resolver errores.</li>
          <li><strong>Base legal:</strong> el interés legítimo en mantener el servicio seguro y en funcionamiento (artículo 6.1.f del RGPD).</li>
          <li><strong>Cuánto tiempo:</strong> 14 días; después se borran.</li>
          <li>No se usan para identificarte ni para crear perfiles, y no se ceden a nadie salvo obligación legal.</li>
        </ul>
      </>],
      ["Si escribes por email", <p>Se usan tu dirección y lo que cuentes solo para responderte, con tu consentimiento como base legal, y se conservan el tiempo necesario para atender tu mensaje. El correo lo gestiona Gmail (Google).</p>],
      ["Personas que aparecen en las noticias", <>
        <p>La web muestra titulares de prensa que pueden nombrar a personas, en su mayoría cargos públicos, relacionadas con casos de corrupción. Esos datos proceden de noticias ya publicadas por los medios y se tratan para informar sobre la corrupción tal como la refleja la prensa, un asunto de interés público. La base legal es el interés legítimo y la libertad de información (artículos 6.1.f y 85 del RGPD). Solo se guardan el titular, la fecha, el medio y el enlace a la noticia original.</p>
        <p>Para clasificar cada caso, el texto de los titulares se envía a un servicio de inteligencia artificial: la inferencia serverless de DigitalOcean. Solo se envían los titulares, nunca datos de quienes visitan la web.</p>
        <p>Si apareces en un titular, puedes oponerte a que se muestre o pedir que se corrija (por ejemplo, si el caso terminó en archivo o absolución) escribiendo a <Correo />.</p>
      </>],
      ["Proveedores y transferencias internacionales", <>
        <p>La web se aloja en un servidor de DigitalOcean, que trata los registros del servidor por cuenta del titular. DigitalOcean y Google pueden tratar datos fuera del Espacio Económico Europeo, con las garantías que exige el RGPD: el Marco de Privacidad de Datos UE-EE.&nbsp;UU. o las cláusulas contractuales tipo de la Comisión Europea.</p>
        <p>Tu navegador no se conecta a ningún servicio de terceros al cargar la web: las gráficas, los datos y los estilos se sirven desde el propio servidor. Solo sales de ella si pulsas un enlace a una noticia o a una fuente.</p>
      </>],
      ["Tus derechos", <>
        <p>Puedes pedir el acceso, la rectificación o la supresión de tus datos, oponerte a su tratamiento o pedir que se limite, y la portabilidad, escribiendo a <Correo />. Ten en cuenta que, con solo una dirección IP, puede no ser posible saber qué registros son tuyos.</p>
        <p>Si crees que no se han respetado tus derechos, puedes reclamar ante la <Ext href="https://www.aepd.es">Agencia Española de Protección de Datos</Ext>.</p>
      </>],
      ["Cambios", <p>Si cambia lo que se hace con los datos (por ejemplo, si se añadiera analítica), se actualizará esta página y su fecha. Consulta también el <a href="/aviso-legal/">aviso legal</a> y la <a href="/cookies/">política de cookies</a>.</p>],
    ],
  },

  cookies: {
    titulo: "Política de cookies",
    resumen: "Qué guarda esta web en tu navegador: nada.",
    secciones: [
      ["Esta web no usa cookies", <>
        <p>No instala cookies propias ni de terceros: ni de análisis, ni de publicidad, ni de redes sociales. Por eso no verás ningún aviso para aceptarlas.</p>
        <p>Tampoco guarda nada en tu navegador por otros medios (almacenamiento local o de sesión) ni carga recursos de otros servidores, como fuentes tipográficas, mapas o vídeos.</p>
      </>],
      ["Al seguir un enlace", <p>Los titulares enlazan con la noticia en la web de cada medio, y la metodología, con las fuentes de datos. Al pulsar uno de esos enlaces sales de esta web: el sitio de destino puede usar sus propias cookies según su política, que no depende del titular de esta.</p>],
      ["Cómo gestionar las cookies en tu navegador", <>
        <p>Aunque esta web no las use, puedes ver y borrar las cookies que guardan otros sitios desde la configuración de tu navegador:</p>
        <ul>
          <li><Ext href="https://support.google.com/chrome/answer/95647">Google Chrome</Ext></li>
          <li><Ext href="https://support.mozilla.org/es/kb/Borrar%20cookies">Mozilla Firefox</Ext></li>
          <li><Ext href="https://support.apple.com/es-es/guide/safari/sfri11471/mac">Safari</Ext></li>
          <li><Ext href="https://support.microsoft.com/es-es/microsoft-edge/eliminar-las-cookies-en-microsoft-edge-63947406-40ac-c3b8-57b9-2a946a29ae09">Microsoft Edge</Ext></li>
        </ul>
      </>],
      ["Cambios", <p>Si en el futuro se añadieran cookies (por ejemplo, de analítica), se actualizará esta página y se pedirá tu consentimiento antes de instalarlas. Consulta también el <a href="/aviso-legal/">aviso legal</a> y la <a href="/privacidad/">política de privacidad</a>.</p>],
    ],
  },
};
