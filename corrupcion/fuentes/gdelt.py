"""GDELT DOC 2.0 API (gratuita, sin clave). Cubre desde el 1 de enero de 2017.

Documentación: https://blog.gdeltproject.org/gdelt-doc-2-0-api-debuts/
GDELT pide como máximo una petición cada 5 segundos.
"""
import time
from datetime import date, datetime, timedelta, timezone

import requests

from ..texto import clave_historia

URL = "https://api.gdeltproject.org/api/v2/doc/doc"
PAUSA = 5.5
MAX_REGISTROS = 250
INICIO_ARCHIVO = date(2017, 1, 1)

# Términos en español y en inglés: GDELT traduce al inglés los artículos en otros idiomas
# y, al menos en parte, la búsqueda se hace sobre esa traducción. Los títulos que devuelve
# siguen en el idioma original, así que el filtro y la puntuación trabajan en español.
TERMINOS_ES = ("corrupción OR malversación OR cohecho OR soborno OR prevaricación OR "
               '"tráfico de influencias" OR "financiación ilegal" OR anticorrupción')
TERMINOS_EN = ('corruption OR bribery OR embezzlement OR "influence peddling" OR '
               '"illegal financing" OR kickbacks OR "anti-corruption"')
FILTRO_ESPANA = "sourcecountry:spain sourcelang:spanish"
CONSULTA = f"({TERMINOS_ES} OR {TERMINOS_EN}) {FILTRO_ESPANA}"

_ultima = 0.0


class GdeltBloqueado(RuntimeError):
    """GDELT responde 429. Insistir alarga el bloqueo: quien llama debe dejar GDELT en pausa."""


def _get(params, intentos=4):
    global _ultima
    bloqueos = 0
    for i in range(intentos):
        espera = PAUSA - (time.time() - _ultima)
        if espera > 0:
            time.sleep(espera)
        _ultima = time.time()
        try:
            r = requests.get(URL, params=params, timeout=60,
                             headers={"User-Agent": "indice-corrupcion-es/1.0"})
        except requests.RequestException as e:
            err = e
        else:
            if r.status_code == 200:
                try:
                    return r.json()
                except ValueError:
                    # Texto plano: aviso de límite de uso, error de consulta o respuesta vacía.
                    # Se reintenta: dar por buena una respuesta vacía haría que el relleno
                    # del histórico se saltara esa semana para siempre.
                    err = r.text.strip()[:200] or "respuesta vacía"
            elif r.status_code == 429:
                # Un 429 suelto puede ser por pedir dos veces en 5 s; dos seguidos, bloqueo
                bloqueos += 1
                if bloqueos >= 2:
                    raise GdeltBloqueado("GDELT responde 429 (límite de uso o bloqueo de la IP)")
                err = "HTTP 429"
            else:
                err = f"HTTP {r.status_code}: {r.text[:200]}"
        time.sleep(20 * (i + 1))
    raise RuntimeError(f"GDELT no respondió correctamente: {err}")


def _fmt(d: datetime) -> str:
    return d.strftime("%Y%m%d%H%M%S")


def _fin_del_dia(d: date) -> datetime:
    """23:59:59 del día, pero nunca en el futuro: GDELT trabaja en UTC y una fecha de fin
    posterior al momento actual puede devolver la consulta vacía."""
    ahora = datetime.now(timezone.utc).replace(tzinfo=None, microsecond=0)
    return min(datetime.combine(d, datetime.max.time()).replace(microsecond=0), ahora)


def _articulos(desde: datetime, hasta: datetime, consulta: str):
    datos = _get({
        "query": consulta, "mode": "artlist", "format": "json", "sort": "datedesc",
        "maxrecords": MAX_REGISTROS, "startdatetime": _fmt(desde), "enddatetime": _fmt(hasta),
    })
    return datos.get("articles", []) or []


def descargar(desde: date, hasta: date, consulta: str = CONSULTA, log=print):
    """Itera por ventanas de tiempo; si una ventana llega al máximo de 250 resultados,
    la divide en dos para no perder noticias."""
    if desde < INICIO_ARCHIVO:
        log(f"  GDELT DOC solo cubre desde {INICIO_ARCHIVO}; ajusto el inicio.")
        desde = INICIO_ARCHIVO
    pendientes = []
    cursor = datetime.combine(desde, datetime.min.time())
    fin = _fin_del_dia(hasta)
    while cursor <= fin:
        sig = min(cursor + timedelta(days=7), fin)
        pendientes.append((cursor, sig))
        cursor = sig + timedelta(seconds=1)

    while pendientes:
        a, b = pendientes.pop(0)
        arts = _articulos(a, b, consulta)
        if len(arts) >= MAX_REGISTROS and (b - a) > timedelta(hours=6):
            medio = a + (b - a) / 2
            pendientes[:0] = [(a, medio), (medio + timedelta(seconds=1), b)]
            continue
        log(f"  GDELT {a:%Y-%m-%d} → {b:%Y-%m-%d}: {len(arts)} artículos")
        yield [_convertir(x) for x in arts if x.get("url") and x.get("title")]


