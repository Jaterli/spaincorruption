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
            FROM noticias_eval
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
    """Por periodo: casos de corrupción probados en hechos (no acusaciones ni opiniones) y, de
    ellos, en cuántos aparece implicado cada partido, según el clasificador de IA (casos_ia).
    casos incluye los aún sin clasificar; clasificados, solo los hechos ya clasificados.
    Mismas noticias que el índice: con «todas», solo el GKG si lo hay."""
    per = PERIODO_SQL[granularidad]
    if fuente in (None, "", "gkg") and _titulares(con, granularidad):
        fuente = "gkg"
    filtro, args = ("AND fuente = %s", [fuente]) if fuente else ("", [])
    casos = f"""SELECT {per} AS periodo, historia FROM noticias_eval
                WHERE relevante AND gravedad IS NOT NULL {filtro} GROUP BY 1, 2"""
    totales = con.execute(f"""
        SELECT h.periodo, (COUNT(*) FILTER (WHERE c.historia IS NULL OR c.tipo = 'hecho'))::int AS casos,
               (COUNT(*) FILTER (WHERE c.tipo = 'hecho'))::int AS clasificados
        FROM ({casos}) h LEFT JOIN casos_ia c USING (historia)
        GROUP BY 1 ORDER BY 1""", args).fetchall()
    partidos = con.execute(f"""
        SELECT h.periodo, p.partido, COUNT(*)::int AS casos
        FROM ({casos}) h JOIN casos_ia c USING (historia), unnest(c.partidos) AS p(partido)
        WHERE c.es AND c.tipo = 'hecho'
        GROUP BY 1, 2""", args).fetchall()
    hoy = date.today()
    en_curso = hoy.strftime("%Y-%m") if granularidad == "mes" else str(hoy.year)
    filas = {t["periodo"]: {"periodo": t["periodo"], "casos": t["casos"], "clasificados": t["clasificados"],
                            "parcial": t["periodo"] >= en_curso, "partidos": {}} for t in totales}
    for p in partidos:
        filas[p["periodo"]]["partidos"][p["partido"]] = p["casos"]
    return list(filas.values())


def por_medio(con, minimo=300):
    """Enfoque de cada medio: qué parte de sus noticias de corrupción implica a cada partido,
    frente a lo que cabría esperar si en los mismos meses hubiera publicado lo mismo que la
    media de la prensa (así no cuenta cuándo empezó a recogerlo GDELT ni quién gobernaba).

      obs, esp   % observado y esperado de noticias del medio con el partido implicado
      delta      obs - esp, en puntos; margen: semiamplitud del intervalo del 95 %
      inclinacion  delta(PP) - delta(PSOE): positiva = carga más sobre el PP

    Solo GKG (el medio es el dominio) y medios con al menos `minimo` noticias."""
    base = """
        WITH n AS (
            SELECT lower(regexp_replace(n.medio, '^www\\.', '')) AS medio,
                   to_char(n.fecha, 'YYYY-MM') AS mes, n.partidos
            FROM noticias_eval n
            WHERE n.relevante AND n.partidos IS NOT NULL AND n.fuente = 'gkg' AND n.medio IS NOT NULL)"""
    total = con.execute(base + " SELECT count(*) AS n FROM n").fetchone()["n"]
    if not total:
        return {"minimo": minimo, "partidos": [], "medios": []}
    # Partidos con presencia suficiente (al menos el 0,5 % de las noticias)
    filas = con.execute(base + """
        SELECT p AS partido, count(*) AS n FROM n, unnest(n.partidos) AS p
        WHERE p <> 'Otro' GROUP BY 1 ORDER BY 2 DESC""").fetchall()
    partidos = [f["partido"] for f in filas if f["n"] >= 0.005 * total]
    por_partido = con.execute(base + """,
        p AS (SELECT unnest(%(partidos)s::text[]) AS partido),
        mes AS (SELECT n.mes, p.partido, avg((p.partido = ANY(n.partidos))::int) AS cuota
                FROM n CROSS JOIN p GROUP BY 1, 2),
        med AS (SELECT medio FROM n GROUP BY 1 HAVING count(*) >= %(minimo)s)
        SELECT n.medio, p.partido, count(*)::int AS noticias,
               avg((p.partido = ANY(n.partidos))::int) AS obs, avg(m.cuota) AS esp
        FROM n JOIN med USING (medio) CROSS JOIN p
             JOIN mes m ON m.mes = n.mes AND m.partido = p.partido
        GROUP BY 1, 2""", {"partidos": partidos, "minimo": minimo}).fetchall()
    # Eje PP-PSOE: por noticia d = [PP] - [PSOE]; su media menos la esperada, con error típico
    eje = con.execute(base + """,
        d AS (SELECT medio, mes, ('PP' = ANY(partidos))::int - ('PSOE' = ANY(partidos))::int AS d FROM n),
        mes AS (SELECT mes, avg(d) AS esp FROM d GROUP BY 1)
        SELECT medio, count(*)::int AS noticias, avg(d.d) - avg(m.esp) AS inclinacion,
               stddev_samp(d.d) / sqrt(count(*)) AS error
        FROM d JOIN mes m USING (mes) GROUP BY 1 HAVING count(*) >= %(minimo)s""",
        {"minimo": minimo}).fetchall()
    medios = {e["medio"]: {"medio": e["medio"], "noticias": e["noticias"],
                           "inclinacion": round(100 * e["inclinacion"], 1),
                           "margen": round(196 * (e["error"] or 0), 1), "partidos": {}} for e in eje}
    for f in por_partido:
        obs, esp, n = float(f["obs"]), float(f["esp"]), f["noticias"]
        margen = 196 * (max(esp * (1 - esp), 1e-6) / n) ** 0.5
        medios[f["medio"]]["partidos"][f["partido"]] = {
            "obs": round(100 * obs, 1), "esp": round(100 * esp, 1),
            "delta": round(100 * (obs - esp), 1), "margen": round(margen, 1)}
    lista = sorted(medios.values(), key=lambda m: -m["noticias"])
    return {"minimo": minimo, "partidos": partidos, "medios": lista}


