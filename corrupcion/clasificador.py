"""Clasificación de cada caso por IA: si es corrupción en España, qué tipo de noticia es, en qué
fase judicial está y qué partidos aparecen como implicados.

Las palabras clave (puntuacion.py) solo deciden qué titulares pueden ser de corrupción: no
entienden el contexto («Ayuso condena al PSOE» no es una condena; «Corrupción en Miami» es una
serie; una columna de opinión no es un caso). El modelo lee los titulares de cada caso (ya
agrupados: historias.py) y responde a preguntas cerradas. La gravedad NO la decide el modelo:
la calcula Python a partir de la fase, con la misma escala de siempre, para que sea estable y
explicable.

  es        True si trata de corrupción en España
  tipo      hecho (paso policial, judicial, fiscal o administrativo) | acusacion (declaraciones y
            debate político) | opinion (columnas, análisis, entrevistas, encuestas, reportajes) |
            otro (leyes, reformas, planes, nombramientos, informes generales)
  fase      solo para los hechos (ver FASES); «ninguna» para el resto
  partidos  implicados (no los que acusan), como partidos.py
"""
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

from . import config
from .partidos import PARTIDOS, CuotaAgotada, _normalizar_partido, modelo_configurado, pedir_json

FASES = ["ninguna", "sospecha", "denuncia", "investigacion", "imputacion", "procesamiento", "juicio",
         "condena", "firme", "absolucion", "archivo"]
TIPOS = ["hecho", "acusacion", "opinion", "otro"]

ESQUEMA = {
    "type": "object", "additionalProperties": False, "required": ["r"],
    "properties": {"r": {"type": "array", "items": {
        "type": "object", "additionalProperties": False, "required": ["i", "es", "tipo", "fase", "p"],
        "properties": {
            "i": {"type": "integer"},
            "es": {"type": "boolean"},
            "tipo": {"type": "string", "enum": TIPOS},
            "fase": {"type": "string", "enum": FASES},
            "p": {"type": "array", "items": {"type": "string", "enum": PARTIDOS}},
        }}}},
}

