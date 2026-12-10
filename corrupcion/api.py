import threading
from contextlib import asynccontextmanager

from fastapi import FastAPI, Query, Request
from fastapi.staticfiles import StaticFiles

from . import actualizacion, config, indice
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


@app.get("/api/noticias")
def noticias(periodo: str | None = None, min_gravedad: float = 1, q: str | None = Query(None, max_length=100),
             limite: int = Query(50, ge=1, le=500), desde: int = Query(0, ge=0, le=100_000)):
    """Un caso por fila (las noticias con el mismo titular agrupadas): la más grave y, a
    igualdad, la primera publicada, con cuántas noticias y medios lo publicaron.
    Paginado con limite/desde; cada fila lleva el total de casos con esos filtros."""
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
            SELECT historia, COUNT(*)::int AS noticias, COUNT(DISTINCT medio)::int AS medios,
                   (array_agg(DISTINCT medio))[1:15] AS lista_medios
            FROM n GROUP BY historia
        )
        SELECT c.titulo, c.url, c.fecha, c.medio, c.fuente, c.gravedad, c.fase, c.motivo, c.puntuador,
               k.noticias, k.medios, k.lista_medios, COUNT(*) OVER ()::int AS total
        FROM caso c JOIN cuenta k USING (historia)
        -- historia desempata: el orden debe ser estable para que las páginas no se solapen
        ORDER BY c.gravedad DESC, c.fecha DESC, c.historia LIMIT %s OFFSET %s"""
    with conexion() as con:
        return [dict(r) for r in con.execute(sql, args)]


# html=True: sirve index.html en "/" y atiende también HEAD (monitores, buscadores, curl -I)
app.mount("/", StaticFiles(directory=WEB, html=True), name="web")
