import sqlite3
from contextlib import contextmanager

from .config import DB_PATH

ESQUEMA = """
CREATE TABLE IF NOT EXISTS noticias (
    id          INTEGER PRIMARY KEY,
    url         TEXT UNIQUE NOT NULL,
    titulo      TEXT NOT NULL,
    resumen     TEXT,
    fecha       TEXT NOT NULL,          -- YYYY-MM-DD
    medio       TEXT,
    idioma      TEXT,
    fuente      TEXT NOT NULL,          -- gdelt | guardian
    historia    TEXT NOT NULL,          -- clave para agrupar el mismo titular en varios medios
    relevante   INTEGER,                -- 1/0, NULL = sin puntuar
    gravedad    REAL,                   -- 1..10
    fase        TEXT,
    motivo      TEXT,
    puntuador   TEXT
);
CREATE INDEX IF NOT EXISTS ix_noticias_fecha ON noticias(fecha);
CREATE INDEX IF NOT EXISTS ix_noticias_historia ON noticias(historia);

-- Estado de las actualizaciones automáticas (clave/valor)
CREATE TABLE IF NOT EXISTS meta (
    clave TEXT PRIMARY KEY,
    valor TEXT
);

-- Serie diaria de GDELT: % de la cobertura monitorizada que trata corrupción y tono medio
CREATE TABLE IF NOT EXISTS gdelt_serie (
    fecha    TEXT NOT NULL,
    metrica  TEXT NOT NULL,             -- volumen | tono
    valor    REAL,
    PRIMARY KEY (fecha, metrica)
);
"""


def conectar():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(DB_PATH, timeout=30, check_same_thread=False)
    con.row_factory = sqlite3.Row
    # WAL: la web puede leer mientras la actualización diaria escribe
    con.execute("PRAGMA journal_mode=WAL")
    con.execute("PRAGMA busy_timeout=30000")
    con.executescript(ESQUEMA)
    return con


@contextmanager
def conexion():
    con = conectar()
    try:
        yield con
        con.commit()
    finally:
        con.close()


def insertar_noticias(con, noticias):
    """Inserta noticias nuevas (ignora URLs repetidas). Devuelve cuántas se añadieron."""
    antes = con.total_changes
    con.executemany(
        """INSERT OR IGNORE INTO noticias
           (url, titulo, resumen, fecha, medio, idioma, fuente, historia)
           VALUES (:url, :titulo, :resumen, :fecha, :medio, :idioma, :fuente, :historia)""",
        noticias,
    )
    return con.total_changes - antes


def leer_meta(con, clave, defecto=None):
    fila = con.execute("SELECT valor FROM meta WHERE clave = ?", (clave,)).fetchone()
    return fila["valor"] if fila else defecto


def guardar_meta(con, clave, valor):
    con.execute("INSERT OR REPLACE INTO meta (clave, valor) VALUES (?, ?)", (clave, str(valor)))
