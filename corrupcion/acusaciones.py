"""Quién acusa a quién: origen y destino de las acusaciones políticas de corrupción.

El clasificador (clasificador.py) marca como «acusacion» los casos que son declaraciones,
críticas o debate político, y da los partidos acusados. Aquí la IA vuelve a leer solo esos
casos y dice quién acusa y de qué partido es, y cómo lo sabe:

  nombrado     el titular nombra al partido como acusador («el PP pide...», «Vox acusa...»)
  miembro      una persona que el modelo sabe que era dirigente, cargo o portavoz de ese
               partido en esa fecha (Feijóo → PP, Óscar Puente → PSOE)
  gobierno     un Gobierno (de España, autonómico o municipal): el partido que lo presidía
  sin_partido  jueces, fiscales, periodistas, sindicatos, asociaciones, empresas, clubes...
  desconocido  se nombra a alguien, pero no se sabe su partido

«miembro» y «gobierno» son deducciones del modelo: la página las separa de «nombrado», que
sale del propio titular. Tabla casos_acusacion; destino = partidos acusados.
"""
import json
import re
import threading
import time
from collections import Counter

from .clasificador import procesar_lotes
from .partidos import ALIAS, PARTIDOS, _normalizar_partido, pedir_json
from .texto import normalizar

VIAS = ["nombrado", "miembro", "gobierno", "sin_partido", "desconocido"]
NINGUNO = "ninguno"
LOTE = 30
MAX_TITULARES = 5

ESQUEMA = {
    "type": "object", "additionalProperties": False, "required": ["r"],
    "properties": {"r": {"type": "array", "items": {
        "type": "object", "additionalProperties": False, "required": ["i", "o", "d"],
        "properties": {
            "i": {"type": "integer"},
            "o": {"type": "array", "items": {
                "type": "object", "additionalProperties": False, "required": ["quien", "partido", "via"],
                "properties": {
                    "quien": {"type": "string"},
                    "partido": {"type": "string", "enum": PARTIDOS + [NINGUNO]},
                    "via": {"type": "string", "enum": VIAS},
                }}},
            "d": {"type": "array", "items": {"type": "string", "enum": PARTIDOS}},
        }}}},
}

PROMPT = """Analizas acusaciones de corrupción en la política española.

Cada caso trae uno o varios titulares (la misma noticia contada por distintos medios) y su fecha.
Responde para cada caso:

o: quién ACUSA de corrupción a otros (lo denuncia, lo critica, pide explicaciones o dimisiones
  por ello). Como mucho 3. Para cada uno:
  - quien: su nombre corto, como sale en el titular («Ayuso», «el PP», «Gobierno de Sánchez», «CCOO»).
  - partido y via:
    - nombrado: el titular presenta al propio partido como el que acusa («el PP pide...», «Vox
      acusa...», «Buruaga (PP): ...»). partido = ese partido.
    - miembro: una persona que sabes CON SEGURIDAD que era dirigente, cargo público, candidato o
      portavoz de un partido EN ESA FECHA (Feijóo, Tellado, Ayuso, Almeida → PP; Óscar Puente,
      Bolaños → PSOE; Abascal → Vox). Ojo con quien cambió de partido.
    - gobierno: un Gobierno (de España, autonómico o municipal) o un ministerio o consejería:
      el partido que lo presidía en esa fecha (Gobierno de España desde junio de 2018 → PSOE),
      salvo que el titular nombre a un ministro de otro partido de la coalición.
    - sin_partido: jueces, fiscales, periodistas, tertulianos, sindicatos, patronal,
      asociaciones (Manos Limpias, Hazte Oír), empresas, clubes, aficionados, ciudadanos.
      partido = «ninguno».
    - desconocido: se nombra a alguien pero no sabes su partido con seguridad. partido = «ninguno».
  No son acusadores: quien se defiende o niega una acusación (es el acusado), quien opina de la
  corrupción en general sin señalar a nadie, quien promete limpieza o reacciona a un caso de su
  propio partido sin acusar a otros. Si nadie acusa a nadie, lista vacía.

d: partidos ACUSADOS: el de las personas, gobiernos o instituciones a los que se acusa de
  corrupción o de taparla («el Gobierno de Sánchez», «el sanchismo» → PSOE). Lista vacía si se
  acusa a alguien sin partido conocido (jueces, empresas, federaciones) o no se sabe.

Puede haber acusaciones dentro de un mismo partido (Ayuso contra la dirección del PP en 2022):
entonces el partido sale en o y en d.

Etiquetas de partido: {partidos}. Junts incluye CiU, Convergència y PDeCAT; Podemos incluye
Unidas Podemos; Otro, cualquier otro partido español.

Devuelve SOLO este JSON, una entrada por caso y en el mismo orden:
{{"r": [{{"i": 1, "o": [{{"quien": "Feijóo", "partido": "PP", "via": "miembro"}}], "d": ["PSOE"]}}]}}

Casos:
{casos}"""


