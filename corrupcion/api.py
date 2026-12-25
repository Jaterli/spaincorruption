import threading
from contextlib import asynccontextmanager

from fastapi import FastAPI, Query, Request, Response
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles

from . import acusaciones, actualizacion, cache as cache_datos, config, indice, oficiales, portada, ultimas
from . import paginas
from .config import RAIZ
from .db import cerrar, conexion, leer_meta
from .fuentes.gdelt import INICIO_ARCHIVO

WEB = RAIZ / "web"


@asynccontextmanager
async def ciclo_de_vida(app):
    parar = threading.Event()
    # Solo un proceso debe programar la actualización: arranca uvicorn con un único worker
    if config.get("ACTUALIZACION_AUTOMATICA", "0").lower() in ("1", "true", "si", "sí"):
        actualizacion.iniciar_programador(parar, log=lambda m: print(m, flush=True))
    yield
    parar.set()
    cerrar()


app = FastAPI(title="Índice de corrupción en España", lifespan=ciclo_de_vida,
              docs_url=None, redoc_url=None)


def _cabeceras_cache(ruta, resp):
    if ruta.startswith("/api/"):
        # Los datos cambian como mucho unas pocas veces al día
        resp.headers["Cache-Control"] = "public, max-age=300"
    elif ruta.startswith("/assets/"):
        # Ficheros de la web compilada: su nombre lleva una huella del contenido, nunca cambian
        resp.headers["Cache-Control"] = "public, max-age=31536000, immutable"
    elif resp.headers.get("content-type", "").startswith("text/html"):
        # Las páginas, siempre al día: tras un despliegue apuntan a los ficheros nuevos
        resp.headers["Cache-Control"] = "no-cache"
    return resp


@app.middleware("http")
async def cache(request: Request, call_next):
    """Respuestas guardadas en memoria hasta que cambian los datos (cache.py) y cabeceras de
    caché para el navegador. X-Cache: HIT (guardada) o MISS (calculada ahora)"""
    ruta = request.url.path
    if cache_datos.cacheable(request.method, ruta):
        def respuesta(cuerpo, estado, cabeceras, origen):
            r = Response(content=cuerpo, status_code=estado, headers={**cabeceras, "X-Cache": origen})
            return _cabeceras_cache(ruta, r) if "cache-control" not in {k.lower() for k in cabeceras} else r
        return await cache_datos.servir(request, call_next, respuesta)
    return _cabeceras_cache(ruta, await call_next(request))


@app.get("/api/estado")
def estado():
    with conexion() as con:
        relleno = leer_meta(con, "relleno_hasta")
        return {
            "estado": leer_meta(con, "estado", "sin datos"),
            "ultima_actualizacion": leer_meta(con, "ultima_actualizacion"),
            "ultimo_resumen": leer_meta(con, "ultimo_resumen"),
            "historico_desde": relleno,
            "historico_completo": relleno is not None and relleno <= INICIO_ARCHIVO.isoformat(),
            "inicio_archivo": INICIO_ARCHIVO.isoformat(),
        }


@app.get("/api/resumen")
def resumen():
    with conexion() as con:
        f = con.execute("""
            SELECT COUNT(*)::int AS total,
                   (COUNT(*) FILTER (WHERE relevante))::int AS relevantes,
                   (COUNT(*) FILTER (WHERE relevante IS NULL))::int AS sin_puntuar,
                   (COUNT(DISTINCT historia) FILTER (WHERE relevante))::int AS historias,
                   MIN(fecha) AS desde, MAX(fecha) AS hasta
            FROM noticias_eval""").fetchone()
        fuentes = [dict(r) for r in con.execute(
            "SELECT fuente, COUNT(*)::int AS n FROM noticias GROUP BY fuente")]
        fases = [dict(r) for r in con.execute("""
            SELECT fase, COUNT(*)::int AS n FROM noticias_eval WHERE relevante
            GROUP BY fase ORDER BY MIN(gravedad)""")]
        return {**dict(f), "fuentes": fuentes, "fases": fases}


