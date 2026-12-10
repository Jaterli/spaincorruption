"""Últimas noticias y páginas de caso: los casos con su resumen propio (resumenes.py), su fase,
los partidos implicados y los medios que los publicaron, con enlace a cada noticia.
Lo usan la API (/api/ultimas), /ultimas-noticias/, su feed RSS y /caso/<titular>-<id>/."""
from .resumenes import DIAS, GRAVEDAD_MINIMA, MEDIOS_MINIMOS
from .texto import normalizar

ORDEN = {
    "recientes": "c.ultima DESC, c.medios DESC, c.gravedad DESC",
    "difundidos": "c.medios DESC, c.ultima DESC, c.gravedad DESC",
}

# Id canónico de cada historia (el de su página más antigua) y si está retirada
_PAGINAS = """
    SELECT historia, (array_agg(id ORDER BY creado, id))[1] AS id, bool_or(oculto) AS oculto
    FROM casos_pagina GROUP BY historia"""


def slug(texto, palabras=9):
    """«La Audiencia imputa a Zapatero por blanqueo» → «audiencia-imputa-zapatero-blanqueo»"""
    vacias = {"el", "la", "los", "las", "un", "una", "de", "del", "al", "a", "en", "y", "o", "por", "para", "con", "que", "se", "su", "sus"}
    ps = [p for p in normalizar(texto).split() if p not in vacias]
    return "-".join(ps[:palabras]) or "caso"


def url_caso(c):
    return f"/caso/{slug(c['resumen'])}-{c['id']}/"


def casos(con, orden="recientes", limite=60, dias=DIAS):
    filas = con.execute(f"""
        WITH recientes AS (
            SELECT DISTINCT historia FROM noticias WHERE relevante AND fecha >= current_date - %(dias)s::int
        ), n AS (
            SELECT n.* FROM noticias n JOIN recientes USING (historia) WHERE n.relevante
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
        JOIN enlaces e USING (historia) JOIN pg USING (historia) LEFT JOIN casos_partido p USING (historia)
        WHERE (c.gravedad >= %(grav)s OR c.medios >= %(medios)s) AND NOT pg.oculto
          AND r.contexto IS NOT NULL  -- solo lo que ha pasado la revisión
        ORDER BY {ORDEN[orden]}, c.historia
        LIMIT %(limite)s""", {"dias": dias, "grav": GRAVEDAD_MINIMA, "medios": MEDIOS_MINIMOS, "limite": limite}).fetchall()
    out = [dict(f) for f in filas]
    for c in out:
        c["url"] = url_caso(c)
    return out


def caso(con, id_):
    """Ficha de un caso por el id de su página. None si no existe; {"oculto": True} si se retiró;
    "id" es el canónico (si no coincide con id_, la página debe redirigir)."""
    pg = con.execute(f"""
        WITH pg AS ({_PAGINAS})
        SELECT pg.* FROM pg JOIN casos_pagina p USING (historia) WHERE p.id = %s""", [id_]).fetchone()
    if not pg:
        return None
    if pg["oculto"]:
        return {"oculto": True, "id": pg["id"]}
    f = con.execute("""
        WITH n AS (SELECT * FROM noticias WHERE historia = %(h)s AND relevante)
        SELECT r.resumen, r.contexto, (SELECT MAX(gravedad) FROM n) AS gravedad,
               (SELECT MIN(fecha) FROM n) AS primera, (SELECT MAX(fecha) FROM n) AS ultima,
               (SELECT COUNT(DISTINCT medio)::int FROM n) AS medios,
               (SELECT fase FROM n ORDER BY gravedad DESC, fecha LIMIT 1) AS fase,
               COALESCE((SELECT partidos FROM casos_partido WHERE historia = %(h)s), '{}') AS partidos,
               (SELECT json_agg(json_build_object('medio', medio, 'url', url, 'fecha', fecha) ORDER BY fecha, medio)
                FROM (SELECT DISTINCT ON (medio) medio, url, fecha FROM n WHERE medio IS NOT NULL
                      ORDER BY medio, fecha) x) AS enlaces
        FROM casos_resumen r WHERE r.historia = %(h)s AND r.contexto IS NOT NULL""", {"h": pg["historia"]}).fetchone()
    if not f or f["ultima"] is None:
        return None  # sin noticias de corrupción (p. ej. tras cambiar el filtro)
    c = {**dict(f), "id": pg["id"], "oculto": False, "enlaces": f["enlaces"] or []}
    c["url"] = url_caso(c)
    return c


def paginas(con):
    """Todas las páginas de caso publicables (canónicas y no retiradas), para el sitemap"""
    filas = con.execute(f"""
        WITH pg AS ({_PAGINAS})
        SELECT pg.id, r.resumen, MAX(n.fecha) AS ultima
        FROM pg JOIN casos_resumen r USING (historia) JOIN noticias n ON n.historia = pg.historia AND n.relevante
        WHERE NOT pg.oculto AND r.contexto IS NOT NULL GROUP BY pg.id, r.resumen ORDER BY ultima DESC""").fetchall()
    return [{**dict(f), "url": url_caso(f)} for f in filas]