def clasificar_lote(casos, modelo=None):
    """casos: [{"fecha", "titulos"}] -> [{"acusadores": [{quien, partido, via}], "origen", "destino"}]"""
    bloques = []
    for i, c in enumerate(casos, 1):
        lineas = "\n".join(f"- {t[:300]}" for t in c["titulos"])
        bloques.append(f"Caso {i} [{c['fecha']}]:\n{lineas}")
    respuesta = pedir_json(PROMPT.format(partidos=", ".join(PARTIDOS), casos="\n\n".join(bloques)),
                           ESQUEMA, "acusaciones", modelo)
    filas = {int(e["i"]): e for e in respuesta["r"]}
    if len(filas) != len(casos):
        raise ValueError(f"el modelo devolvió {len(filas)} respuestas para {len(casos)} casos")
    salida = []
    for i in range(1, len(casos) + 1):
        acusadores = []
        for a in (filas[i].get("o") or [])[:3]:
            via = a.get("via") if a.get("via") in VIAS else "desconocido"
            partido = _normalizar_partido(a.get("partido")) if a.get("partido") != NINGUNO else None
            if via in ("sin_partido", "desconocido") or not partido:
                partido = None
                via = via if via in ("sin_partido", "desconocido") else "desconocido"
            quien = (a.get("quien") or "").strip()[:80]
            if quien:
                acusadores.append({"quien": quien, "partido": partido, "via": via})
        destino = sorted({_normalizar_partido(p) for p in filas[i].get("d") or []} - {None})
        origen = sorted({a["partido"] for a in acusadores if a["partido"]})
        salida.append({"acusadores": acusadores, "origen": origen, "destino": destino})
    return salida


def pendientes(con):
    """Acusaciones (según casos_ia) sin analizar, o reclasificadas desde que se analizaron."""
    filas = con.execute("""
        SELECT n.historia, n.titulo, i.ultima
        FROM casos_ia i JOIN noticias n USING (historia) LEFT JOIN casos_acusacion a USING (historia)
        WHERE i.es AND i.tipo = 'acusacion' AND n.relevante
          AND (a.historia IS NULL OR a.ultima IS DISTINCT FROM i.ultima)
        ORDER BY i.ultima DESC NULLS LAST, n.historia, n.fecha""").fetchall()
    casos = {}
    for f in filas:
        c = casos.setdefault(f["historia"], {"historia": f["historia"], "fecha": f["ultima"], "titulos": []})
        if f["titulo"] not in c["titulos"] and len(c["titulos"]) < MAX_TITULARES:
            c["titulos"].append(f["titulo"])
    return list(casos.values())