@app.get("/api/serie")
def serie(granularidad: str = Query("mes", pattern="^(mes|anio)$"), fuente: str | None = None):
    with conexion() as con:
        return indice.serie(con, granularidad, fuente)


@app.get("/api/cobertura")
def cobertura(granularidad: str = Query("mes", pattern="^(mes|anio)$")):
    with conexion() as con:
        return indice.cobertura(con, granularidad)


@app.get("/api/contraste")
def contraste(fuente: str | None = None):
    with conexion() as con:
        return indice.contraste(con, fuente)


@app.get("/api/gobiernos")
def gobiernos(fuente: str | None = None):
    with conexion() as con:
        return indice.por_gobierno(con, fuente)


@app.get("/api/partidos")
def partidos(granularidad: str = Query("anio", pattern="^(mes|anio)$"), fuente: str | None = None):
    with conexion() as con:
        return indice.por_partido(con, granularidad, fuente)


@app.get("/api/medios")
def medios(minimo: int = Query(300, ge=50, le=5000)):
    with conexion() as con:
        return indice.por_medio(con, minimo)


# Valores fijos (no vienen del usuario): se pueden poner en la consulta
ORDEN_NOTICIAS = {
    "graves": "c.gravedad DESC, k.medios DESC, k.ultima DESC",
    "recientes": "k.ultima DESC, c.gravedad DESC, k.medios DESC",
    "difundidos": "k.medios DESC, k.noticias DESC, c.gravedad DESC, k.ultima DESC",
}


@app.get("/api/noticias")
def noticias(periodo: str | None = None, min_gravedad: float = 1, q: str | None = Query(None, max_length=100),
             limite: int = Query(50, ge=1, le=500), desde: int = Query(0, ge=0, le=100_000),
             orden: str = Query("graves", pattern="^(graves|recientes|difundidos)$")):
    """Un caso por fila (las noticias con el mismo titular agrupadas): la más grave y, a
    igualdad, la primera publicada, con cuántas noticias y medios lo publicaron.
    Paginado con limite/desde; cada fila lleva el total de casos con esos filtros.
    orden: graves (gravedad, luego cuántos medios lo publicaron), recientes (última noticia
    del caso) o difundidos (cuántos medios)."""
    filtros, args = ["relevante", "gravedad >= %s"], [min_gravedad]
    if periodo:
        filtros.append("to_char(fecha, 'YYYY-MM-DD') LIKE %s")
        args.append(periodo + "%")
    if q:
        filtros.append("titulo ILIKE %s")
        args.append(f"%{q}%")
    args += [limite, desde]
    sql = f"""
        WITH n AS (
            SELECT id, titulo, url, fecha, medio, fuente, gravedad, fase, motivo, puntuador, historia
            FROM noticias_eval WHERE {" AND ".join(filtros)}
        ), caso AS (
            SELECT DISTINCT ON (historia) * FROM n ORDER BY historia, gravedad DESC, fecha, id
        ), cuenta AS (
            SELECT historia, COUNT(*)::int AS noticias, COUNT(DISTINCT medio)::int AS medios, MAX(fecha) AS ultima,
                   (array_agg(DISTINCT medio))[1:15] AS lista_medios
            FROM n GROUP BY historia
        )
        SELECT c.titulo, c.url, c.fecha, c.medio, c.fuente, c.gravedad, c.fase, c.motivo, c.puntuador,
               k.noticias, k.medios, k.lista_medios, k.ultima, COUNT(*) OVER ()::int AS total
        FROM caso c JOIN cuenta k USING (historia)
        -- historia desempata: el orden debe ser estable para que las páginas no se solapen
        ORDER BY {ORDEN_NOTICIAS[orden]}, c.historia LIMIT %s OFFSET %s"""
    with conexion() as con:
        return [dict(r) for r in con.execute(sql, args)]