# --- Página /partidos/ -----------------------------------------------------------------------
# Solo hechos (pasos judiciales, policiales, fiscales...) clasificados por la IA: ni acusaciones
# ni opiniones. Mismas noticias que el índice (GKG, que es el que tiene denominador).
# Grupos de fase, de menos a más avanzada; «cerrado» = absolución o archivo
GRUPOS_FASE = {
    "ninguna": "indicios", "sospecha": "indicios", "denuncia": "indicios", "investigacion": "investigacion",
    "imputacion": "imputacion", "procesamiento": "imputacion", "juicio": "juicio",
    "condena": "condena", "firme": "condena", "absolucion": "cerrado", "archivo": "cerrado",
}
ORDEN_FASES = ["indicios", "investigacion", "imputacion", "juicio", "condena", "cerrado"]

_HECHOS = """
    SELECT to_char(n.fecha, 'YYYY-MM') AS mes, n.historia, i.fase, i.partidos
    FROM noticias n JOIN casos_ia i USING (historia)
    WHERE n.relevante AND n.fuente = 'gkg' AND i.es AND i.tipo = 'hecho'
    GROUP BY 1, 2, 3, 4"""


def partidos_detalle(con):
    """Todo lo de la página de partidos, en una sola lectura de los hechos:
      serie      por mes: hechos, titulares del GKG y casos con cada partido
      fases      por partido: casos (distintos) en cada grupo de fase
      gobiernos  por Gobierno: hechos y casos con cada partido
      partidos   por partido: casos y acusaciones políticas recibidas (página /acusaciones/)"""
    from collections import Counter, defaultdict
    from . import acusaciones
    from .gobiernos import GOBIERNOS, gobierno_del_mes

    titulares = _titulares(con, "mes")
    meses = defaultdict(lambda: {"hechos": 0, "partidos": Counter()})
    casos = {}
    gob = defaultdict(lambda: {"hechos": set(), "partidos": defaultdict(set)})
    for f in con.execute(_HECHOS):
        m = meses[f["mes"]]
        m["hechos"] += 1
        m["partidos"].update(f["partidos"])
        casos[f["historia"]] = (f["fase"], f["partidos"])
        g = gobierno_del_mes(f["mes"])
        if g:
            gob[g["nombre"]]["hechos"].add(f["historia"])
            for p in f["partidos"]:
                gob[g["nombre"]]["partidos"][p].add(f["historia"])
    fases = defaultdict(Counter)
    por_partido = Counter()
    for fase, partidos in casos.values():
        for p in partidos:
            fases[p][GRUPOS_FASE.get(fase, "indicios")] += 1
            por_partido[p] += 1
    hoy = date.today().strftime("%Y-%m")
    recibidas = acusaciones.resumen(con)["recibidas"]
    return {
        "serie": [{"periodo": p, "titulares": titulares.get(p), "hechos": meses[p]["hechos"],
                   "partidos": dict(meses[p]["partidos"]), "parcial": p >= hoy} for p in sorted(meses)],
        "orden_fases": ORDEN_FASES,
        "fases": {p: dict(c) for p, c in fases.items()},
        "gobiernos": [{"nombre": g["nombre"], "partidos": g["partidos"], "desde": g["desde"], "hasta": g["hasta"],
                       "hechos": len(gob[g["nombre"]]["hechos"]),
                       "casos": {p: len(s) for p, s in gob[g["nombre"]]["partidos"].items()}}
                      for g in GOBIERNOS if g["nombre"] in gob],
        "partidos": [{"partido": p, "casos": n, "acusaciones": recibidas.get(p, 0)} for p, n in por_partido.most_common()],
        "total_hechos": len(casos),
    }


