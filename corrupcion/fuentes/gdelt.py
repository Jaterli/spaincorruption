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

CONSULTA = (
    "(corrupción OR malversación OR cohecho OR soborno OR prevaricación OR "
    '"tráfico de influencias" OR "financiación ilegal" OR anticorrupción) '
    "sourcecountry:spain sourcelang:spanish"
)

_ultima = 0.0


def _get(params, intentos=6):
    global _ultima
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
            else:
                err = f"HTTP {r.status_code}: {r.text[:200]}"
        # 429: GDELT bloquea temporalmente la IP; esperar cada vez más (30 s, 60 s, 90 s...)
        time.sleep(30 * (i + 1))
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


def probar():
    """Una sola petición, sin reintentos, para saber si GDELT responde desde esta IP.
    Devuelve (ok, mensaje)."""
    try:
        r = requests.get(URL, timeout=60, headers={"User-Agent": "indice-corrupcion-es/1.0"}, params={
            "query": CONSULTA, "mode": "artlist", "format": "json", "maxrecords": 10,
            "startdatetime": "20241001000000", "enddatetime": "20241007235959",
        })
    except requests.RequestException as e:
        return False, f"sin conexión con GDELT: {e}"
    if r.status_code == 429:
        return False, ("GDELT bloquea esta IP (429). Si es la primera petición en un rato, "
                       "el bloqueo es por IP: no se arregla esperando unos segundos.")
    if r.status_code != 200:
        return False, f"HTTP {r.status_code}: {r.text[:200]}"
    try:
        arts = r.json().get("articles", [])
    except ValueError:
        return False, f"respuesta no JSON: {r.text[:200]!r}"
    if not arts:
        return False, "GDELT responde, pero sin artículos para una semana de prueba (1-7 oct 2024): revisa la consulta"
    ejemplos = "; ".join(a.get("title", "")[:70] for a in arts[:3])
    return True, f"GDELT responde: {len(arts)} artículos en la semana de prueba. Ej.: {ejemplos}"
