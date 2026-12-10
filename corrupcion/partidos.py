"""Partido implicado en cada caso de corrupción, clasificado por IA (PARTIDOS_MODELO).

Que un titular nombre a un partido no lo implica: en «El PP acusa al Gobierno de
corrupción» el PP es quien acusa. Por eso no se usan palabras clave: un modelo lee cada
titular y dice qué partido aparece como implicado (el de las personas o instituciones
sospechosas, investigadas o condenadas). Se clasifica cada caso (titulares agrupados),
no cada noticia, y 50 titulares por petición.

Solo van al modelo los casos con un cargo público, un partido o un caso conocido en el
titular; el resto se guarda sin partido sin preguntar («Detenido un empresario por
blanqueo» no permite atribuir nada).

Tabla casos_partido: historia -> partidos implicados ({} = ninguno identificable).
"""
import json
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

import requests

from . import config
from .puntuacion import ALTO_CARGO, ESPANA, _encuentra
from .texto import normalizar

PARTIDOS = ["PP", "PSOE", "Vox", "Podemos", "Sumar", "IU", "Cs", "ERC", "Junts", "PNV",
            "Bildu", "BNG", "CC", "Compromís", "UPN", "Otro"]
ALIAS = {"unidas podemos": "Podemos", "unidos podemos": "Podemos", "ciudadanos": "Cs",
         "ciu": "Junts", "convergencia": "Junts", "convergència": "Junts", "pdecat": "Junts",
         "eh bildu": "Bildu", "coalicion canaria": "CC", "coalición canaria": "CC",
         "compromis": "Compromís", "izquierda unida": "IU", "partido popular": "PP"}
LOTE = 50

PROMPT = """Clasifica titulares de la prensa española sobre corrupción.

Para cada titular, indica qué partidos políticos españoles aparecen como IMPLICADOS: el
partido de las personas o instituciones sospechosas, investigadas, acusadas o condenadas,
o el partido que se financió ilegalmente.

Reglas:
- NO cuentes al partido que denuncia, acusa, critica, pide dimisiones o se querella.
- Un cargo (ministro, alcalde, consejero...) cuenta para su partido solo si lo sabes con
  seguridad para la fecha indicada. Casos conocidos también (Gürtel o Kitchen: PP; Koldo o
  ERE: PSOE; 3 %: Junts). Si «el Gobierno» está implicado, usa el partido que gobernaba.
- Si no se puede saber con seguridad, devuelve una lista vacía. Mejor vacía que dudosa.
- Etiquetas permitidas: {partidos}. Junts incluye CiU, Convergència y PDeCAT; Podemos
  incluye Unidas Podemos; Otro, cualquier otro partido español.

Devuelve SOLO este JSON, con una entrada por titular y en el mismo orden:
{{"r": [{{"i": 1, "p": ["PP"]}}, {{"i": 2, "p": []}}]}}

Titulares:
{titulares}"""


class CuotaAgotada(RuntimeError):
    """Gemini responde 429: se ha acabado la cuota (por minuto o del día)."""


def es_candidato(titulo: str) -> bool:
    t = normalizar(titulo)
    return _encuentra(ALTO_CARGO, t) or _encuentra(ESPANA[1:11], t) or _encuentra(_CASOS, t)


# Casos y personas que el modelo sabe atribuir aunque el titular no nombre al partido
_CASOS = [r"\bgurtel", r"\bkitchen\b", r"\bpunica", r"\blezo\b", r"\bbarcenas", r"\bkoldo",
          r"\babalos", r"\bcerdan", r"\bere\b", r"\beres\b", r"\bpujol", r"\b3 ?%", r"\bnoos\b",
          r"\burdangarin", r"\bzaplana", r"\bcamps\b", r"\bgrinan", r"\bchaves\b", r"\brato\b",
          r"\bmonedero", r"\bneurona", r"\bborras\b", r"\bmascarillas", r"\bhidrocarburos",
          r"\bmedina\b", r"\bluceno", r"\btito berni", r"\bmediador", r"\bpalau\b", r"\bbegona gomez"]


def _normalizar_partido(p: str):
    p = (p or "").strip()
    for nombre in PARTIDOS:
        if p.lower() == nombre.lower():
            return nombre
    return ALIAS.get(p.lower(), "Otro" if p else None)


# Esquema de la respuesta, para los modelos que lo admiten (API compatible con OpenAI)
ESQUEMA = {
    "type": "object", "additionalProperties": False, "required": ["r"],
    "properties": {"r": {"type": "array", "items": {
        "type": "object", "additionalProperties": False, "required": ["i", "p"],
        "properties": {"i": {"type": "integer"},
                       "p": {"type": "array", "items": {"type": "string", "enum": PARTIDOS}}}}}},
}
COMPATIBLES_OPENAI = {
    # Inferencia serverless de DigitalOcean (Model Access Key)
    "do": ("https://inference.do-ai.run/v1/chat/completions", "DO_MODEL_ACCESS_KEY"),
    "groq": ("https://api.groq.com/openai/v1/chat/completions", "GROQ_API_KEY"),
}