PROMPT = """Clasificas noticias de la prensa española para un índice de corrupción en España.

Cada caso trae uno o varios titulares (el mismo hecho contado por distintos medios) y su fecha.
Responde para cada caso:

es: true si trata de corrupción en España: malversación, cohecho, soborno, prevaricación, tráfico
  de influencias, blanqueo ligado a cargos o fondos públicos, financiación ilegal, enchufismo,
  fraude con dinero público, corrupción policial o judicial, o corrupción en empresas o deporte
  españoles cuando hay un posible delito. false si:
  - es de otro país (aunque lo cuente un medio español), salvo que implique a españoles o a
    instituciones españolas;
  - la palabra se usa en otro sentido o es cultura y espectáculo: series («Corrupción en Miami»),
    películas, óperas, novelas, entrevistas a artistas que hablan de la corrupción en general,
    prensa rosa, sucesos, «restos incorruptos», una mordedura, «corrupción de menores», un soborno
    en un programa de televisión, consejos a empresas sobre cumplimiento normativo;
  - no trata de corrupción (p. ej. «justicia prevaricadora» como insulto en un debate sobre otra cosa).

tipo:
  - hecho: un paso concreto policial, judicial, fiscal o administrativo en un caso: registro,
    detención, denuncia o querella presentada, citación, imputación, procesamiento, juicio,
    petición de pena, sentencia, archivo, absolución, informe de la UCO o la UDEF, auditoría,
    revelaciones de un medio sobre un caso concreto. También lo que dicen acusados, testigos o
    abogados en un juicio o ante el juez («X niega ante el juez...», «Rajoy declara en el juicio...»)
    y «a juicio los exconcejales...».
  - acusacion: declaraciones, críticas o acusaciones de políticos o partidos, debate parlamentario,
    mítines, reacciones («Feijóo dice que...», «el PSOE pide explicaciones...», «X niega...»).
  - opinion: columnas, editoriales, análisis, entrevistas, reportajes, encuestas, libros, series.
    Un titular que empieza por un nombre y dos puntos suele ser una columna.
  - otro: leyes, reformas penales, planes o medidas contra la corrupción, nombramientos y ceses
    de fiscales, informes y rankings generales.

fase (solo si tipo es «hecho»; si no, «ninguna»). La fase en que está el caso según los titulares:
  - sospecha: indicios, revelaciones, informes o audios que apuntan a alguien, sin procedimiento.
  - denuncia: denuncia o querella presentada o anunciada ante un juzgado, fiscalía u oficina antifraude.
  - investigacion: diligencias abiertas, registros, la UCO o la fiscalía investigan, piden imputar.
  - imputacion: investigado o imputado, detenido, citado como investigado.
  - procesamiento: auto de procesamiento o apertura de juicio oral.
  - juicio: juicio en curso, en el banquillo, petición de penas, visto para sentencia.
  - condena: sentencia condenatoria que aún puede recurrirse.
  - firme: condena firme o confirmada por el Supremo, entrada en prisión por condena.
  - absolucion: absuelto, condena anulada o revocada (también por el Constitucional).
  - archivo: causa archivada o sobreseída, querella inadmitida, no se investiga, «deja fuera de la
    causa a X».
  Para «firme» basta con que la condena lo sea: entrada en prisión o ejecución de una condena
  firme, o recursos posteriores a ella.
  Cuidado: «X condena los hechos» o «sentencia que...» en el sentido de opinar no es una condena.

p: partidos políticos españoles IMPLICADOS: el de las personas o instituciones sospechosas,
  investigadas, acusadas o condenadas, o el que se financió ilegalmente. No el que denuncia, acusa,
  critica o pide dimisiones. Un cargo cuenta para su partido solo si lo sabes con seguridad para
  la fecha. Si no se puede saber con seguridad, lista vacía.
  Etiquetas: {partidos}. Junts incluye CiU, Convergència y PDeCAT; Podemos incluye Unidas Podemos;
  Otro, cualquier otro partido español.

Devuelve SOLO este JSON, una entrada por caso y en el mismo orden:
{{"r": [{{"i": 1, "es": true, "tipo": "hecho", "fase": "imputacion", "p": ["PP"]}}]}}

Casos:
{casos}"""


def clasificar_lote(casos, modelo=None):
    """casos: [{"fecha", "titulos": [...]}] -> [{"es", "tipo", "fase", "partidos"}] en el mismo orden"""
    bloques = []
    for i, c in enumerate(casos, 1):
        lineas = "\n".join(f"- {t[:300]}" for t in c["titulos"])
        bloques.append(f"Caso {i} [{c['fecha']}]:\n{lineas}")
    respuesta = pedir_json(PROMPT.format(partidos=", ".join(PARTIDOS), casos="\n\n".join(bloques)), ESQUEMA, "casos", modelo)
    filas = {int(e["i"]): e for e in respuesta["r"]}
    if len(filas) != len(casos):
        raise ValueError(f"el modelo devolvió {len(filas)} respuestas para {len(casos)} casos")
    salida = []
    for i in range(1, len(casos) + 1):
        e = filas[i]
        tipo = e["tipo"] if e["tipo"] in TIPOS else "otro"
        fase = e["fase"] if tipo == "hecho" and e["fase"] in FASES else "ninguna"
        partidos = sorted({_normalizar_partido(p) for p in e.get("p") or []} - {None})
        salida.append({"es": bool(e["es"]), "tipo": tipo, "fase": fase, "partidos": partidos})
    return salida


LOTE = 30
MAX_TITULARES = 5
# Si llegan noticias nuevas a un caso de estos últimos días, se vuelve a clasificar (la fase avanza)
DIAS_RECLASIFICAR = 30


