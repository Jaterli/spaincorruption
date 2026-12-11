"""Últimas noticias: los casos de los últimos días con su titular propio (resumenes.py), su fase,
los partidos implicados y los medios que los publicaron, con enlace a cada noticia.
Lo usan la API (/api/ultimas), la página /ultimas-noticias/ y su feed RSS."""
from .resumenes import DIAS, GRAVEDAD_MINIMA, MEDIOS_MINIMOS

ORDEN = {
    "recientes": "c.ultima DESC, c.medios DESC, c.gravedad DESC",
    "difundidos": "c.medios DESC, c.ultima DESC, c.gravedad DESC",
}

# Id canónico de cada historia (el de su página más antigua) y si está retirada
_PAGINAS = """
    SELECT historia, (array_agg(id ORDER BY creado, id))[1] AS id, bool_or(oculto) AS oculto
    FROM casos_pagina GROUP BY historia"""


def url_caso(c):
    """Cada caso es un ancla de la sección (no tiene página propia: solo tenemos los titulares)"""
    return f"/ultimas-noticias/#caso-{c['id']}"


def casos(con, orden="recientes", limite=60, dias=DIAS):
    filas = con.execute(f"""
        WITH recientes AS (
            SELECT DISTINCT historia FROM noticias_eval WHERE relevante AND fecha >= current_date - %(dias)s::int
        ), n AS (
            SELECT n.* FROM noticias_eval n JOIN recientes USING (historia) WHERE n.relevante
        ), c AS (
            SELECT historia, MAX(gravedad) AS gravedad, MIN(fecha) AS primera, MAX(fecha) AS ultima,
                   COUNT(*)::int AS noticias, COUNT(DISTINCT medio)::int AS medios
            FROM n GROUP BY historia
        ), fase AS (
            SELECT DISTINCT ON (historia) historia, fase FROM n ORDER BY historia, gravedad DESC, fecha
        ), enlaces AS (
            -- Una noticia por medio (la primera que publicó), para citarlos a todos
            SELECT historia, json_agg(json_build_object('medio', medio, 'url', url) ORDER BY fecha, medio) AS lista
            FROM (SELECT DISTINCT ON (historia, medio) historia, medio, url, fecha FROM n
                  WHERE medio IS NOT NULL ORDER BY historia, medio, fecha) x
            GROUP BY historia
        ), pg AS ({_PAGINAS})
        SELECT pg.id, r.resumen, c.gravedad, c.primera, c.ultima, c.noticias,
               c.medios, f.fase, COALESCE(p.partidos, '{{}}') AS partidos, e.lista AS enlaces
        FROM c JOIN casos_resumen r USING (historia) JOIN fase f USING (historia)
        JOIN enlaces e USING (historia) JOIN pg USING (historia) LEFT JOIN (SELECT historia, partidos FROM casos_ia WHERE es AND tipo = 'hecho') p USING (historia)
        WHERE (c.gravedad >= %(grav)s OR c.medios >= %(medios)s) AND NOT pg.oculto
          AND r.revisado  -- solo lo que ha pasado la revisión
        ORDER BY {ORDEN[orden]}, c.historia
        LIMIT %(limite)s""", {"dias": dias, "grav": GRAVEDAD_MINIMA, "medios": MEDIOS_MINIMOS, "limite": limite}).fetchall()
    out = [dict(f) for f in filas]
    for c in out:
        c["url"] = url_caso(c)
    return out


def id_canonico(con, id_):
    """Id canónico del caso de un id (los de casos fundidos apuntan al más antiguo). None si no
    existe o está retirado. Para redirigir las antiguas páginas /caso/<titular>-<id>/"""
    fila = con.execute(f"""
        WITH pg AS ({_PAGINAS})
        SELECT pg.id, pg.oculto FROM pg JOIN casos_pagina p USING (historia) WHERE p.id = %s""", [id_]).fetchone()
    return fila["id"] if fila and not fila["oculto"] else None
