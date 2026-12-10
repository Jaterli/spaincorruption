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


def por_gobierno(con, fuente=None):
    """Índice medio de cada Gobierno: la carga de todos sus meses entre sus titulares (o, sin
    GKG, la carga media mensual), en la misma escala que la serie mensual (100 = media)."""
    from .gobiernos import GOBIERNOS, gobierno_del_mes

    datos = serie(con, "mes", fuente)
    medida = [d for d in datos if d["densidad"] is not None]
    completos = [d["densidad"] for d in medida if not d["parcial"]] or [d["densidad"] for d in medida]
    if not completos:
        return []
    base = mean(completos) or 1
    acum = {}
    for d in medida:
        g = gobierno_del_mes(d["periodo"])
        if not g:
            continue
        a = acum.setdefault(g["nombre"], {"carga": 0.0, "titulares": 0, "meses": [], "casos": 0, "parcial": False})
        a["carga"] += d["carga"]
        a["titulares"] += d.get("titulares") or 0
        a["casos"] += d["historias"]
        a["meses"].append(d["periodo"])
        a["parcial"] |= d["parcial"]
    filas = []
    for g in GOBIERNOS:
        a = acum.get(g["nombre"])
        if not a:
            continue
        if datos[0]["base"] == "titulares":
            densidad = 1e4 * a["carga"] / a["titulares"] if a["titulares"] else None
        else:
            densidad = a["carga"] / len(a["meses"])
        filas.append({
            **g, "primer_mes": a["meses"][0], "ultimo_mes": a["meses"][-1], "meses": len(a["meses"]),
            "casos": a["casos"], "parcial": a["parcial"],
            "indice": round(100 * densidad / base, 1) if densidad is not None else None,
        })
    return filas


def por_partido(con, granularidad="anio", fuente=None):
    """Por periodo: casos de corrupción y, de ellos, en cuántos aparece implicado cada partido
    (según el clasificador de IA, tabla casos_partido). Mismas noticias que el índice: con
    «todas», solo el GKG si lo hay."""
    per = PERIODO_SQL[granularidad]
    if fuente in (None, "", "gkg") and _titulares(con, granularidad):
        fuente = "gkg"
    filtro, args = ("AND fuente = %s", [fuente]) if fuente else ("", [])
    casos = f"""SELECT {per} AS periodo, historia FROM noticias
                WHERE relevante AND gravedad IS NOT NULL {filtro} GROUP BY 1, 2"""
    totales = con.execute(f"""
        SELECT h.periodo, COUNT(*)::int AS casos, COUNT(c.historia)::int AS clasificados
        FROM ({casos}) h LEFT JOIN casos_partido c USING (historia)
        GROUP BY 1 ORDER BY 1""", args).fetchall()
    partidos = con.execute(f"""
        SELECT h.periodo, p.partido, COUNT(*)::int AS casos
        FROM ({casos}) h JOIN casos_partido c USING (historia), unnest(c.partidos) AS p(partido)
        GROUP BY 1, 2""", args).fetchall()
    hoy = date.today()
    en_curso = hoy.strftime("%Y-%m") if granularidad == "mes" else str(hoy.year)
    filas = {t["periodo"]: {"periodo": t["periodo"], "casos": t["casos"], "clasificados": t["clasificados"],
                            "parcial": t["periodo"] >= en_curso, "partidos": {}} for t in totales}
    for p in partidos:
        filas[p["periodo"]]["partidos"][p["partido"]] = p["casos"]
    return list(filas.values())
