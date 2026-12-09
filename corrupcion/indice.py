"""Construcción del índice a partir de las noticias puntuadas.

Por periodo (mes o año):
  historias   nº de casos distintos (el mismo titular en varios medios cuenta una vez)
  carga       suma de la gravedad máxima de cada historia
  gravedad    gravedad media de las historias
  graves      historias con gravedad >= 8 (condenas)
  indice      carga del periodo / carga media de todos los periodos × 100
              (100 = nivel medio del histórico; 150 = un 50 % por encima)
"""
from statistics import mean

PERIODO_SQL = {"mes": "to_char(fecha, 'YYYY-MM')", "anio": "to_char(fecha, 'YYYY')"}


def serie(con, granularidad="mes", fuente=None):
    per = PERIODO_SQL[granularidad]
    filtro, args = "", []
    if fuente:
        filtro, args = "AND fuente = %s", [fuente]
    filas = con.execute(f"""
        WITH h AS (
            SELECT {per} AS periodo, historia, MAX(gravedad) AS g, COUNT(*) AS n
            FROM noticias
            WHERE relevante AND gravedad IS NOT NULL {filtro}
            GROUP BY periodo, historia
        )
        SELECT periodo, COUNT(*)::int AS historias, SUM(n)::int AS noticias,
               SUM(g)::float8 AS carga, AVG(g)::float8 AS gravedad,
               (COUNT(*) FILTER (WHERE g >= 8))::int AS graves
        FROM h GROUP BY periodo ORDER BY periodo
    """, args).fetchall()
    datos = [dict(f) for f in filas]
    if not datos:
        return []
    base = mean(d["carga"] for d in datos) or 1
    for d in datos:
        d["indice"] = round(100 * d["carga"] / base, 1)
        d["gravedad"] = round(d["gravedad"], 2)
    return datos


def cobertura(con, granularidad="mes"):
    per = PERIODO_SQL[granularidad]
    filas = con.execute(f"""
        SELECT {per} AS periodo,
               AVG(valor) FILTER (WHERE metrica = 'volumen') AS volumen,
               AVG(valor) FILTER (WHERE metrica = 'tono') AS tono
        FROM gdelt_serie GROUP BY periodo ORDER BY periodo
    """).fetchall()
    return [{"periodo": f["periodo"],
             "volumen": round(f["volumen"], 4) if f["volumen"] is not None else None,
             "tono": round(f["tono"], 3) if f["tono"] is not None else None} for f in filas]