ORDEN_CASOS = {"difundidos": "k.medios DESC, k.ultima DESC", "recientes": "k.ultima DESC, k.medios DESC",
               "graves": "c.gravedad DESC, k.medios DESC, k.ultima DESC"}


def casos_de_partido(con, partido, orden="difundidos", anio=None, desde=0, limite=20):
    """Casos (hechos) con el partido implicado: un titular por caso, con su fase y cuántos
    medios lo publicaron"""
    filtro, args = "", {"p": partido, "desde": desde, "limite": limite}
    if anio:
        filtro = "AND extract(year FROM n.fecha) = %(anio)s"
        args["anio"] = anio
    return con.execute(f"""
        WITH n AS (
            SELECT n.* FROM noticias_eval n JOIN casos_ia i USING (historia)
            WHERE n.relevante AND n.fuente = 'gkg' AND i.es AND i.tipo = 'hecho' AND %(p)s = ANY(i.partidos) {filtro}
        ), c AS (
            SELECT DISTINCT ON (historia) historia, titulo, url, medio, fecha, fase, gravedad, partidos
            FROM n ORDER BY historia, gravedad DESC, fecha, id
        ), k AS (
            SELECT historia, COUNT(DISTINCT medio)::int AS medios, MIN(fecha) AS primera, MAX(fecha) AS ultima
            FROM n GROUP BY historia
        )
        SELECT c.titulo, c.url, c.medio, c.fase, c.gravedad, c.partidos, k.medios, k.primera, k.ultima,
               COUNT(*) OVER ()::int AS total
        FROM c JOIN k USING (historia)
        ORDER BY {ORDEN_CASOS[orden]}, c.historia
        LIMIT %(limite)s OFFSET %(desde)s""", args).fetchall()


# --- Página /medios/ -------------------------------------------------------------------------
# Solo GKG (el medio es el dominio). Noticias que las reglas señalan y la IA confirma como
# corrupción en España (las de otro país, cultura, etc., fuera).
_DOMINIO = "lower(regexp_replace(n.medio, '^www\\.', ''))"
GRANDES = 20   # un caso es «grande» si lo publicaron al menos estos medios


