"""Cálculo de la gravedad (1-10) de cada noticia.

Tres puntuadores intercambiables:
  - keywords: reglas locales por palabras clave (sin límites ni coste).
  - gemini:   Google AI Studio (capa gratuita).
  - groq:     Groq (capa gratuita, modelos Llama).

Escala común:
  1-2  sospecha, rumor, acusación política
  3-4  denuncia, querella, investigación periodística o de la fiscalía
  5    imputación/investigado judicial, registros, detenciones
  6-7  procesamiento, apertura de juicio oral, petición de penas
  8-9  condena / sentencia (9 si es firme)
  +1/+2 si hay alto cargo implicado o grandes cantidades (máx. 10)
"""
import json
import re
import time

import requests

from . import config
from .texto import normalizar

# --- Relevancia: el titular/resumen debe tratar de corrupción -------------------------
TERMINOS_CORRUPCION = [
    r"corrupc", r"corrupt", r"malversa", r"cohecho", r"soborn", r"prevarica",
    r"trafico de influencias", r"blanqueo", r"mordida", r"comision(es)? ilegal",
    r"financiacion ilegal", r"caja b", r"desvio de fondos",
    # amaño/amañar sin tildes es "amano"/"amanar": solo como palabra completa, porque
    # "tamaño" y "besamanos" lo contienen
    r"\bamanos?\b", r"\bamana(do|da|dos|das|r|ron|ba)\b",
    # "fraude" a secas es demasiado amplio (fraude electoral, estafas...): solo con dinero público
    r"fraude (en|de|con) (las |los )?(subvencion|ayudas|contrat|fondos|licitacion|la administracion)",
    r"apropiacion indebida", r"bribe", r"bribery", r"embezzl", r"kickback",
    r"money laundering", r"graft", r"influence peddling", r"slush fund",
    r"enchufism", r"nepotism", r"puerta giratoria",
    r"anticorrupcion",
]
# Solo se mira el titular y el arranque del resumen: hay medios que meten el artículo
# entero en el RSS, y una mención de pasada en el párrafo 20 no hace relevante la noticia
MAX_RESUMEN = 300
# Ruido frecuente: "corrupción de menores", deporte, etc.
TERMINOS_RUIDO = [r"corrupcion de menores", r"datos corruptos", r"archivo corrupto"]

# --- Fase procesal (se toma la más alta encontrada) -----------------------------------
FASES = [
    (9, "sentencia firme", [r"sentencia firme", r"condena firme", r"supremo confirma",
                            r"confirma la condena", r"upheld", r"final ruling"]),
    (8, "condena", [r"condena", r"condenad", r"sentencia", r"culpable", r"ingresa en prision",
                    r"convicted", r"sentenced", r"guilty", r"jailed"]),
    (7, "juicio", [r"juicio", r"banquillo", r"fiscal pide", r"pide .* anos", r"pena de",
                   r"trial", r"on trial"]),
    (6, "procesamiento", [r"procesad", r"procesamiento", r"auto de apertura", r"acusacion formal",
                          r"indicted", r"charged"]),
    (5, "imputación", [r"imput", r"investigad", r"detenid", r"registr", r"arrest", r"uco\b",
                       r"citad[oa] a declarar", r"declara ante el juez", r"prision provisional",
                       r"suspect", r"raid"]),
    (3, "denuncia / investigación", [r"denuncia", r"querella", r"investiga", r"fiscalia",
                                      r"anticorrupcion", r"probe", r"investigat", r"complaint"]),
    (2, "sospecha", [r"presunt", r"sospech", r"acusa", r"polemica", r"alleged", r"accus"]),
]

ALTO_CARGO = [r"ministr", r"presidente", r"president", r"exministr", r"expresidente",
              r"secretario de estado", r"consejer", r"alcald", r"diputad", r"senador",
              r"tesorer", r"gerente del partido", r"rey\b", r"casa real", r"infanta",
              r"fiscal general", r"minister", r"mayor\b", r"\bpp\b",
              r"psoe", r"vox\b", r"podemos", r"sumar\b", r"junts", r"partido"]
GRANDES_CANTIDADES = [r"millones", r"million", r"\d+ ?m ?(euros|eur)", r"miles de millones"]


def _encuentra(patrones, texto):
    return any(re.search(p, texto) for p in patrones)


def puntuar_keywords(titulo: str, resumen: str = "") -> dict:
    t = normalizar(f"{titulo} {(resumen or '')[:MAX_RESUMEN]}")
    if _encuentra(TERMINOS_RUIDO, t) or not _encuentra(TERMINOS_CORRUPCION, t):
        return {"relevante": False, "gravedad": None, "fase": None, "motivo": "sin términos de corrupción"}

    base, fase = 1, "mención"
    for nivel, nombre, patrones in FASES:
        if _encuentra(patrones, t):
            base, fase = nivel, nombre
            break

    extras, motivos = 0, []
    if _encuentra(ALTO_CARGO, t):
        extras += 1
        motivos.append("alto cargo / partido")
    if _encuentra(GRANDES_CANTIDADES, t):
        extras += 1
        motivos.append("grandes cantidades")

    gravedad = max(1, min(10, base + extras))
    return {"relevante": True, "gravedad": gravedad, "fase": fase,
            "motivo": ", ".join([fase] + motivos)}


