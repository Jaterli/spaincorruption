import threading
from contextlib import asynccontextmanager

from fastapi import FastAPI, Query, Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from . import actualizacion, config, indice
from .config import RAIZ
from .db import conexion, leer_meta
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


app = FastAPI(title="Índice de corrupción en España", lifespan=ciclo_de_vida,
              docs_url=None, redoc_url=None)


@app.middleware("http")
async def cache(request: Request, call_next):
    resp = await call_next(request)
    if request.url.path.startswith("/api/"):
        # Los datos cambian como mucho unas pocas veces al día
        resp.headers["Cache-Control"] = "public, max-age=300"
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
            SELECT COUNT(*) AS total,
                   SUM(relevante = 1) AS relevantes,
                   SUM(relevante IS NULL) AS sin_puntuar,
                   COUNT(DISTINCT CASE WHEN relevante = 1 THEN historia END) AS historias,
                   MIN(fecha) AS desde, MAX(fecha) AS hasta
            FROM noticias""").fetchone()
        fuentes = [dict(r) for r in con.execute(
            "SELECT fuente, COUNT(*) AS n FROM noticias GROUP BY fuente")]
        fases = [dict(r) for r in con.execute("""
            SELECT fase, COUNT(*) AS n FROM noticias WHERE relevante = 1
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


@app.get("/api/noticias")
def noticias(periodo: str | None = None, min_gravedad: float = 1, q: str | None = Query(None, max_length=100),
             limite: int = Query(50, ge=1, le=500)):
    sql = ["SELECT titulo, url, fecha, medio, fuente, gravedad, fase, motivo, puntuador",
           "FROM noticias WHERE relevante = 1 AND gravedad >= ?"]
    args: list = [min_gravedad]
    if periodo:
        sql.append("AND fecha LIKE ?")
        args.append(periodo + "%")
    if q:
        sql.append("AND titulo LIKE ?")
        args.append(f"%{q}%")
    sql.append("ORDER BY gravedad DESC, fecha DESC LIMIT ?")
    args.append(limite)
    with conexion() as con:
        return [dict(r) for r in con.execute(" ".join(sql), args)]


@app.get("/")
def inicio():
    return FileResponse(WEB / "index.html")


app.mount("/", StaticFiles(directory=WEB), name="web")