def pendientes(con):
    """Casos sin clasificar, o recientes con noticias posteriores a su clasificación"""
    filas = con.execute("""
        WITH c AS (
            SELECT historia, MAX(fecha) AS ultima FROM noticias WHERE relevante GROUP BY historia
        )
        SELECT n.historia, n.titulo, c.ultima
        FROM noticias n JOIN c USING (historia) LEFT JOIN casos_ia i USING (historia)
        WHERE n.relevante AND (i.historia IS NULL
              OR (c.ultima > i.ultima AND c.ultima >= current_date - %s::int))
        ORDER BY c.ultima DESC, n.historia, n.gravedad DESC, n.fecha""", [DIAS_RECLASIFICAR]).fetchall()
    casos = {}
    for f in filas:
        c = casos.setdefault(f["historia"], {"historia": f["historia"], "fecha": f["ultima"], "titulos": []})
        if f["titulo"] not in c["titulos"] and len(c["titulos"]) < MAX_TITULARES:
            c["titulos"].append(f["titulo"])
    return list(casos.values())


def _guardar(con, lote, resultados, modelo):
    con.execute("""
        INSERT INTO casos_ia (historia, es, tipo, fase, partidos, modelo, ultima)
        SELECT h, e, t, f, COALESCE(string_to_array(NULLIF(p, ''), '|'), '{}'), %s, u
        FROM unnest(%s::text[], %s::boolean[], %s::text[], %s::text[], %s::text[], %s::date[]) AS x(h, e, t, f, p, u)
        ON CONFLICT (historia) DO UPDATE SET es = EXCLUDED.es, tipo = EXCLUDED.tipo, fase = EXCLUDED.fase,
            partidos = EXCLUDED.partidos, modelo = EXCLUDED.modelo, ultima = EXCLUDED.ultima, clasificado = now()""",
        [modelo, [c["historia"] for c in lote], [r["es"] for r in resultados], [r["tipo"] for r in resultados],
         [r["fase"] for r in resultados], ["|".join(r["partidos"]) for r in resultados], [c["fecha"] for c in lote]])


def clasificar_pendientes(con, max_peticiones=None, paralelo=None, log=print):
    """Clasifica los casos pendientes, `paralelo` lotes a la vez. Lo que falle queda pendiente."""
    return procesar_lotes(con, pendientes(con), clasificar_lote, _guardar, "Clasificación", LOTE,
                          max_peticiones, paralelo, log)


def procesar_lotes(con, casos, fn_lote, fn_guardar, etiqueta, tam, max_peticiones=None, paralelo=None, log=print):
    """Pide al modelo `fn_lote(lote)` para los casos, de `tam` en `tam` y `paralelo` lotes a la
    vez, con 3 intentos por lote, y guarda cada respuesta con `fn_guardar(con, lote, res, modelo)`.
    Lo que falle queda pendiente; si se agota la cuota, para. Devuelve cuántos casos guardó."""
    if not casos:
        return 0
    lotes = [casos[k:k + tam] for k in range(0, len(casos), tam)]
    if max_peticiones is not None:
        lotes = lotes[:max_peticiones]
    paralelo = max(1, int(paralelo or config.get("PARTIDOS_PARALELO", 1)))
    modelo = modelo_configurado()
    parar, hechos, n = threading.Event(), 0, 0

    def trabajo(lote):
        if parar.is_set():
            return lote, None
        for intento in range(3):
            try:
                return lote, fn_lote(lote)
            except CuotaAgotada:
                raise
            except Exception:  # JSON incompleto, se agotan los tokens, red...
                if intento == 2:
                    raise
                time.sleep(10 * (intento + 1))

    with ThreadPoolExecutor(max_workers=paralelo) as ex:
        for futuro in as_completed([ex.submit(trabajo, l) for l in lotes]):
            n += 1
            try:
                lote, res = futuro.result()
            except CuotaAgotada as e:
                log(f"{etiqueta}: cuota de {modelo} agotada ({e})")
                parar.set()
                continue
            except Exception as e:
                log(f"{etiqueta}: lote fallido ({e}); queda pendiente")
                continue
            if res:
                fn_guardar(con, lote, res, modelo)
                hechos += len(lote)
            if n % 20 == 0:
                log(f"  {etiqueta.lower()}: {hechos}/{len(casos)} casos")
    log(f"{etiqueta}: {hechos} casos clasificados con {modelo}, {len(casos) - hechos} pendientes")
    return hechos