# --- LLM -------------------------------------------------------------------------------
PROMPT = """Eres un analista que clasifica noticias sobre corrupción en España.
Devuelve SOLO un JSON con estas claves:
  "relevante": true si la noticia trata de un caso de corrupción en España (malversación,
               cohecho, soborno, prevaricación, tráfico de influencias, financiación ilegal,
               blanqueo ligado a cargos públicos...). false en otro caso.
  "gravedad": entero 1-10 (null si no es relevante), según esta escala:
      1-2 sospecha, rumor o acusación política
      3-4 denuncia, querella o investigación de la fiscalía/periodística
      5   imputación judicial, registros o detenciones
      6-7 procesamiento, juicio oral o petición de penas
      8   condena no firme
      9   sentencia firme
      Suma 1 si hay un alto cargo implicado (ministro, presidente autonómico, tesorero de
      partido, Casa Real...) y 1 si hay más de un millón de euros. Máximo 10.
  "fase": una de "sospecha", "denuncia / investigación", "imputación", "procesamiento",
          "juicio", "condena", "sentencia firme".
  "motivo": frase breve que justifique la puntuación.

Titular: {titulo}
Resumen: {resumen}"""


def _parsear_json(texto):
    m = re.search(r"\{.*\}", texto, re.S)
    datos = json.loads(m.group(0) if m else texto)
    g = datos.get("gravedad")
    return {
        "relevante": bool(datos.get("relevante")),
        "gravedad": max(1, min(10, float(g))) if g is not None and datos.get("relevante") else None,
        "fase": datos.get("fase"),
        "motivo": (datos.get("motivo") or "")[:300],
    }


def puntuar_gemini(titulo, resumen=""):
    clave = config.get("GEMINI_API_KEY")
    modelo = config.get("GEMINI_MODEL", "gemini-2.5-flash")
    r = requests.post(
        f"https://generativelanguage.googleapis.com/v1beta/models/{modelo}:generateContent",
        params={"key": clave},
        json={
            "contents": [{"parts": [{"text": PROMPT.format(titulo=titulo, resumen=resumen or "-")}]}],
            "generationConfig": {"responseMimeType": "application/json", "temperature": 0},
        },
        timeout=60,
    )
    r.raise_for_status()
    return _parsear_json(r.json()["candidates"][0]["content"]["parts"][0]["text"])


def puntuar_groq(titulo, resumen=""):
    clave = config.get("GROQ_API_KEY")
    modelo = config.get("GROQ_MODEL", "llama-3.3-70b-versatile")
    r = requests.post(
        "https://api.groq.com/openai/v1/chat/completions",
        headers={"Authorization": f"Bearer {clave}"},
        json={
            "model": modelo,
            "temperature": 0,
            "response_format": {"type": "json_object"},
            "messages": [{"role": "user", "content": PROMPT.format(titulo=titulo, resumen=resumen or "-")}],
        },
        timeout=60,
    )
    r.raise_for_status()
    return _parsear_json(r.json()["choices"][0]["message"]["content"])


PUNTUADORES = {"keywords": puntuar_keywords, "gemini": puntuar_gemini, "groq": puntuar_groq}


def puntuar_pendientes(con, puntuador=None, limite=None, repuntuar=False, fuente=None, log=print):
    """Puntúa las noticias aún sin puntuar (o todas con repuntuar=True)."""
    nombre = puntuador or config.get("SCORER", "keywords")
    funcion = PUNTUADORES[nombre]
    es_llm = nombre != "keywords"
    pausa = float(config.get("LLM_PAUSA", 4))

    condiciones, args = [], []
    if not repuntuar:
        condiciones.append("relevante IS NULL")
    elif es_llm:
        # Con LLM solo merece la pena repuntuar lo que el filtro local considera relevante
        condiciones.append("relevante")
    if fuente:
        condiciones.append("fuente = %s")
        args.append(fuente)
    sql = "SELECT id, titulo, resumen FROM noticias"
    if condiciones:
        sql += " WHERE " + " AND ".join(condiciones)
    sql += " ORDER BY fecha DESC"
    if limite:
        sql += " LIMIT %s"
        args.append(int(limite))
    filas = con.execute(sql, args).fetchall()

    hechas = 0
    for fila in filas:
        previo = puntuar_keywords(fila["titulo"], fila["resumen"])
        res, usado = previo, "keywords"
        # Con LLM solo se envían las que pasan el filtro local: no gastar peticiones en ruido
        if es_llm and previo["relevante"]:
            try:
                res, usado = funcion(fila["titulo"], fila["resumen"]), nombre
            except Exception as e:  # límite de peticiones, JSON inválido...
                log(f"  ! error {nombre} en #{fila['id']}: {e}; uso keywords")
            time.sleep(pausa)
        con.execute(
            "UPDATE noticias SET relevante=%s, gravedad=%s, fase=%s, motivo=%s, puntuador=%s WHERE id=%s",
            (bool(res["relevante"]), res["gravedad"], res["fase"], res["motivo"], usado, fila["id"]),
        )
        hechas += 1
        if hechas % 200 == 0:
            log(f"  {hechas}/{len(filas)} puntuadas")
    return hechas
