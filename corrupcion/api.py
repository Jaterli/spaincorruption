import threading
from contextlib import asynccontextmanager

from fastapi import FastAPI, Query, Request, Response
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles

from . import actualizacion, config, indice, ultimas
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


@app.middleware("http")
async def cache(request: Request, call_next):
    resp = await call_next(request)
    ruta = request.url.path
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
            FROM noticias""").fetchone()
        fuentes = [dict(r) for r in con.execute(
            "SELECT fuente, COUNT(*)::int AS n FROM noticias GROUP BY fuente")]
        fases = [dict(r) for r in con.execute("""
            SELECT fase, COUNT(*)::int AS n FROM noticias WHERE relevante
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
            FROM noticias WHERE {" AND ".join(filtros)}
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
    # La caché del proxy/navegador, corta: la página cambia con cada actualización
    return HTMLResponse(html, headers={"Cache-Control": "public, max-age=300"})


@app.get("/caso/{ruta}", include_in_schema=False)
def caso_sin_barra(ruta: str):
    return RedirectResponse(f"/caso/{ruta}/", status_code=301)


def _id_de(ruta: str):
    """«titular-del-caso-3f9a1c2b7e» → «3f9a1c2b7e» (lo que identifica el caso es el final)"""
    id_ = ruta.rsplit("-", 1)[-1]
    return id_ if len(id_) == 10 and all(ch in "0123456789abcdef" for ch in id_) else None


@app.get("/caso/{ruta}/", include_in_schema=False, response_class=HTMLResponse)
def pagina_caso(ruta: str):
    id_ = _id_de(ruta)
    with conexion() as con:
        c = ultimas.caso(con, id_) if id_ else None
        if c and not c["oculto"]:
            # Si la dirección no es la canónica (titular reescrito, casos fundidos), redirige
            if f"/caso/{ruta}/" != c["url"]:
                return RedirectResponse(c["url"], status_code=301)
            otros = [o for o in ultimas.casos(con, "recientes", 12, dias=30) if o["id"] != c["id"]][:6]
            return HTMLResponse(paginas.caso(c, otros, SITIO), headers={"Cache-Control": "public, max-age=300"})
    if c and c["oculto"]:
        return HTMLResponse(paginas.aviso("Caso retirado", "Este caso se ha retirado de la web a petición de una persona afectada.", SITIO), status_code=410)
    return HTMLResponse(paginas.aviso("Caso no encontrado", "No existe ningún caso con esta dirección.", SITIO), status_code=404)


@app.get("/caso/{id_}/imagen.png", include_in_schema=False)
def imagen_caso(id_: str):
    from .imagen import tarjeta
    with conexion() as con:
        c = ultimas.caso(con, id_) if _id_de(id_) else None
    if not c or c["oculto"]:
        return Response(status_code=404)
    png = tarjeta(c["resumen"], c["fase"], tuple(c["partidos"]), c["medios"],
                  paginas.entorno.filters["fecha_larga"](c["ultima"]))
    # La dirección lleva ?v=<versión>: lo que cambia el caso cambia la dirección
    return Response(png, media_type="image/png", headers={"Cache-Control": "public, max-age=86400"})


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
    entradas = [("/", hoy, "daily", "1.0"), ("/ultimas-noticias/", hoy, "hourly", "0.9")] + \
        [(r, f, "yearly", "0.3") for r, f in LEGALES.items()]
    with conexion() as con:
        entradas += [(p["url"], str(p["ultima"]), "weekly", "0.6") for p in ultimas.paginas(con)]
    urls = "".join(
        f"<url><loc>{SITIO}{ruta}</loc>{f'<lastmod>{fecha}</lastmod>' if fecha else ''}"
        f"<changefreq>{freq}</changefreq><priority>{prio}</priority></url>"
        for ruta, fecha, freq, prio in entradas)
    xml = f'<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{urls}</urlset>'
    return Response(xml, media_type="application/xml", headers={"Cache-Control": "public, max-age=3600"})


# html=True: sirve index.html en "/" y atiende también HEAD (monitores, buscadores, curl -I)
app.mount("/", StaticFiles(directory=WEB, html=True), name="web")