def modelo_configurado() -> str:
    """PARTIDOS_MODELO, p. ej. "do:glm-5.3-flash@medium" o "gemini:gemini-3.5-flash" (tras la @, el
    esfuerzo de razonamiento). Sin ella, el Gemini de GEMINI_MODEL."""
    return config.get("PARTIDOS_MODELO") or "gemini:" + config.get("GEMINI_MODEL", "gemini-3.5-flash")


def disponible() -> bool:
    proveedor = modelo_configurado().partition(":")[0]
    clave = "GEMINI_API_KEY" if proveedor == "gemini" else COMPATIBLES_OPENAI.get(proveedor, (None, ""))[1]
    return bool(config.get(clave))


def _gemini(modelo, texto):
    clave = config.get("GEMINI_API_KEY")
    if not clave:
        raise RuntimeError("Falta GEMINI_API_KEY en .env")
    r = requests.post(f"https://generativelanguage.googleapis.com/v1beta/models/{modelo}:generateContent",
                      headers={"x-goog-api-key": clave}, timeout=180, json={
                          "contents": [{"parts": [{"text": texto}]}],
                          "generationConfig": {"responseMimeType": "application/json", "temperature": 0}})
    if r.status_code == 429:
        raise CuotaAgotada(r.text[:300])
    r.raise_for_status()
    partes = r.json()["candidates"][0]["content"]["parts"]
    return "".join(p.get("text", "") for p in partes if not p.get("thought"))


def _compatible_openai(proveedor, modelo, texto, esquema, nombre):
    url, variable = COMPATIBLES_OPENAI[proveedor]
    clave = config.get(variable)
    if not clave:
        raise RuntimeError(f"Falta {variable} en .env")
    modelo, _, esfuerzo = modelo.partition("@")
    r = requests.post(url, headers={"Authorization": f"Bearer {clave}"}, timeout=600, json={
        "model": modelo,
        # Los modelos que razonan (GLM) gastan buena parte en pensar antes de responder
        "max_tokens": 16000,
        **({"reasoning_effort": esfuerzo} if esfuerzo else {}),
        "messages": [{"role": "user", "content": texto}],
        "response_format": {"type": "json_schema",
                            "json_schema": {"name": nombre, "strict": True, "schema": esquema}},
    })
    if r.status_code == 429:
        raise CuotaAgotada(r.text[:300])
    r.raise_for_status()
    eleccion = r.json()["choices"][0]
    if eleccion.get("finish_reason") != "stop":
        raise ValueError(f"respuesta incompleta (finish_reason={eleccion.get('finish_reason')})")
    return eleccion["message"]["content"]


def pedir_json(texto, esquema, nombre, modelo=None) -> dict:
    """Pide al modelo configurado (PARTIDOS_MODELO) una respuesta JSON con ese esquema"""
    proveedor, _, modelo = (modelo or modelo_configurado()).partition(":")
    if proveedor == "gemini":
        bruto = _gemini(modelo, texto)
    elif proveedor in COMPATIBLES_OPENAI:
        bruto = _compatible_openai(proveedor, modelo, texto, esquema, nombre)
    else:
        raise ValueError(f"proveedor desconocido en PARTIDOS_MODELO: {proveedor!r}")
    m = re.search(r"\{.*\}", bruto, re.S)
    if not m:
        raise ValueError("la respuesta no contiene JSON")
    return json.loads(m.group(0))


def clasificar_lote(titulos, modelo=None):
    """[(fecha, titular), ...] -> [[partidos], ...] en el mismo orden."""
    lineas = "\n".join(f"{i}. [{f}] {t}" for i, (f, t) in enumerate(titulos, 1))
    texto = PROMPT.format(partidos=", ".join(PARTIDOS), titulares=lineas)
    respuesta = {int(e["i"]): e.get("p") or [] for e in pedir_json(texto, ESQUEMA, "partidos", modelo)["r"]}
    if len(respuesta) != len(titulos):
        raise ValueError(f"el modelo devolvió {len(respuesta)} respuestas para {len(titulos)} titulares")
    salida = []
    for i in range(1, len(titulos) + 1):
        partidos = {_normalizar_partido(p) for p in respuesta.get(i, [])} - {None}
        salida.append(sorted(partidos))
    return salida