def _guardar(con, lote, resultados, modelo):
    con.execute("""
        INSERT INTO casos_acusacion (historia, acusadores, origen, destino, modelo, ultima)
        SELECT h, a::jsonb, COALESCE(string_to_array(NULLIF(o, ''), '|'), '{}'),
               COALESCE(string_to_array(NULLIF(d, ''), '|'), '{}'), %s, u
        FROM unnest(%s::text[], %s::text[], %s::text[], %s::text[], %s::date[]) AS x(h, a, o, d, u)
        ON CONFLICT (historia) DO UPDATE SET acusadores = EXCLUDED.acusadores, origen = EXCLUDED.origen,
            destino = EXCLUDED.destino, modelo = EXCLUDED.modelo, ultima = EXCLUDED.ultima, clasificado = now()""",
        [modelo, [c["historia"] for c in lote], [json.dumps(r["acusadores"], ensure_ascii=False) for r in resultados],
         ["|".join(r["origen"]) for r in resultados], ["|".join(r["destino"]) for r in resultados],
         [c["fecha"] for c in lote]])


def clasificar_pendientes(con, max_peticiones=None, paralelo=None, log=print):
    return procesar_lotes(con, pendientes(con), clasificar_lote, _guardar, "Acusaciones", LOTE,
                          max_peticiones, paralelo, log)


# --- Consultas para la página /acusaciones/ ------------------------------------------------
# Mismas noticias que el índice (solo GKG, que es el que tiene denominador): cada caso cuenta una
# vez por cada par origen → destino, con la fecha de su primera noticia.
SIN_PARTIDO = "Sin partido"
_cache = {"t": 0.0, "casos": None}
_cerrojo_cache = threading.Lock()
CACHE_SEGUNDOS = 300


# Correcciones de afiliación: errores sistemáticos del modelo con personas concretas (cargos
# recientes que no conoce, o que cambiaron de partido). Se aplican al leer, así que corrigen
# también lo ya clasificado. (nombres normalizados, partido, desde, hasta): el titular puede
# nombrar a la persona con cualquiera de los nombres; fechas ISO, None = sin límite
AFILIACIONES = [
    # Cargos recientes que el modelo no conoce o deja como «desconocido»
    (("ester munoz", "munoz"), "PP", "2023-01-01", None),
    (("borja semper", "semper"), "PP", "2023-01-01", None),
    (("carmen funez", "funez"), "PP", "2023-01-01", None),
    (("perez llorca", "juanfran perez llorca", "llorca"), "PP", "2019-01-01", None),
    (("natalia chueca", "chueca"), "PP", "2019-01-01", None),
    (("raul de la hoz", "de la hoz"), "PP", "2019-01-01", None),
    (("carlos pollan", "pollan"), "Vox", "2019-01-01", None),
    (("gavira", "jose maria figaredo"), "Vox", "2019-01-01", None),
    (("ana ponton", "ponton"), "BNG", "2019-01-01", None),
    (("antonio maillo", "maillo"), "IU", "2024-01-01", None),
    (("sira rego", "rego"), "IU", "2019-01-01", None),
    # Cambios de partido
    (("sergio sayas", "sayas"), "PP", "2023-01-01", None),
    (("ada colau", "colau"), "Sumar", "2023-06-01", None),
    (("jose luis abalos", "abalos"), None, "2024-02-21", None),  # expulsado del PSOE: grupo mixto
]


def _corregir(acusador, fecha):
    """Aplica AFILIACIONES. Un nombre de una palabra («maillo») solo coincide con el nombre
    entero (así «Martínez-Maíllo», del PP, no cae en el de Antonio Maíllo); uno de varias, también
    al final de un nombre más largo"""
    if acusador["via"] not in ("miembro", "desconocido", "sin_partido"):
        return acusador
    q = normalizar(acusador["quien"])
    f = fecha.isoformat()
    for nombres, partido, desde, hasta in AFILIACIONES:
        if any(q == n or (" " in n and q.endswith(" " + n)) for n in nombres) \
                and (not desde or f >= desde) and (not hasta or f <= hasta):
            return {**acusador, "partido": partido, "via": "miembro" if partido else "sin_partido"}
    return acusador


