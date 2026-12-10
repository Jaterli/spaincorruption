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
# Siempre como palabra (\b): «caja b» sin límite colaba «Unicaja busca...», y los términos
# en inglés («bribe», «graft») solo traían pueblos (Bribes, Membribe) y apellidos (Grafton).
# «corrup» va sin límite inicial para incluir «anticorrupción» y el catalán «anticorrupció».
TERMINOS_CORRUPCION = [
    r"corrup", r"\bmalvers", r"\bcohech", r"\bsoborn", r"\bprevaric",
    r"\btrafico de influencias", r"\bfinanciacion ilegal", r"\bcaja b\b", r"\bdesvio de fondos",
    # amaño/amañar sin tildes es "amano"/"amanar": solo como palabra completa, porque
    # "tamaño" y "besamanos" lo contienen
    r"\bamanos?\b", r"\bamana(do|da|dos|das|r|ron|ba)\b",
    # "fraude" a secas es demasiado amplio (fraude electoral, estafas...): solo con dinero público
    r"\bfraude (en|de|con) (las |los )?(subvencion|ayudas|contrat|fondos|licitacion|la administracion)",
    r"\benchufism", r"\bmordidas?\b",
]
# Ambiguos: solo cuentan si el titular tiene además contexto público. Sin él, el blanqueo
# suele ser de narcotráfico, el nepotismo de la prensa rosa y las comisiones ilegales de
# inmobiliarias a inquilinos. «blanqueo» sin límite inicial para incluir «antiblanqueo»
TERMINOS_AMBIGUOS = [
    # El sustantivo casi siempre es dinero; el verbo, a menudo figurado («blanquear a Sánchez»):
    # el verbo solo con dinero detrás
    r"blanqueos?\b", r"\bblanque\w* (de )?(el |los |las |su |sus )?(dinero|capital|fondos|millones|euros|beneficios|ganancias)",
    r"\bapropiacion indebida", r"\bnepotism",
    r"\bpuertas? giratorias?", r"\bcomision(es)? ilegal",
]
CONTEXTO_PUBLICO = [
    r"\bministr", r"\bexministr", r"\bpresident", r"\bexpresident", r"\bsecretario de estado", r"\bconsejer",
    r"\bconseller", r"\balcald", r"\bexalcald", r"\bconcejal", r"\bedil", r"\bdiputad", r"\bsenador", r"\btesorer",
    r"\bayuntamiento", r"\bajuntament", r"\bconcello", r"\bjunta de\b", r"\bgobierno", r"\bgovern\b", r"\bxunta\b",
    r"\bgeneralitat", r"\bdiputacion", r"\bministerio", r"\bconsejeria", r"\badministracion", r"\bfuncionari",
    r"\bcargos? public", r"\bcontrat\w* public", r"\badjudica", r"\bsubvencion", r"\bdinero public", r"\bfondos public",
    r"\buco\b", r"\budef\b", r"\bguardia civil", r"\bpolicias?\b", r"\bcasa real", r"\brey emerito",
    r"\bpp\b", r"\bpsoe\b", r"\bvox\b", r"\bpodemos\b", r"\bsumar\b", r"\bjunts\b", r"\berc\b", r"\bpnv\b", r"\bbildu\b",
    r"\bciudadanos\b", r"\bpartido popular", r"\bsocialista", r"\bcdc\b", r"\bciu\b", r"\bconvergencia", r"\bpdecat",
    r"\bbng\b", r"\bupn\b", r"\bcompromis", r"\biu\b",
    r"\bgurtel", r"\bkitchen\b", r"\bpunica", r"\blezo\b", r"\bbarcenas", r"\bkoldo", r"\babalos", r"\bcerdan",
    r"\bere\b", r"\beres\b", r"\bpujol", r"\bnoos\b", r"\burdangarin", r"\bzaplana", r"\brato\b", r"\bmascarillas",
    r"\bmediador\b", r"\bplus ultra", r"\bbegona gomez", r"\bmontoro",
]
# Solo se mira el titular y el arranque del resumen: hay medios que meten el artículo
# entero en el RSS, y una mención de pasada en el párrafo 20 no hace relevante la noticia
MAX_RESUMEN = 300
# Ruido frecuente aunque contenga los términos anteriores
TERMINOS_RUIDO = [
    r"\bcorrupcion de menores", r"\bdatos corruptos", r"\barchivos? corruptos?",
    # «Blanquear» en sentido figurado (a un partido, una ideología, una imagen): no es dinero
    r"\bblanque\w* (a |al |el |la |los |las |del |de la |de los )?(fascis|franquis|ultraderecha|extrema derecha|bildu|eta\b|terroris|machis|racis|imagen|discurso|odio|agresor)",
    r"\boperacion blanqueo", r"\bblanqueo dental", r"\bblanqueamiento",
    # Comisiones que cobran inmobiliarias o bancos a particulares
    r"\binquilin", r"\bcomisiones? bancari",
    # Mordeduras
    r"\bmordida (de|por) (un |una )?(perro|serpiente|tiburon|arana|garrapata|gato|caballo|vibora|medusa)",
]

