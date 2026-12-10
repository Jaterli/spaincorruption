"""Últimas noticias: los casos de los últimos días con su resumen propio (resumenes.py), su
fase, los partidos implicados y los medios que los publicaron, con enlace a cada noticia.
Lo usan la API (/api/ultimas), la página /ultimas-noticias/ y su feed RSS."""
from .resumenes import DIAS, GRAVEDAD_MINIMA, MEDIOS_MINIMOS

ORDEN = {
    "recientes": "c.ultima DESC, c.medios DESC, c.gravedad DESC",
    "difundidos": "c.medios DESC, c.ultima DESC, c.gravedad DESC",
}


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
        )
        SELECT left(md5(c.historia), 10) AS id, r.resumen, c.gravedad, c.primera, c.ultima, c.noticias,
               c.medios, f.fase, COALESCE(p.partidos, '{{}}') AS partidos, e.lista AS enlaces
        FROM c JOIN casos_resumen r USING (historia) JOIN fase f USING (historia)
        JOIN enlaces e USING (historia) LEFT JOIN casos_partido p USING (historia)
        WHERE c.gravedad >= %(grav)s OR c.medios >= %(medios)s
        ORDER BY {ORDEN[orden]}, c.historia
        LIMIT %(limite)s""", {"dias": dias, "grav": GRAVEDAD_MINIMA, "medios": MEDIOS_MINIMOS, "limite": limite}).fetchall()
    return [dict(f) for f in filas]