SITIO = "https://spaincorruption.jaterli.com"


# ---------- Tribunales (notas oficiales) ----------
@app.get("/api/tribunales")
def api_tribunales(todas: bool = False, desde: int = Query(0, ge=0, le=100_000), limite: int = Query(20, ge=1, le=100)):
    """Noticias judiciales del CGPJ (titular y extracto del RSS), de corrupción salvo todas=true,
    con el caso de la prensa que cuenta lo mismo"""
    with conexion() as con:
        filas = [dict(f) for f in oficiales.lista(con, not todas, desde, limite)]
    return {"total": filas[0]["total"] if filas else 0, "notas": filas}


# ---------- Página de medios ----------
@app.get("/api/medios/perfil")
def api_medios_perfil(minimo: int = Query(300, ge=50, le=5000)):
    with conexion() as con:
        return indice.perfil_medios(con, minimo)


@app.get("/api/medios/ficha")
def api_medios_ficha(medio: str = Query(..., max_length=80)):
    with conexion() as con:
        return indice.ficha_medio(con, medio.lower().removeprefix("www."))


@app.get("/api/medios/noticias")
def api_medios_noticias(medio: str = Query(..., max_length=80), desde: int = Query(0, ge=0, le=100_000),
                        limite: int = Query(20, ge=1, le=100)):
    with conexion() as con:
        filas = [dict(f) for f in indice.noticias_de_medio(con, medio.lower().removeprefix("www."), desde, limite)]
    return {"total": filas[0]["total"] if filas else 0, "noticias": filas}


# ---------- Página de partidos ----------
@app.get("/api/partidos/detalle")
def api_partidos_detalle():
    with conexion() as con:
        return indice.partidos_detalle(con)


@app.get("/api/partidos/casos")
def api_partidos_casos(partido: str = Query(..., max_length=30),
                       orden: str = Query("difundidos", pattern="^(difundidos|recientes|graves)$"),
                       anio: int | None = Query(None, ge=2000, le=2100),
                       desde: int = Query(0, ge=0, le=100_000), limite: int = Query(20, ge=1, le=100)):
    with conexion() as con:
        filas = [dict(f) for f in indice.casos_de_partido(con, partido, orden, anio, desde, limite)]
    return {"total": filas[0]["total"] if filas else 0, "casos": filas}


# ---------- Quién acusa a quién ----------
@app.get("/api/acusaciones")
def api_acusaciones(anio: int | None = Query(None, ge=2000, le=2100), solo_nombrados: bool = False):
    """Matriz origen → destino de las acusaciones políticas de corrupción, totales y acusadores"""
    with conexion() as con:
        return acusaciones.resumen(con, anio, solo_nombrados)


@app.get("/api/acusaciones/serie")
def api_acusaciones_serie(solo_nombrados: bool = False):
    with conexion() as con:
        return acusaciones.serie(con, solo_nombrados)


@app.get("/api/acusaciones/casos")
def api_acusaciones_casos(origen: str | None = Query(None, max_length=30), destino: str | None = Query(None, max_length=30),
                          anio: int | None = Query(None, ge=2000, le=2100), solo_nombrados: bool = False,
                          desde: int = Query(0, ge=0, le=100_000), limite: int = Query(20, ge=1, le=100)):
    with conexion() as con:
        return acusaciones.lista_casos(con, origen, destino, anio, solo_nombrados, desde, limite)


# ---------- Últimas noticias ----------
@app.get("/api/ultimas")
def api_ultimas(orden: str = Query("recientes", pattern="^(recientes|difundidos)$"), limite: int = Query(60, ge=1, le=200)):
    with conexion() as con:
        return ultimas.casos(con, orden, limite)


@app.get("/ultimas-noticias", include_in_schema=False)
def ultimas_sin_barra():
    return RedirectResponse("/ultimas-noticias/", status_code=301)


