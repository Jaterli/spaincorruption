"""Acceso a PostgreSQL (psycopg 3 + pool de conexiones).

Las conexiones van en modo autocommit: cada sentencia se confirma sola. Así la
actualización diaria, que pasa mucho tiempo esperando a GDELT, nunca deja
transacciones abiertas. Las inserciones por lotes son una sola sentencia, de modo
que siguen siendo atómicas.
"""
import threading
from contextlib import contextmanager

from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

from .config import DATABASE_URL

ESQUEMA = """
CREATE TABLE IF NOT EXISTS noticias (
    id          BIGSERIAL PRIMARY KEY,
    url         TEXT UNIQUE NOT NULL,
    titulo      TEXT NOT NULL,
    resumen     TEXT,
    fecha       DATE NOT NULL,
    medio       TEXT,
    idioma      TEXT,
    fuente      TEXT NOT NULL,          -- gdelt | rss | guardian
    historia    TEXT NOT NULL,          -- clave para agrupar el mismo titular en varios medios
    relevante   BOOLEAN,                -- NULL = sin puntuar
    gravedad    REAL,                   -- 1..10
    fase        TEXT,
    motivo      TEXT,
    puntuador   TEXT
);
CREATE INDEX IF NOT EXISTS ix_noticias_fecha ON noticias (fecha);
CREATE INDEX IF NOT EXISTS ix_noticias_relevantes ON noticias (fecha, historia) WHERE relevante;
CREATE INDEX IF NOT EXISTS ix_noticias_pendientes ON noticias (fecha) WHERE relevante IS NULL;

-- Estado de las actualizaciones automáticas (clave/valor)
CREATE TABLE IF NOT EXISTS meta (
    clave TEXT PRIMARY KEY,
    valor TEXT
);

-- Series anuales externas para contrastar el índice de noticias:
--   cgpj: procesados, condenas, absoluciones · ipc: ipc · bancomundial: wgi
CREATE TABLE IF NOT EXISTS series_anuales (
    fuente   TEXT NOT NULL,
    metrica  TEXT NOT NULL,
    anio     INTEGER NOT NULL,
    valor    DOUBLE PRECISION,
    PRIMARY KEY (fuente, metrica, anio)
);

-- Serie diaria de GDELT: % de la cobertura monitorizada que trata corrupción y tono medio
CREATE TABLE IF NOT EXISTS gdelt_serie (
    fecha    DATE NOT NULL,
    metrica  TEXT NOT NULL,             -- volumen | tono
    valor    DOUBLE PRECISION,
    PRIMARY KEY (fecha, metrica)
);
"""

_pool = None
_cerrojo = threading.Lock()


def _preparar(con):
    con.autocommit = True
    con.row_factory = dict_row


def pool() -> ConnectionPool:
    global _pool
    with _cerrojo:
        if _pool is None:
            p = ConnectionPool(DATABASE_URL, min_size=1, max_size=10, configure=_preparar,
                               open=False, name="corrupcion")
            p.open(wait=True, timeout=30)
            try:
                with p.connection() as con, con.transaction():
                    # Varios workers arrancan a la vez: crear el esquema de uno en uno
                    con.execute("SELECT pg_advisory_xact_lock(727000)")
                    con.execute(ESQUEMA)
            except Exception:
                p.close()
                raise
            _pool = p
    return _pool


@contextmanager
def conexion():
    with pool().connection() as con:
        yield con


def cerrar():
    global _pool
    with _cerrojo:
        if _pool is not None:
            _pool.close()
            _pool = None


def insertar_noticias(con, noticias):
    """Inserta noticias nuevas (ignora URLs repetidas). Devuelve cuántas se añadieron."""
    if not noticias:
        return 0
    cols = ["url", "titulo", "resumen", "fecha", "medio", "idioma", "fuente", "historia"]
    arrays = [[n[c] for n in noticias] for c in cols]
    cur = con.execute(
        """INSERT INTO noticias (url, titulo, resumen, fecha, medio, idioma, fuente, historia)
           SELECT u, t, r, f::date, m, i, fu, h
           FROM unnest(%s::text[], %s::text[], %s::text[], %s::text[],
                       %s::text[], %s::text[], %s::text[], %s::text[])
                AS x(u, t, r, f, m, i, fu, h)
           ON CONFLICT (url) DO NOTHING""",
        arrays,
    )
    return cur.rowcount


def guardar_serie(con, filas):
    """filas: [(fecha, metrica, valor), ...]"""
    # Sin duplicados (fecha, metrica) dentro del lote: Postgres no admite actualizar
    # la misma fila dos veces en un solo INSERT ... ON CONFLICT
    unicas = {(f, m): v for f, m, v in filas}
    if not unicas:
        return
    fechas = [f for f, _ in unicas]
    metricas = [m for _, m in unicas]
    valores = list(unicas.values())
    con.execute(
        """INSERT INTO gdelt_serie (fecha, metrica, valor)
           SELECT f::date, m, v FROM unnest(%s::text[], %s::text[], %s::float8[]) AS x(f, m, v)
           ON CONFLICT (fecha, metrica) DO UPDATE SET valor = EXCLUDED.valor""",
        [fechas, metricas, valores],
    )


def leer_meta(con, clave, defecto=None):
    fila = con.execute("SELECT valor FROM meta WHERE clave = %s", (clave,)).fetchone()
    return fila["valor"] if fila else defecto


def guardar_meta(con, clave, valor):
    con.execute(
        """INSERT INTO meta (clave, valor) VALUES (%s, %s)
           ON CONFLICT (clave) DO UPDATE SET valor = EXCLUDED.valor""",
        (clave, str(valor)),
    )


def guardar_anuales(con, fuente, filas):
    """filas: [(anio, metrica, valor), ...]"""
    unicas = {(int(a), m): v for a, m, v in filas}
    if not unicas:
        return 0
    con.execute(
        """INSERT INTO series_anuales (fuente, metrica, anio, valor)
           SELECT %s, m, a, v FROM unnest(%s::text[], %s::int[], %s::float8[]) AS x(m, a, v)
           ON CONFLICT (fuente, metrica, anio) DO UPDATE SET valor = EXCLUDED.valor""",
        [fuente, [m for _, m in unicas], [a for a, _ in unicas], list(unicas.values())],
    )
    return len(unicas)