def _cargar(con):
    with _cerrojo_cache:
        if _cache["casos"] is not None and time.time() - _cache["t"] < CACHE_SEGUNDOS:
            return _cache["casos"]
    filas = con.execute("""
        WITH c AS (
            SELECT a.historia, a.acusadores, a.destino
            FROM casos_acusacion a JOIN casos_ia i USING (historia)
            WHERE i.es AND i.tipo = 'acusacion'
        ), n AS (
            SELECT n.id, n.historia, n.fecha, n.medio, n.url, n.titulo
            FROM noticias n JOIN c USING (historia) WHERE n.relevante AND n.fuente = 'gkg'
        )
        SELECT c.historia, c.acusadores, c.destino, p.fecha, p.titulo, p.url, p.medio, k.medios
        FROM c JOIN (SELECT DISTINCT ON (historia) * FROM n ORDER BY historia, fecha, id) p USING (historia)
        JOIN (SELECT historia, COUNT(DISTINCT medio)::int AS medios FROM n GROUP BY 1) k USING (historia)
        ORDER BY p.fecha DESC, c.historia""").fetchall()
    casos = [dict(f) for f in filas]
    for c in casos:
        c["acusadores"] = [_corregir(a, c["fecha"]) for a in c["acusadores"]]
    with _cerrojo_cache:
        _cache.update(t=time.time(), casos=casos)
    return casos


def _origenes(caso, solo_nombrados):
    """Partidos (o «Sin partido») que acusan en el caso; los desconocidos no cuentan"""
    out = set()
    for a in caso["acusadores"]:
        if a["via"] == "desconocido" or (solo_nombrados and a["via"] != "nombrado"):
            continue
        out.add(a["partido"] or SIN_PARTIDO)
    return out


def _filtrar(casos, anio):
    return [c for c in casos if not anio or c["fecha"].year == int(anio)]


# Partidos y sus federaciones o marcas regionales: no son personas
_PARTIDOS_NORM = {normalizar(p) for p in PARTIDOS} | {normalizar(a) for a in ALIAS} | {
    "psc", "pse", "pse ee", "psoe a", "psoe m", "psm", "pspv", "psib", "psdeg", "psn", "psoe de", "ppe", "pp de",
    "mas madrid", "mes", "comuns", "en comu", "barcelona en comu", "cup", "upyd", "teruel existe", "geroa bai",
    "adelante andalucia", "por andalucia", "mas pais", "unidas podemos", "unidos podemos", "ciudadanos", "cs"}


_GENERICOS = ("gobierno", "govern", "junta", "ejecutivo", "partido", "oposicion", "izquierda", "derecha",
              "socios", "desconocido", "cargos", "diputad", "portavoz", "vocal", "dirigentes", "unidas", "unidos")


def _clave_persona(quien):
    """Nombre comparable sin tildes ni artículo («Buruaga (PP)» → «buruaga»), o None si es un
    partido, un Gobierno o algo genérico (se cuentan en la matriz, no entre las personas)"""
    q = normalizar(quien)
    q = re.sub(r"^(el|la|los|las) ", "", q)
    q = re.sub(r" (pp|psoe|vox|podemos|sumar|erc|junts|pnv|cs|bng|cc|upn|iu|bildu)$", "", q)
    if not q or q in _PARTIDOS_NORM or q.split()[0] in _PARTIDOS_NORM \
            or any(q.startswith(n + " ") for n in _PARTIDOS_NORM if " " in n) or q.startswith(_GENERICOS):
        return None
    return q


