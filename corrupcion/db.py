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
-- Las noticias de un caso: «últimas noticias» y los titulares por redactar buscan casos
-- concretos (sin él, recorren toda la tabla). Las agregaciones de todo el histórico no lo usan
CREATE INDEX IF NOT EXISTS ix_noticias_historia ON noticias (historia) WHERE relevante;

-- Un mismo artículo con varias URLs (El Punt Avui, por ejemplo, publica cada artículo en
-- www., admin., arrel.…, y GDELT recoge cada una): se guarda una sola vez. La primera vez,
-- antes de crear el índice, se borran las copias que ya hubiera
DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_indexes WHERE indexname = 'ux_noticias_copias') THEN
        DELETE FROM noticias a USING noticias b
        WHERE a.id > b.id AND a.fecha = b.fecha AND a.medio = b.medio AND a.titulo = b.titulo;
        CREATE UNIQUE INDEX ux_noticias_copias ON noticias (fecha, medio, md5(titulo));
    END IF;
END $$;

-- Partidos implicados en cada caso, según el primer clasificador de IA (partidos.py). Ya no
-- se usa: ahora los da casos_ia. Se conserva como referencia.
-- partidos = '{}' cuando no se puede identificar ninguno; modelo = 'sin-cargo' si ni se preguntó
CREATE TABLE IF NOT EXISTS casos_partido (
    historia    TEXT PRIMARY KEY,
    partidos    TEXT[] NOT NULL DEFAULT '{}',
    modelo      TEXT NOT NULL,
    clasificado TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Resumen propio de cada caso reciente, redactado por IA (resumenes.py): la sección de
-- últimas noticias muestra este texto y cita los medios, en vez de copiar sus titulares
CREATE TABLE IF NOT EXISTS casos_resumen (
    historia  TEXT PRIMARY KEY,
    resumen   TEXT NOT NULL,
    gravedad  REAL,
    modelo    TEXT NOT NULL,
    creado    TIMESTAMPTZ NOT NULL DEFAULT now()
);

ALTER TABLE casos_resumen ADD COLUMN IF NOT EXISTS contexto TEXT;  -- ya no se usa (párrafo retirado)
-- Solo se publica lo que ha pasado la revisión automática. Lo que tenía contexto la pasó
ALTER TABLE casos_resumen ADD COLUMN IF NOT EXISTS revisado BOOLEAN;
UPDATE casos_resumen SET revisado = true WHERE revisado IS NULL AND contexto IS NOT NULL;

-- Id fijo de cada caso de la sección de últimas noticias (ancla /ultimas-noticias/#caso-<id>; las
-- antiguas páginas /caso/<titular>-<id>/ redirigen ahí). No cambia nunca: si dos casos se funden
-- al agrupar, los dos id apuntan a la misma historia y el más antiguo es el canónico.
-- oculto = retirado a petición (rectificación): sale de la sección
CREATE TABLE IF NOT EXISTS casos_pagina (
    id        TEXT PRIMARY KEY,
    historia  TEXT NOT NULL,
    creado    TIMESTAMPTZ NOT NULL DEFAULT now(),
    oculto    BOOLEAN NOT NULL DEFAULT false
);
CREATE INDEX IF NOT EXISTS ix_casos_pagina_historia ON casos_pagina (historia);

-- Clasificación de cada caso por IA (clasificador.py): si es corrupción en España, el tipo de
-- noticia, la fase y los partidos implicados. ultima = fecha de la noticia más reciente del caso
-- cuando se clasificó (si llegan noticias nuevas, se vuelve a clasificar)
CREATE TABLE IF NOT EXISTS casos_ia (
    historia    TEXT PRIMARY KEY,
    es          BOOLEAN NOT NULL,
    tipo        TEXT NOT NULL,
    fase        TEXT NOT NULL,
    partidos    TEXT[] NOT NULL DEFAULT '{}',
    modelo      TEXT NOT NULL,
    ultima      DATE,
    clasificado TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Quién acusa a quién en las acusaciones políticas (acusaciones.py): acusadores =
-- [{quien, partido, via}], origen = sus partidos, destino = partidos acusados.
-- ultima = la de casos_ia al analizarlo (si el caso se reclasifica, se vuelve a analizar)
CREATE TABLE IF NOT EXISTS casos_acusacion (
    historia    TEXT PRIMARY KEY,
    acusadores  JSONB NOT NULL DEFAULT '[]',
    origen      TEXT[] NOT NULL DEFAULT '{}',
    destino     TEXT[] NOT NULL DEFAULT '{}',
    modelo      TEXT NOT NULL,
    ultima      DATE,
    clasificado TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Notas de fuentes oficiales (oficiales.py): hoy, las noticias judiciales del CGPJ (titular y
-- extracto del RSS, que es lo que distribuye; el texto completo, enlazado). es/tipo/fase/partidos,
-- del clasificador con IA; historia = el caso de la prensa que cuenta lo mismo
CREATE TABLE IF NOT EXISTS notas_oficiales (
    id          BIGSERIAL PRIMARY KEY,
    fuente      TEXT NOT NULL,
    url         TEXT UNIQUE NOT NULL,
    titulo      TEXT NOT NULL,
    extracto    TEXT,
    fecha       TIMESTAMPTZ NOT NULL,
    organo      TEXT,
    es          BOOLEAN,
    tipo        TEXT,
    fase        TEXT,
    partidos    TEXT[],
    modelo      TEXT,
    clasificado TIMESTAMPTZ,
    historia    TEXT
);
CREATE INDEX IF NOT EXISTS ix_notas_oficiales_fecha ON notas_oficiales (fecha DESC) WHERE es;

-- Noticias tal como cuentan en el índice: las reglas (puntuacion.py) deciden qué titulares
-- hablan de corrupción y la IA (casos_ia) juzga el caso. Cuentan los hechos (gravedad por la
-- fase, +1 por alto cargo y +1 por millones, como en las reglas) y las acusaciones políticas
-- (gravedad 1); las absoluciones y los archivos valen 2. Las opiniones, lo de otro tipo y lo
-- que no es corrupción en España no cuentan. Los casos aún sin clasificar conservan la
-- gravedad de las reglas. partidos: solo en los hechos (acusar no implica al acusado)
CREATE OR REPLACE VIEW noticias_eval AS
SELECT n.id, n.url, n.titulo, n.resumen, n.fecha, n.medio, n.idioma, n.fuente, n.historia,
       n.motivo, n.puntuador,
       n.relevante AND (i.historia IS NULL OR (i.es AND i.tipo IN ('hecho', 'acusacion'))) AS relevante,
       (CASE WHEN i.historia IS NULL THEN n.gravedad
             WHEN NOT i.es OR i.tipo NOT IN ('hecho', 'acusacion') THEN NULL
             WHEN i.tipo = 'acusacion' THEN 1
             WHEN i.fase IN ('absolucion', 'archivo') THEN 2
             ELSE LEAST(10, CASE i.fase WHEN 'sospecha' THEN 2 WHEN 'denuncia' THEN 3
                                        WHEN 'investigacion' THEN 4 WHEN 'imputacion' THEN 5
                                        WHEN 'procesamiento' THEN 6 WHEN 'juicio' THEN 7
                                        WHEN 'condena' THEN 8 WHEN 'firme' THEN 9 ELSE 1 END
                            + (n.motivo LIKE '%alto cargo%')::int
                            + (n.motivo LIKE '%grandes cantidades%')::int)
        END)::real AS gravedad,
       CASE WHEN i.historia IS NULL THEN n.fase
            WHEN i.tipo = 'acusacion' THEN 'acusación política'
            ELSE CASE i.fase WHEN 'ninguna' THEN 'mención' WHEN 'investigacion' THEN 'investigación'
                             WHEN 'imputacion' THEN 'imputación' WHEN 'firme' THEN 'sentencia firme'
                             WHEN 'absolucion' THEN 'absolución' ELSE i.fase END
       END AS fase,
       i.tipo,
       CASE WHEN i.es AND i.tipo = 'hecho' THEN i.partidos END AS partidos
FROM noticias n LEFT JOIN casos_ia i USING (historia);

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

-- Ficheros GKG de GDELT ya procesados (uno cada 15 min), con los recuentos de medios
-- españoles para la serie de cobertura. estado: ok | falta (GDELT no lo publicó)
CREATE TABLE IF NOT EXISTS gkg_ficheros (
    momento     TIMESTAMPTZ PRIMARY KEY,
    estado      TEXT NOT NULL,
    total       INTEGER,
    corrupcion  INTEGER,
    suma_tono   DOUBLE PRECISION,
    noticias    INTEGER,
    procesado   TIMESTAMPTZ NOT NULL DEFAULT now()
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


def _sin_repetidas(noticias):
    """Quita del lote las URLs repetidas y las copias (mismo medio, día y titular).
    ON CONFLICT cubre lo que ya está en la tabla; esto, lo repetido dentro del propio lote."""
    urls, copias, unicas = set(), set(), []
    for n in noticias:
        copia = (str(n["fecha"]), n["medio"], n["titulo"])
        if n["url"] in urls or (n["medio"] is not None and copia in copias):
            continue
        urls.add(n["url"])
        copias.add(copia)
        unicas.append(n)
    return unicas


def insertar_noticias(con, noticias):
    """Inserta noticias nuevas (ignora URLs repetidas). Devuelve cuántas se añadieron."""
    if not noticias:
        return 0
    noticias = _sin_repetidas(noticias)
    cols = ["url", "titulo", "resumen", "fecha", "medio", "idioma", "fuente", "historia"]
    arrays = [[n[c] for n in noticias] for c in cols]
    cur = con.execute(
        """INSERT INTO noticias (url, titulo, resumen, fecha, medio, idioma, fuente, historia)
           SELECT u, t, r, f::date, m, i, fu, h
           FROM unnest(%s::text[], %s::text[], %s::text[], %s::text[],
                       %s::text[], %s::text[], %s::text[], %s::text[])
                AS x(u, t, r, f, m, i, fu, h)
           ON CONFLICT DO NOTHING""",
        arrays,
    )
    return cur.rowcount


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


def guardar_fichero_gkg(con, momento, estado, est=None, noticias=0):
    est = est or {}
    con.execute(
        """INSERT INTO gkg_ficheros (momento, estado, total, corrupcion, suma_tono, noticias)
           VALUES (%s, %s, %s, %s, %s, %s)
           ON CONFLICT (momento) DO UPDATE SET estado = EXCLUDED.estado, total = EXCLUDED.total,
               corrupcion = EXCLUDED.corrupcion, suma_tono = EXCLUDED.suma_tono,
               noticias = EXCLUDED.noticias, procesado = now()""",
        (momento, estado, est.get("total"), est.get("corrupcion"), est.get("suma_tono"), noticias),
    )


def guardar_ficheros_gkg(con, filas):
    """Lote de ficheros de 15 min del histórico: (momento, total, corrupcion, suma_tono, noticias).
    Sobrescribe los que ya estén: mismos datos y mismo criterio que el día a día, y así
    repetir la importación aplica los cambios del filtro de corrupción."""
    if not filas:
        return
    m, t, c, s, n = (list(x) for x in zip(*filas))
    con.execute(
        """INSERT INTO gkg_ficheros (momento, estado, total, corrupcion, suma_tono, noticias)
           SELECT m, 'ok', t, c, s, n
           FROM unnest(%s::timestamptz[], %s::int[], %s::int[], %s::float8[], %s::int[])
                AS x(m, t, c, s, n)
           ON CONFLICT (momento) DO UPDATE SET estado = 'ok', total = EXCLUDED.total,
               corrupcion = EXCLUDED.corrupcion, suma_tono = EXCLUDED.suma_tono,
               noticias = EXCLUDED.noticias, procesado = now()""",
        [m, t, c, s, n],
    )


def insertar_noticias_puntuadas(con, noticias):
    """Como insertar_noticias, pero con la puntuación ya calculada (keywords)."""
    if not noticias:
        return 0
    unicas = _sin_repetidas(noticias)
    cols = ["url", "titulo", "fecha", "medio", "idioma", "historia", "fase", "motivo"]
    arrays = [[n[c] for n in unicas] for c in cols]
    arrays += [[bool(n["relevante"]) for n in unicas], [n["gravedad"] for n in unicas]]
    cur = con.execute(
        """INSERT INTO noticias (url, titulo, fecha, medio, idioma, historia, fase, motivo,
                                 relevante, gravedad, fuente, puntuador)
           SELECT u, t, f::date, m, i, h, fa, mo, r, g, 'gkg', 'keywords'
           FROM unnest(%s::text[], %s::text[], %s::text[], %s::text[], %s::text[], %s::text[],
                       %s::text[], %s::text[], %s::boolean[], %s::real[])
                AS x(u, t, f, m, i, h, fa, mo, r, g)
           ON CONFLICT DO NOTHING""",
        arrays,
    )
    return cur.rowcount


def recalcular_serie_gkg(con, dias):
    """Serie diaria de cobertura a partir de los ficheros GKG de esos días (fechas UTC):
       volumen = % de titulares de medios españoles que tratan de corrupción
       tono    = tono medio (de GDELT) de esos artículos"""
    if not dias:
        return
    con.execute(
        """INSERT INTO gdelt_serie (fecha, metrica, valor)
           SELECT d.fecha, m.metrica,
                  CASE m.metrica
                       WHEN 'volumen' THEN 100.0 * d.corrupcion / NULLIF(d.total, 0)
                       ELSE d.suma_tono / NULLIF(d.corrupcion, 0) END
           FROM (SELECT (momento AT TIME ZONE 'UTC')::date AS fecha, SUM(total) AS total,
                        SUM(corrupcion) AS corrupcion, SUM(suma_tono) AS suma_tono
                 FROM gkg_ficheros
                 WHERE estado = 'ok' AND (momento AT TIME ZONE 'UTC')::date = ANY(%s::date[])
                 GROUP BY 1) d
           CROSS JOIN (VALUES ('volumen'), ('tono')) AS m(metrica)
           ON CONFLICT (fecha, metrica) DO UPDATE SET valor = EXCLUDED.valor""",
        [sorted({str(x) for x in dias})],
    )