def perfil_medios(con, minimo=300):
    """Por medio: noticias de corrupción y qué parte son hechos, acusaciones políticas, opinión u
    otro; y qué parte de los grandes casos (publicados por al menos GRANDES medios) de los meses
    en que publicaba cubrió. (No se calculan «exclusivas»: el mismo hecho contado con otro
    titular puede quedar como caso aparte, y saldrían muchas más de las reales)"""
    filas = con.execute(f"""
        WITH n AS (
            SELECT {_DOMINIO} AS medio, n.historia, n.fecha, i.tipo
            FROM noticias n JOIN casos_ia i USING (historia)
            WHERE n.relevante AND n.fuente = 'gkg' AND n.medio IS NOT NULL AND i.es
        ), h AS (
            SELECT historia, MIN(fecha) AS fecha FROM n GROUP BY 1 HAVING COUNT(DISTINCT medio) >= %(grandes)s
        ), m AS (
            SELECT medio, COUNT(*)::int AS noticias,
                   (COUNT(*) FILTER (WHERE tipo = 'hecho'))::int AS hechos,
                   (COUNT(*) FILTER (WHERE tipo = 'acusacion'))::int AS acusaciones,
                   (COUNT(*) FILTER (WHERE tipo = 'opinion'))::int AS opiniones,
                   (COUNT(*) FILTER (WHERE tipo = 'otro'))::int AS otros,
                   MIN(fecha) AS desde, MAX(fecha) AS hasta
            FROM n GROUP BY 1 HAVING COUNT(*) >= %(minimo)s
        ), x AS (
            SELECT DISTINCT n.medio, n.historia FROM n JOIN h USING (historia)
        ), g AS (
            SELECT m.medio, COUNT(*)::int AS grandes, COUNT(x.historia)::int AS cubiertos
            FROM m JOIN h ON h.fecha BETWEEN m.desde AND m.hasta
            LEFT JOIN x ON x.medio = m.medio AND x.historia = h.historia
            GROUP BY 1
        )
        SELECT m.*, COALESCE(g.grandes, 0) AS grandes, COALESCE(g.cubiertos, 0) AS cubiertos
        FROM m LEFT JOIN g USING (medio)
        ORDER BY m.noticias DESC""", {"minimo": minimo, "grandes": GRANDES}).fetchall()
    return {"minimo": minimo, "grandes": GRANDES, "medios": [dict(f) for f in filas]}


def ficha_medio(con, medio):
    """Un medio: noticias de corrupción por mes, inclinación PP − PSOE por año (como en
    por_medio: frente a lo esperado si hubiera publicado lo mismo que la media esos meses)"""
    meses = con.execute(f"""
        SELECT to_char(n.fecha, 'YYYY-MM') AS periodo, COUNT(*)::int AS noticias,
               (COUNT(*) FILTER (WHERE i.tipo = 'hecho'))::int AS hechos
        FROM noticias n JOIN casos_ia i USING (historia)
        WHERE n.relevante AND n.fuente = 'gkg' AND i.es AND {_DOMINIO} = %(m)s
        GROUP BY 1 ORDER BY 1""", {"m": medio}).fetchall()
    anios = con.execute(f"""
        WITH n AS (
            SELECT {_DOMINIO} AS medio, to_char(n.fecha, 'YYYY-MM') AS mes,
                   ('PP' = ANY(n.partidos))::int - ('PSOE' = ANY(n.partidos))::int AS d
            FROM noticias_eval n
            WHERE n.relevante AND n.partidos IS NOT NULL AND n.fuente = 'gkg' AND n.medio IS NOT NULL
        ), esp AS (SELECT mes, avg(d) AS esp FROM n GROUP BY 1)
        SELECT left(n.mes, 4) AS periodo, COUNT(*)::int AS noticias,
               round((100 * (avg(n.d) - avg(e.esp)))::numeric, 1)::float8 AS inclinacion,
               round((196 * COALESCE(stddev_samp(n.d) / sqrt(COUNT(*)), 0))::numeric, 1)::float8 AS margen
        FROM n JOIN esp e USING (mes) WHERE n.medio = %(m)s
        GROUP BY 1 ORDER BY 1""", {"m": medio}).fetchall()
    return {"medio": medio, "meses": [dict(f) for f in meses], "anios": [dict(f) for f in anios]}


def noticias_de_medio(con, medio, desde=0, limite=20):
    """Titulares de corrupción de un medio (todos los que la IA confirma como corrupción en
    España, también opiniones), de los más recientes a los más antiguos. partidos: los
    implicados, solo en los hechos"""
    return con.execute(f"""
        SELECT n.titulo, n.url, n.fecha, i.tipo, i.fase,
               CASE WHEN i.tipo = 'hecho' THEN i.partidos ELSE '{{}}' END AS partidos,
               COUNT(*) OVER ()::int AS total
        FROM noticias n JOIN casos_ia i USING (historia)
        WHERE n.relevante AND n.fuente = 'gkg' AND i.es AND {_DOMINIO} = %(m)s
        ORDER BY n.fecha DESC, n.id DESC LIMIT %(limite)s OFFSET %(desde)s""",
        {"m": medio, "desde": desde, "limite": limite}).fetchall()
