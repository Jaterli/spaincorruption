"""Construcción del índice a partir de las noticias puntuadas.

Por periodo (mes o año):
  historias   nº de casos distintos (el mismo titular en varios medios cuenta una vez)
  carga       suma de la gravedad máxima de cada historia
  gravedad    gravedad media de las historias
  graves      historias con gravedad >= 8 (condenas)
  titulares   (solo GKG) titulares de medios españoles publicados en el periodo
  densidad    (solo GKG) carga por cada 10.000 titulares
  indice      densidad del periodo / densidad media de todos los periodos × 100
              (100 = nivel medio del histórico; 150 = un 50 % por encima).
              Sin GKG (otras fuentes, o antes de tener ficheros) se usa la carga absoluta.
  base        "titulares" o "casos": cómo se ha calculado el índice

Por qué por titulares: GDELT no recoge siempre la misma cantidad de prensa (en 2022, la
mitad de titulares que en 2024). Contando casos en bruto, un año con menos prensa
recogida parecería un año con menos corrupción. El GKG es la única fuente que dice
cuántos titulares hubo en total, así que con «todas» el índice usa solo el GKG si lo hay:
mezclar en el numerador los RSS (que solo existen desde que la app está en marcha)
inflaría los periodos recientes.
  parcial     True para el periodo en curso (mes o año aún sin terminar). No entra
              en la media de referencia: compararía un mes a medias con meses completos.
"""
from datetime import date
from statistics import mean

PERIODO_SQL = {"mes": "to_char(fecha, 'YYYY-MM')", "anio": "to_char(fecha, 'YYYY')"}


def _titulares(con, granularidad):
    per = PERIODO_SQL[granularidad].replace("fecha", "(momento AT TIME ZONE 'UTC')")
    filas = con.execute(f"""
        SELECT {per} AS periodo, SUM(total)::bigint AS titulares
        FROM gkg_ficheros WHERE estado = 'ok' AND total > 0 GROUP BY periodo
    """).fetchall()
    return {f["periodo"]: f["titulares"] for f in filas}


def serie(con, granularidad="mes", fuente=None):
    per = PERIODO_SQL[granularidad]
    titulares = _titulares(con, granularidad) if fuente in (None, "", "gkg") else {}
    if titulares:
        fuente = "gkg"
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
        d["gravedad"] = round(d["gravedad"], 2)
        if titulares:
            t = titulares.get(d["periodo"])
            d["titulares"] = t
            d["densidad"] = round(1e4 * d["carga"] / t, 3) if t else None
            d["base"] = "titulares"
        else:
            d["densidad"] = d["carga"]
            d["base"] = "casos"
    medida = [d for d in datos if d["densidad"] is not None]
    completos = [d["densidad"] for d in medida if not d["parcial"]] or [d["densidad"] for d in medida]
    base = (mean(completos) if completos else 0) or 1
    for d in datos:
        d["indice"] = round(100 * d["densidad"] / base, 1) if d["densidad"] is not None else None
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