def _guardar(con, historias, partidos, modelo):
    con.execute(
        """INSERT INTO casos_partido (historia, partidos, modelo)
           SELECT h, COALESCE(string_to_array(NULLIF(p, ''), '|'), '{}'), %s
           FROM unnest(%s::text[], %s::text[]) AS x(h, p)
           ON CONFLICT (historia) DO UPDATE SET partidos = EXCLUDED.partidos,
               modelo = EXCLUDED.modelo, clasificado = now()""",
        [modelo, historias, ["|".join(p) for p in partidos]],
    )


def pendientes(con, limite=None):
    """Casos aún sin clasificar: su titular más grave (y, a igualdad, el primero)."""
    sql = """SELECT DISTINCT ON (n.historia) n.historia, n.titulo, n.fecha
             FROM noticias n LEFT JOIN casos_partido c USING (historia)
             WHERE n.relevante AND c.historia IS NULL
             ORDER BY n.historia, n.gravedad DESC, n.fecha, n.id"""
    filas = con.execute(sql).fetchall()
    filas.sort(key=lambda f: f["fecha"], reverse=True)  # lo reciente primero
    return filas[:limite] if limite else filas


def _con_reintentos(lote, log, intentos=4):
    """El modelo se satura a ratos (503, respuestas de minutos): reintentar con espera creciente."""
    for intento in range(intentos):
        try:
            return clasificar_lote([(str(f["fecha"]), f["titulo"]) for f in lote])
        except CuotaAgotada:
            raise
        except (requests.Timeout, requests.ConnectionError, requests.HTTPError) as e:
            transitorio = not isinstance(e, requests.HTTPError) or e.response.status_code >= 500
            if not transitorio or intento == intentos - 1:
                raise
            espera = 20 * 2 ** intento
            log(f"  partidos: {type(e).__name__}, reintento en {espera} s")
            time.sleep(espera)


def _por_mitades(lote, log):
    """Si el modelo se salta un titular o agota los tokens razonando, el lote se parte en dos:
    con menos titulares ambas cosas son mucho menos probables."""
    try:
        return _con_reintentos(lote, log)
    except ValueError as e:
        if len(lote) < 10:
            raise
        log(f"  partidos: {e}; se reintenta en dos mitades")
        mitad = len(lote) // 2
        return _por_mitades(lote[:mitad], log) + _por_mitades(lote[mitad:], log)


def clasificar_pendientes(con, max_peticiones=None, log=print, paralelo=None):
    """Clasifica los casos pendientes, `paralelo` lotes a la vez (PARTIDOS_PARALELO). Se para
    (sin perder lo hecho) al agotar la cuota. Lo que falle queda pendiente para la próxima vez."""
    filas = pendientes(con)
    if not filas:
        return 0
    # Sin cargo, partido ni caso conocido en el titular: ninguno identificable, sin preguntar
    sin = [f for f in filas if not es_candidato(f["titulo"])]
    if sin:
        _guardar(con, [f["historia"] for f in sin], [[] for _ in sin], "sin-cargo")
    filas = [f for f in filas if es_candidato(f["titulo"])]
    lotes = [filas[k:k + LOTE] for k in range(0, len(filas), LOTE)]
    if max_peticiones is not None:
        lotes = lotes[:max_peticiones]
    paralelo = max(1, int(paralelo or config.get("PARTIDOS_PARALELO", 1)))
    pausa = float(config.get("LLM_PAUSA", 4)) if paralelo == 1 else 0
    modelo = modelo_configurado()
    hechas, peticiones, parar = 0, 0, threading.Event()

    def trabajo(lote):
        if parar.is_set():
            return lote, None
        resultado = _por_mitades(lote, log)
        time.sleep(pausa)
        return lote, resultado

    # Las peticiones van en hilos; las escrituras, en este (la conexión no se comparte)
    with ThreadPoolExecutor(max_workers=paralelo) as ex:
        for futuro in as_completed([ex.submit(trabajo, lote) for lote in lotes]):
            peticiones += 1
            try:
                lote, partidos = futuro.result()
            except CuotaAgotada as e:
                if not parar.is_set():
                    log(f"Partidos: cuota de {modelo} agotada; se sigue en la próxima ejecución ({e})")
                parar.set()
                continue
            except Exception as e:  # JSON inválido, respuesta incompleta, red...
                log(f"Partidos: lote fallido ({e}); queda pendiente")
                continue
            if partidos is None:
                continue
            _guardar(con, [f["historia"] for f in lote], partidos, modelo)
            hechas += len(lote)
            if peticiones % 10 == 0:
                log(f"  partidos: {hechas}/{len(filas)} casos clasificados")
    log(f"Partidos: {hechas} casos clasificados con {modelo}, {len(sin)} sin cargo ni partido, "
        f"{len(filas) - hechas} pendientes")
    return hechas
