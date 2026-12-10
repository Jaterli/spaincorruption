"""Construcción del índice a partir de las noticias puntuadas.

Por periodo (mes o año):
  historias   nº de casos distintos (el mismo titular en varios medios cuenta una vez)
  carga       suma de la gravedad máxima de cada historia
  gravedad    gravedad media de las historias
  graves      historias con gravedad >= 8 (condenas)
  indice      carga del periodo / carga media de todos los periodos × 100
              (100 = nivel medio del histórico; 150 = un 50 % por encima)
  parcial     True para el periodo en curso (mes o año aún sin terminar). No entra
              en la media de referencia: compararía un mes a medias con meses completos.
"""
from datetime import date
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
    hoy = date.today()
    en_curso = hoy.strftime("%Y-%m") if granularidad == "mes" else str(hoy.year)
    for d in datos:
        d["parcial"] = d["periodo"] >= en_curso
    completos = [d["carga"] for d in datos if not d["parcial"]] or [d["carga"] for d in datos]
    base = mean(completos) or 1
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


def contraste(con, fuente_noticias=None):
    """Series anuales para comparar el índice de noticias con datos oficiales."""
    noticias = {int(d["periodo"]): d for d in serie(con, "anio", fuente_noticias)}
    externas = {}
    for f in con.execute("SELECT fuente, metrica, anio, valor FROM series_anuales"):
        externas.setdefault(f["anio"], {})[f"{f['fuente']}_{f['metrica']}"] = f["valor"]
    anios = sorted(set(noticias) | set(externas))
    filas = []
    for a in anios:
        n = noticias.get(a, {})
        if n.get("parcial"):
            n = {}  # año en curso: no comparable con años completos
        e = externas.get(a, {})
        filas.append({
            "periodo": str(a),
            "indice": n.get("indice"),
            "casos": n.get("historias"),
            "procesados": e.get("cgpj_procesados"),
            "condenas": e.get("cgpj_condenas"),
            "absoluciones": e.get("cgpj_absoluciones"),
            "ipc": e.get("ipc_ipc"),
            "wgi": e.get("bancomundial_wgi"),
        })
    return filas