# --- Noticias de otros países -----------------------------------------------------------
# Los medios españoles publican mucha corrupción ajena (Argentina, Israel, Francia...). Un
# titular que nombra otro país o a sus políticos se descarta, salvo que nombre también algo
# español (país, partido, institución, comunidad, ciudad, empresa, caso conocido)
EXTRANJERO = [
    # Países y gentilicios (Latinoamérica: la mayor fuente de noticias ajenas en la prensa española)
    r"\bargentin", r"\bmexic", r"\bperu\b", r"\bperuan", r"\bchile", r"\bcolombi", r"\bvenezol",
    r"\bvenezuela", r"\becuador", r"\bbolivi", r"\bbrasil", r"\buruguay", r"\bparaguay", r"\bcuba\b",
    r"\bcuban", r"\bguatemal", r"\bhondur", r"\bsalvador(en|an)", r"\bel salvador\b", r"\bnicaragu",
    r"\bpanam", r"\bcosta ric", r"\bdominican", r"\bpuerto ric",
    r"\bportugal", r"\bportugues", r"\bfran(cia|ca)\b", r"\bfrances(a|es)?\b", r"\bitalia", r"\balemania",
    r"\baleman(a|es|as)?\b", r"\breino unido\b", r"\bbritanic", r"\bestados unidos\b", r"\beeuu\b",
    r"\bee uu\b", r"\bnorteamerican", r"\brusia", r"\bruso(s)?\b", r"\bucrania", r"\bchina\b", r"\bchino(s)?\b",
    r"\bisrael", r"\bmarruec", r"\bargelia", r"\bsudafric", r"\bnigeria", r"\bfilipin", r"\bindia\b",
    r"\bpakistan", r"\bturqu", r"\bgrecia", r"\bgrieg", r"\bbulgari", r"\brumani", r"\bpolonia",
    r"\bhungri", r"\bmalta\b", r"\bandorra", r"\bguinea ecuatorial", r"\bnueva york",
    r"\bbelgica", r"\bholand", r"\bpaises bajos", r"\bsuiz", r"\baustria", r"\bcatar\b", r"\bqatar",
    r"\barabia saudi", r"\biran\b", r"\bjapon", r"\bcorea", r"\bvietnam", r"\bindonesia", r"\bmalasia",
    r"\bangola", r"\bkenia", r"\bsenegal", r"\begipto", r"\btunez",
    # Personajes que solo aparecen en noticias de su país
    r"\btrump\b", r"\bbiden\b", r"\bputin\b", r"\bzelenski", r"\bnetanyahu", r"\bbolsonaro", r"\blula\b",
    r"\bmilei\b", r"\bkirchner", r"\bmaduro\b", r"\bboluarte", r"\bfujimori", r"\bbukele", r"\bamlo\b",
    r"\bsheinbaum", r"\blopez obrador", r"\bsarkozy", r"\ble pen\b", r"\bberlusconi", r"\bxi jinping",
    r"\bevo morales", r"\bcristina fernandez", r"\bpedro castillo", r"\bdina boluarte", r"\bnoboa\b",
    r"\bgustavo petro", r"\bpetro\b", r"\bodebrecht",
    # Instituciones con nombre propio de otros países
    r"\bcorte suprema\b", r"\bsuprema corte\b", r"\bcongreso de (peru|colombia|chile|mexico|guatemala)",
    r"\bfbi\b", r"\bcasa blanca\b", r"\bkremlin", r"\bdepartamento de justicia\b",
]
# Si el titular menciona España, una institución o un partido españoles, se queda
ESPANA = [
    r"\bespan", r"\bpp\b", r"\bpsoe\b", r"\bvox\b", r"\bpodemos\b", r"\bsumar\b", r"\bjunts\b", r"\berc\b",
    r"\bpnv\b", r"\bbildu\b", r"\bciudadanos\b", r"\bgeneralitat", r"\bxunta\b", r"\bjunta de ",
    r"\bayuntamiento", r"\bajuntament", r"\bconcello", r"\bdiputacio", r"\bcabildo", r"\bconsell\b",
    r"\baudiencia nacional", r"\baudiencia provincial", r"\btsj",
    r"\bguardia civil", r"\buco\b", r"\bpolicia nacional", r"\bmossos", r"\bertzaintza",
    r"\bfiscalia anticorrupcion", r"\bmoncloa", r"\bcongreso de los diputados",
    r"\bcasa real", r"\brey emerito", r"\bjuan carlos", r"\burdangarin", r"\binfanta",
    r"\bkoldo", r"\bayuso\b", r"\bfeijoo", r"\bpuigdemont", r"\bsalvador illa", r"\bmoreno bonilla",
    r"\bmonarquia", r"\bborbon",
    # Empresas españolas (sobornos en el extranjero: siguen siendo corrupción española)
    r"\bohl\b", r"\bacs\b", r"\biberdrola", r"\brepsol", r"\bbbva\b", r"\bbanco santander", r"\btelefonica",
    r"\bindra\b", r"\bisolux", r"\bdefex", r"\bmercasa", r"\bisabel ii\b", r"\bcanal de isabel", r"\bsacyr",
    r"\bferrovial", r"\bfcc\b", r"\bnaturgy", r"\bendesa", r"\bplus ultra", r"\bair europa", r"\babalos", r"\bcerdan", r"\bbegona gomez", r"\bpedro sanchez", r"\bpeinado\b",
    r"\bandaluc", r"\bcatalu", r"\bcatalan", r"\bvalencia", r"\bmadrid", r"\bgalicia", r"\bgalleg",
    r"\bbalear", r"\bmallorca", r"\bibiza", r"\bcanari", r"\btenerife", r"\bmurcia", r"\baragon",
    r"\bnavarr", r"\beuskadi", r"\bpais vasco", r"\bvasc", r"\basturi", r"\bcantabr", r"\bextremadur",
    r"\bcastilla", r"\brioja", r"\bceuta", r"\bmelilla", r"\bbarcelona", r"\bsevilla", r"\bmalaga",
    r"\bbilbao", r"\bzaragoza", r"\balicante", r"\bmarbella", r"\bgranada", r"\bcordoba", r"\bvigo",
    r"\bcadiz", r"\bhuelva", r"\balmeria", r"\bjaen\b", r"(?<!alejandro )\btoledo", r"\bvalladolid", r"\bleon\b",
    r"\bsalamanca", r"\bburgos", r"\bgirona", r"\btarragona", r"\blleida", r"\bcastello", r"\bbenidorm",
    r"\bsantander", r"\boviedo", r"\bgijon", r"\bpamplona", r"\blogrono", r"\bbadajoz", r"\bcaceres",
    r"\bcoruna", r"\bpontevedra", r"\blugo\b", r"\bourense", r"\bdonostia", r"\bsan sebastian", r"\bvitoria",
    r"\blas palmas", r"\bpalma\b", r"\bestepona", r"\balcala", r"\bmostoles", r"\bfuenlabrada", r"\bleganes",
    r"\bgurtel", r"\bpunica", r"\blezo\b", r"\bnoos\b", r"\bere\b", r"\beres\b", r"\bmascarillas",
    r"\bpujol", r"\brato\b", r"\bbarcenas", r"\bzaplana", r"\bcamps\b", r"\bgrinan", r"\bchaves\b",
]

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
    if _encuentra(TERMINOS_RUIDO, t) or not (
            _encuentra(TERMINOS_CORRUPCION, t)
            or (_encuentra(TERMINOS_AMBIGUOS, t) and _encuentra(CONTEXTO_PUBLICO, t))):
        return {"relevante": False, "gravedad": None, "fase": None, "motivo": "sin términos de corrupción"}
    if _encuentra(EXTRANJERO, t) and not _encuentra(ESPANA, t):
        return {"relevante": False, "gravedad": None, "fase": None, "motivo": "noticia de otro país"}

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
    modelo = config.get("GEMINI_MODEL", "gemini-3.5-flash")
    r = requests.post(
        f"https://generativelanguage.googleapis.com/v1beta/models/{modelo}:generateContent",
        headers={"x-goog-api-key": clave},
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