def _convertir(a):
    fecha = datetime.strptime(a["seendate"][:8], "%Y%m%d").date().isoformat()
    titulo = a["title"].strip()
    return {
        "url": a["url"], "titulo": titulo, "resumen": None, "fecha": fecha,
        "medio": a.get("domain"), "idioma": a.get("language"), "fuente": "gdelt",
        "historia": clave_historia(titulo),
    }


def serie_temporal(desde: date, hasta: date, consulta: str = CONSULTA, log=print):
    """Devuelve filas (fecha, metrica, valor) con:
       - volumen: % de todos los artículos monitorizados por GDELT (España, español)
                  que coinciden con la consulta. Ya está normalizado por el volumen total,
                  así que es comparable entre años.
       - tono:    tono medio de esos artículos (negativo = más negativo)."""
    desde = max(desde, INICIO_ARCHIVO)
    filas = []
    anio = desde.year
    while anio <= hasta.year:
        a = max(desde, date(anio, 1, 1))
        b = min(hasta, date(anio, 12, 31))
        for modo, metrica in (("timelinevol", "volumen"), ("timelinetone", "tono")):
            datos = _get({
                "query": consulta, "mode": modo, "format": "json",
                "startdatetime": _fmt(datetime.combine(a, datetime.min.time())),
                "enddatetime": _fmt(_fin_del_dia(b)),
            })
            n = 0
            for serie in datos.get("timeline", []) or []:
                for punto in serie.get("data", []):
                    f = datetime.strptime(punto["date"][:8], "%Y%m%d").date().isoformat()
                    filas.append((f, metrica, punto.get("value")))
                    n += 1
            log(f"  GDELT serie {metrica} {anio}: {n} puntos")
        anio += 1
    return filas


def _contar(consulta):
    """Una petición sin reintentos. Devuelve (estado, n_artículos, ejemplo)."""
    global _ultima
    espera = 7 - (time.time() - _ultima)
    if espera > 0:
        time.sleep(espera)
    _ultima = time.time()
    try:
        r = requests.get(URL, timeout=60, headers={"User-Agent": "indice-corrupcion-es/1.0"}, params={
            "query": consulta, "mode": "artlist", "format": "json", "maxrecords": 50,
            "startdatetime": "20241001000000", "enddatetime": "20241007235959",
        })
    except requests.RequestException as e:
        return f"sin conexión: {e}", 0, ""
    if r.status_code != 200:
        return f"HTTP {r.status_code}", 0, ""
    try:
        arts = r.json().get("articles", [])
    except ValueError:
        return f"HTTP 200 sin JSON: {r.text[:80]!r}", 0, ""
    return "HTTP 200", len(arts), (arts[0].get("title", "")[:70] if arts else "")


def probar(log=print):
    """Diagnóstico: tres consultas sobre la semana del 1 al 7 de octubre de 2024.
    Devuelve True si la consulta que usa la app encuentra artículos."""
    variantes = [
        ("consulta de la app (español + inglés)", CONSULTA),
        ("solo términos en español", f"({TERMINOS_ES}) {FILTRO_ESPANA}"),
        ("solo términos en inglés", f"({TERMINOS_EN}) {FILTRO_ESPANA}"),
        ("control: corruption, sin filtros", "corruption"),
    ]
    resultados = []
    for nombre, consulta in variantes:
        estado, n, ejemplo = _contar(consulta)
        resultados.append((estado, n))
        log(f"  {nombre:<40} {estado:<12} {n:>3} artículos  {ejemplo}")
    estados = {e for e, _ in resultados}
    if estados == {"HTTP 429"}:
        log("=> GDELT bloquea esta IP o hay otras peticiones a la vez (429 en todas).")
    elif resultados[0][1] > 0:
        log("=> GDELT funciona y la consulta de la app encuentra artículos.")
    elif resultados[3][1] > 0:
        log("=> GDELT funciona, pero la consulta de la app no encuentra nada: revisar la consulta.")
    elif "HTTP 200" in estados:
        log("=> GDELT responde 200 pero vacío incluso al control: bloqueo encubierto o caída de GDELT.")
    else:
        log("=> Resultado mixto: revisa los estados de arriba.")
    return resultados[0][1] > 0
