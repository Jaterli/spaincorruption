"""Partido implicado en cada caso de corrupción, clasificado por IA (Gemini).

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
import time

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


def clasificar_lote(titulos):
    """[(fecha, titular), ...] -> [[partidos], ...] en el mismo orden."""
    clave = config.get("GEMINI_API_KEY")
    if not clave:
        raise RuntimeError("Falta GEMINI_API_KEY en .env")
    modelo = config.get("GEMINI_MODEL", "gemini-3.5-flash")
    lineas = "\n".join(f"{i}. [{f}] {t}" for i, (f, t) in enumerate(titulos, 1))
    cuerpo = {
        "contents": [{"parts": [{"text": PROMPT.format(partidos=", ".join(PARTIDOS), titulares=lineas)}]}],
        "generationConfig": {"responseMimeType": "application/json", "temperature": 0},
    }
    r = requests.post(f"https://generativelanguage.googleapis.com/v1beta/models/{modelo}:generateContent",
                      headers={"x-goog-api-key": clave}, json=cuerpo, timeout=180)
    if r.status_code == 429:
        raise CuotaAgotada(r.text[:300])
    r.raise_for_status()
    texto = r.json()["candidates"][0]["content"]["parts"][0]["text"]
    texto = re.sub(r"^```(json)?|```$", "", texto.strip()).strip()
    respuesta = {e["i"]: e.get("p") or [] for e in json.loads(texto)["r"]}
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


def clasificar_pendientes(con, max_peticiones=None, log=print):
    """Clasifica los casos pendientes. Se para (sin perder lo hecho) al agotar la cuota."""
    filas = pendientes(con)
    if not filas:
        return 0
    # Sin cargo, partido ni caso conocido en el titular: ninguno identificable, sin preguntar
    sin = [f for f in filas if not es_candidato(f["titulo"])]
    if sin:
        _guardar(con, [f["historia"] for f in sin], [[] for _ in sin], "sin-cargo")
    filas = [f for f in filas if es_candidato(f["titulo"])]
    pausa = float(config.get("LLM_PAUSA", 4))
    modelo = config.get("GEMINI_MODEL", "gemini-3.5-flash")
    hechas, peticiones = 0, 0
    for k in range(0, len(filas), LOTE):
        if max_peticiones is not None and peticiones >= max_peticiones:
            break
        lote = filas[k:k + LOTE]
        try:
            partidos = _con_reintentos(lote, log)
        except CuotaAgotada as e:
            log(f"Partidos: cuota de Gemini agotada tras {peticiones} peticiones; se sigue en la próxima ejecución ({e})")
            break
        except Exception as e:  # JSON inválido, respuesta incompleta, red...
            log(f"Partidos: lote fallido ({e}); se reintentará")
            peticiones += 1
            time.sleep(pausa)
            continue
        _guardar(con, [f["historia"] for f in lote], partidos, modelo)
        hechas += len(lote)
        peticiones += 1
        if peticiones % 10 == 0:
            log(f"  partidos: {hechas}/{len(filas)} casos clasificados")
        time.sleep(pausa)
    log(f"Partidos: {hechas} casos clasificados con {modelo}, {len(sin)} sin cargo ni partido, "
        f"{len(filas) - hechas} pendientes")
    return hechas
