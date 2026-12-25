"""Caché en memoria de las respuestas de la API y de las páginas generadas por el servidor.

Los datos solo cambian cuando termina una actualización (GKG cada 15 minutos, RSS cada hora,
la diaria) o un comando de la CLI que escribe. Cada una sube la «versión de los datos»
(meta.version_datos, en Postgres: así lo ven también la CLI y otros procesos). Una respuesta
guardada vale mientras la versión no cambie: nunca se sirve nada viejo, y entre una
actualización y la siguiente ninguna consulta se repite.

  - La versión se lee de la base de datos como mucho cada VERSION_SEGUNDOS por proceso.
  - Si llegan a la vez varias peticiones iguales sin respuesta guardada, se calcula una vez y
    las demás esperan a esa (así no hay un pico de consultas justo después de cada actualización).
  - Como mucho MAX_ENTRADAS respuestas (se descartan las menos usadas). Una respuesta ocupa
    de unos pocos KB a unos cientos: decenas de MB en el peor caso.
"""
import asyncio
import threading
import time
from collections import OrderedDict

from starlette.concurrency import run_in_threadpool

from .db import conexion, guardar_meta, leer_meta

VERSION_SEGUNDOS = 5
MAX_ENTRADAS = 1000
# Qué se guarda: la API (menos /api/estado, que es barata y cambia durante una actualización),
# la portada (con las cifras del día), la sección de últimas noticias, su feed y el sitemap
PREFIJOS = ("/api/",)
RUTAS = ("/", "/ultimas-noticias/", "/ultimas-noticias/feed.xml", "/sitemap.xml")
EXCLUIDAS = ("/api/estado",)

_version = {"valor": None, "leida": 0.0}
_cerrojo_version = threading.Lock()
_entradas: "OrderedDict[str, tuple]" = OrderedDict()
_esperas: dict[str, asyncio.Lock] = {}
_estadisticas = {"aciertos": 0, "fallos": 0}


def marcar_cambio(con):
    """Llamar tras escribir datos que se ven en la web: invalida todo lo guardado"""
    guardar_meta(con, "version_datos", str(time.time_ns()))


def _leer_version(con=None):
    """Versión de los datos (como mucho una lectura cada VERSION_SEGUNDOS). Con `con`, usa esa
    conexión en vez de pedir otra al pool (abrir una nueva puede tardar)"""
    with _cerrojo_version:
        if time.monotonic() - _version["leida"] < VERSION_SEGUNDOS:
            return _version["valor"]
    if con is not None:
        valor = leer_meta(con, "version_datos", "0")
    else:
        with conexion() as c:
            valor = leer_meta(c, "version_datos", "0")
    with _cerrojo_version:
        _version.update(valor=valor, leida=time.monotonic())
    return valor


def cacheable(metodo, ruta):
    return metodo == "GET" and ruta not in EXCLUIDAS and (ruta.startswith(PREFIJOS) or ruta in RUTAS)


def _guardar(clave, entrada):
    _entradas[clave] = entrada
    _entradas.move_to_end(clave)
    while len(_entradas) > MAX_ENTRADAS:
        _entradas.popitem(last=False)


async def servir(request, call_next, respuesta_desde):
    """Devuelve la respuesta guardada o la calcula (una sola vez por clave) y la guarda.
    respuesta_desde(cuerpo, estado, cabeceras) construye la respuesta que se envía."""
    clave = request.url.path + "?" + "&".join(sorted(f"{k}={v}" for k, v in request.query_params.multi_items()))
    version = await run_in_threadpool(_leer_version)
    e = _entradas.get(clave)
    if e and e[0] == version:
        _entradas.move_to_end(clave)
        _estadisticas["aciertos"] += 1
        return respuesta_desde(e[1], e[2], e[3], "HIT")
    espera = _esperas.setdefault(clave, asyncio.Lock())
    async with espera:
        e = _entradas.get(clave)  # quizá la ha calculado otra petición mientras esperábamos
        if e and e[0] == version:
            _estadisticas["aciertos"] += 1
            return respuesta_desde(e[1], e[2], e[3], "HIT")
        _estadisticas["fallos"] += 1
        try:
            resp = await call_next(request)
            cuerpo = b"".join([trozo async for trozo in resp.body_iterator])
        finally:
            _esperas.pop(clave, None)
        cabeceras = {k: v for k, v in resp.headers.items() if k.lower() not in ("content-length", "date", "server")}
        if resp.status_code == 200:
            _guardar(clave, (version, cuerpo, resp.status_code, cabeceras))
        return respuesta_desde(cuerpo, resp.status_code, cabeceras, "MISS")


def estadisticas():
    return {**_estadisticas, "entradas": len(_entradas)}