def _unir_apellidos(personas):
    """«Feijóo» se une a «Alberto Núñez Feijóo» (mismo partido) si es el único nombre completo
    de ese partido que acaba así; con dos («Óscar López», «Patxi López») queda aparte"""
    completos = {}
    for (k, partido) in personas:
        if " " in k:
            completos.setdefault((k.split()[-1], partido), []).append(k)
    unidas = {}
    for (k, partido), v in personas.items():
        candidatos = completos.get((k, partido), []) if " " not in k else []
        destino = (candidatos[0], partido) if len(candidatos) == 1 else (k, partido)
        u = unidas.setdefault(destino, {"formas": Counter(), "casos": set(), "destinos": Counter(), "vias": Counter(), "por_caso": {}})
        u["formas"].update(v["formas"])
        u["vias"].update(v["vias"])
        u["por_caso"].update(v["por_caso"])
    for u in unidas.values():
        u["casos"] = set(u["por_caso"])
        for dest in u["por_caso"].values():
            u["destinos"].update(dest)
    return unidas


def resumen(con, anio=None, solo_nombrados=False):
    todos = _cargar(con)
    casos = _filtrar(todos, anio)
    matriz, emitidas, recibidas, vias = Counter(), Counter(), Counter(), Counter()
    personas = {}
    con_origen = con_destino = con_par = 0
    for c in casos:
        orig = _origenes(c, solo_nombrados)
        dest = set(c["destino"])
        con_origen += bool(orig)
        con_destino += bool(dest)
        con_par += bool(orig and dest)
        emitidas.update(orig)
        recibidas.update(dest)
        matriz.update((o, d) for o in orig for d in dest)
        for a in c["acusadores"]:
            vias[a["via"]] += 1
            if solo_nombrados and a["via"] != "nombrado":
                continue
            k = _clave_persona(a["quien"])
            if not k or a["via"] == "desconocido":
                continue
            p = personas.setdefault((k, a["partido"]), {"formas": Counter(), "vias": Counter(), "por_caso": {}})
            p["formas"][a["quien"]] += 1
            p["vias"][a["via"]] += 1
            p["por_caso"][c["historia"]] = dest
    lista = sorted(({"quien": v["formas"].most_common(1)[0][0], "partido": k[1] or SIN_PARTIDO,
                     "via": v["vias"].most_common(1)[0][0], "casos": len(v["casos"]),
                     "destinos": dict(v["destinos"].most_common(3))}
                    for k, v in _unir_apellidos(personas).items()), key=lambda x: -x["casos"])
    return {
        "anio": anio, "solo_nombrados": solo_nombrados,
        "anios": sorted({c["fecha"].year for c in todos}),
        "casos": len(casos), "con_origen": con_origen, "con_destino": con_destino, "con_par": con_par,
        "vias": dict(vias),
        "matriz": [{"origen": o, "destino": d, "casos": n} for (o, d), n in matriz.most_common()],
        "emitidas": dict(emitidas), "recibidas": dict(recibidas),
        "acusadores": lista[:40],
    }


def serie(con, solo_nombrados=False):
    """Por mes: acusaciones con origen y destino de cada par, y titulares del GKG (para la densidad)"""
    from .indice import _titulares
    titulares = _titulares(con, "mes")
    meses = {}
    for c in _cargar(con):
        m = meses.setdefault(c["fecha"].strftime("%Y-%m"), Counter())
        for o in _origenes(c, solo_nombrados):
            for d in c["destino"]:
                m[f"{o}|{d}"] += 1
    return [{"periodo": p, "titulares": titulares.get(p), "pares": dict(meses[p])} for p in sorted(meses)]


def lista_casos(con, origen=None, destino=None, anio=None, solo_nombrados=False, desde=0, limite=20):
    casos = [c for c in _filtrar(_cargar(con), anio)
             if (not origen or origen in _origenes(c, solo_nombrados)) and (not destino or destino in c["destino"])]
    return {"total": len(casos), "casos": [
        {"fecha": c["fecha"], "titulo": c["titulo"], "url": c["url"], "medio": c["medio"], "medios": c["medios"],
         "acusadores": c["acusadores"], "destino": c["destino"]} for c in casos[desde:desde + limite]]}