@app.get("/ultimas-noticias/", include_in_schema=False, response_class=HTMLResponse)
def pagina_ultimas(orden: str = Query("recientes", pattern="^(recientes|difundidos)$")):
    """Se genera en cada visita (cambia cada 15 minutos): los buscadores ven los casos en el HTML"""
    with conexion() as con:
        casos = ultimas.casos(con, orden)
    html = paginas.ultimas(casos, orden, SITIO)
    # no-cache, como el resto de páginas: el HTML enlaza el CSS compilado, cuyo nombre cambia en cada
    # despliegue; guardado 5 minutos en el navegador, tras desplegar apuntaba a un CSS que ya no existe y
    # la página salía sin estilos. La caché del servidor (cache.py) ya hace barata cada revalidación
    return HTMLResponse(html, headers={"Cache-Control": "no-cache"})


# Las páginas por caso se retiraron (solo tenemos los titulares: eran páginas casi vacías). Sus
# direcciones, que pudieron compartirse, llevan al caso dentro de la sección
@app.get("/caso/{ruta:path}", include_in_schema=False)
def caso_retirado(ruta: str):
    id_ = ruta.strip("/").split("/")[0].rsplit("-", 1)[-1]
    destino = "/ultimas-noticias/"
    if len(id_) == 10 and all(ch in "0123456789abcdef" for ch in id_):
        with conexion() as con:
            canonico = ultimas.id_canonico(con, id_)
        if canonico:
            destino += f"#caso-{canonico}"
    return RedirectResponse(destino, status_code=301)


@app.get("/ultimas-noticias/feed.xml", include_in_schema=False)
def feed_ultimas():
    with conexion() as con:
        casos = ultimas.casos(con, "recientes", 50)
    return Response(paginas.feed(casos, SITIO), media_type="application/rss+xml",
                    headers={"Cache-Control": "public, max-age=900"})
# Páginas legales: fecha de su última revisión (frontend/src/legal/textos.tsx)
LEGALES = {"/aviso-legal/": "2026-12-10", "/privacidad/": "2026-12-10", "/cookies/": "2026-12-10"}


@app.get("/sitemap.xml", include_in_schema=False)
def sitemap():
    """Para los buscadores: la portada cambia con cada actualización de los datos"""
    with conexion() as con:
        ultima = leer_meta(con, "ultima_actualizacion")
    hoy = (ultima or "")[:10]
    entradas = [("/", hoy, "daily", "1.0"), ("/ultimas-noticias/", hoy, "hourly", "0.9"),
                ("/partidos/", hoy, "daily", "0.8"), ("/medios/", hoy, "daily", "0.8"), ("/metodologia/", hoy, "weekly", "0.6"), ("/tribunales/", hoy, "daily", "0.8"), ("/acusaciones/", hoy, "daily", "0.8")] + \
        [(r, f, "yearly", "0.3") for r, f in LEGALES.items()]
    urls = "".join(
        f"<url><loc>{SITIO}{ruta}</loc>{f'<lastmod>{fecha}</lastmod>' if fecha else ''}"
        f"<changefreq>{freq}</changefreq><priority>{prio}</priority></url>"
        for ruta, fecha, freq, prio in entradas)
    xml = f'<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{urls}</urlset>'
    return Response(xml, media_type="application/xml", headers={"Cache-Control": "public, max-age=3600"})


# La portada, con las cifras del día en el HTML para buscadores y redes (portada.py). Va antes que
# los ficheros estáticos para tener prioridad sobre su index.html
@app.get("/", include_in_schema=False, response_class=HTMLResponse)
def pagina_portada():
    with conexion() as con:
        return HTMLResponse(portada.html_portada(con, WEB / "index.html"))


# html=True: sirve index.html en "/" y atiende también HEAD (monitores, buscadores, curl -I)
app.mount("/", StaticFiles(directory=WEB, html=True), name="web")
