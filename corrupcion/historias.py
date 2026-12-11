"""Agrupación de titulares en casos («historias») por parecido, no solo por coincidencia exacta.

clave_historia() (texto.py) agrupa titulares casi idénticos: las mismas 10 primeras palabras
significativas. Pero la misma noticia contada con otras palabras («condena de seis años» /
«seis años de prisión») quedaba como casos distintos. Aquí se unen titulares publicados con
pocos días de diferencia que comparten lo distintivo:

  - Cada palabra pesa según lo rara que es (IDF): «Kirchner» o «Usagre» pesan mucho;
    «supremo», «condena» o «corrupción», poco. Así «el Supremo confirma la condena al alcalde
    de X» y «...de Y» no se unen (solo comparten palabras comunes).
  - Parecido = peso de las palabras comunes ÷ peso de las del titular más corto (con más
    palabras, el titular largo no penaliza al corto), y además ÷ el de la unión, con umbrales.
  - Los grupos se forman por transitividad dentro de la ventana de días.

Cada grupo se queda con la clave de su historia más numerosa (la que, probablemente, ya
tiene su clasificación en casos_ia). Si no la tiene, hereda la de uno de los miembros.
"""
import math
from collections import Counter, defaultdict
from datetime import timedelta

from .texto import _VACIAS, clave_historia, normalizar

VENTANA_DIAS = 3
# Un grupo no abarca más de una semana: por transitividad, la cadena de un caso que dura meses
# (el procesamiento de Puigdemont) uniría hechos distintos de enero y de junio
MAX_DIAS_GRUPO = 7
UMBRAL_SOLAPE = 0.6    # peso común ÷ peso del titular más corto
UMBRAL_JACCARD = 0.35  # peso común ÷ peso de la unión
MIN_COMUNES = 3        # palabras distintivas en común, como mínimo


def palabras(titulo):
    return {p for p in normalizar(titulo).split() if p not in _VACIAS and len(p) > 2}


def _idf(conjuntos):
    df = Counter(p for c in conjuntos for p in c)
    n = len(conjuntos)
    return {p: math.log(n / f) for p, f in df.items()}


def parecido(a, b, idf):
    """Peso de lo común ÷ peso del titular más corto, si además lo común es una parte
    suficiente de la unión (un titular de tres palabras no se une a cualquiera)"""
    comunes = a & b
    if len(comunes) < MIN_COMUNES:
        return 0.0
    peso = lambda s: sum(idf.get(p, 0.0) for p in s)
    pc = peso(comunes)
    if pc / (peso(a | b) or 1) < UMBRAL_JACCARD:
        return 0.0
    return pc / (min(peso(a), peso(b)) or 1)


def grupos(filas, idf, preferidas=frozenset()):
    """filas: [{id, fecha, titulo, historia}] ordenadas por fecha. Devuelve {historia: historia_final}.
    preferidas: claves que, si están en un grupo, le dan nombre (las que ya tienen página)."""
    padre = {}
    extremos = {}  # raíz → (primera fecha, última fecha) del grupo

    def raiz(h):
        while padre.get(h, h) != h:
            padre[h] = padre.get(padre[h], padre[h])
            h = padre[h]
        return h

    # Un titular por historia y día basta para comparar (las copias de agencia son idénticas)
    vistos, items = set(), []
    for f in filas:
        k = (f["historia"], f["fecha"])
        if k not in vistos:
            vistos.add(k)
            items.append((f["fecha"], f["historia"], palabras(f["titulo"])))
    # Índice invertido por palabra distintiva para no comparar todos con todos
    por_palabra = defaultdict(list)
    for i, (_, _, ps) in enumerate(items):
        for p in ps:
            por_palabra[p].append(i)
    ventana, maximo = timedelta(days=VENTANA_DIAS), timedelta(days=MAX_DIAS_GRUPO)
    for fecha, h, _ in items:
        a, b = extremos.get(h, (fecha, fecha))
        extremos[h] = (min(a, fecha), max(b, fecha))
    for i, (fi, hi, pi) in enumerate(items):
        candidatos = set()
        for p in pi:
            if idf.get(p, 0) >= 3:  # solo palabras poco frecuentes generan candidatos
                candidatos.update(j for j in por_palabra[p] if j > i)
        for j in candidatos:
            fj, hj, pj = items[j]
            ri, rj = raiz(hi), raiz(hj)
            if abs(fj - fi) > ventana or ri == rj:
                continue
            (a1, b1), (a2, b2) = extremos[ri], extremos[rj]
            if max(b1, b2) - min(a1, a2) > maximo or parecido(pi, pj, idf) < UMBRAL_SOLAPE:
                continue
            padre[rj] = ri
            extremos[ri] = (min(a1, a2), max(b1, b2))
    # Representante de cada grupo: la que ya tiene página (su dirección no debe cambiar) y, si no,
    # la historia con más noticias
    tam = Counter(f["historia"] for f in filas)
    miembros = defaultdict(list)
    for h in tam:
        miembros[raiz(h)].append(h)
    final = {}
    for hs in miembros.values():
        rep = max(hs, key=lambda h: (h in preferidas, tam[h], h))
        for h in hs:
            final[h] = rep
    return final


def agrupar(con, desde=None, log=print):
    """Reagrupa las noticias relevantes desde `desde` (fecha; None = todas). Devuelve cuántas
    noticias cambian de historia. Se puede repetir: el resultado es el mismo."""
    # El peso de cada palabra se calcula sobre todo el archivo: con una ventana corta, el nombre
    # del caso de la semana parecería una palabra común
    todos = con.execute("SELECT titulo FROM noticias WHERE relevante").fetchall()
    idf = _idf([palabras(f["titulo"]) for f in todos])
    sql = "SELECT id, fecha, titulo, historia FROM noticias WHERE relevante"
    args = []
    if desde:
        sql += " AND fecha >= %s"
        args.append(desde - timedelta(days=VENTANA_DIAS))
    filas = con.execute(sql + " ORDER BY fecha", args).fetchall()
    # Se parte siempre de la clave original de cada titular (no de la ya agrupada): el resultado
    # no depende de agrupaciones anteriores y se sabe qué variantes forman cada caso
    base = [{**f, "historia": clave_historia(f["titulo"])} for f in filas]
    con_pagina = {r["historia"] for r in con.execute("SELECT DISTINCT historia FROM casos_pagina")}
    final = grupos(base, idf, frozenset(con_pagina))
    cambios = [(f["id"], final[b["historia"]]) for f, b in zip(filas, base) if final[b["historia"]] != f["historia"]]
    if cambios:
        ids, hs = zip(*cambios)
        con.execute("""UPDATE noticias n SET historia = x.h
                       FROM unnest(%s::bigint[], %s::text[]) AS x(id, h) WHERE n.id = x.id""", [list(ids), list(hs)])
    # El caso unido hereda los partidos de todas sus variantes: la más numerosa, que da la clave,
    # puede no nombrar ningún cargo (y quedar «sin partido») aunque otra variante sí lo haga
    grupos_unidos = defaultdict(set)
    for h, rep in final.items():
        if h != rep:
            grupos_unidos[rep].add(h)
    if grupos_unidos:
        reps = list(grupos_unidos)
        miembros = [sorted(grupos_unidos[r] | {r}) for r in reps]
        con.execute("""
            WITH g AS (SELECT r, m FROM unnest(%s::text[], %s::text[]) AS x(r, ms), unnest(string_to_array(ms, '\x1f')) AS m),
                 u AS (SELECT g.r, array_agg(DISTINCT p ORDER BY p) AS partidos
                       FROM g JOIN casos_partido c ON c.historia = g.m, unnest(c.partidos) AS p GROUP BY g.r)
            UPDATE casos_partido c SET partidos = u.partidos
            FROM u WHERE c.historia = u.r AND c.partidos IS DISTINCT FROM u.partidos""",
            [reps, ["\x1f".join(ms) for ms in miembros]])
        # Clasificación de la IA (casos_ia): si la historia que da nombre al grupo no la tiene,
        # hereda la de un miembro (la de más noticias). Si llegan noticias nuevas, se reclasifica
        con.execute("""
            WITH g AS (SELECT r, m FROM unnest(%s::text[], %s::text[]) AS x(r, ms), unnest(string_to_array(ms, '\x1f')) AS m),
                 n AS (SELECT historia, COUNT(*) AS n FROM noticias WHERE historia = ANY(%s) GROUP BY 1),
                 c AS (SELECT DISTINCT ON (g.r) g.r, i.* FROM g JOIN casos_ia i ON i.historia = g.m
                       LEFT JOIN n ON n.historia = g.m WHERE g.m <> g.r ORDER BY g.r, n.n DESC NULLS LAST)
            INSERT INTO casos_ia (historia, es, tipo, fase, partidos, modelo, ultima, clasificado)
            SELECT r, es, tipo, fase, partidos, modelo, ultima, clasificado FROM c
            ON CONFLICT (historia) DO NOTHING""",
            [reps, ["\x1f".join(ms) for ms in miembros], [m for ms in miembros for m in ms]])
    # Páginas y resúmenes de las historias que han quedado dentro de otra: pasan a la que da
    # nombre al grupo (las páginas conservan su id: su dirección redirige a la canónica)
    movidas = [(h, r) for h, r in final.items() if h != r and h in con_pagina]
    if movidas:
        hs, rs = map(list, zip(*movidas))
        con.execute("""UPDATE casos_pagina p SET historia = x.r FROM unnest(%s::text[], %s::text[]) AS x(h, r)
                       WHERE p.historia = x.h""", [hs, rs])
        # Un solo resumen por caso: si varias variantes tenían uno y el grupo no, pasa el primero
        con.execute("""UPDATE casos_resumen c SET historia = x.r
                       FROM (SELECT DISTINCT ON (y.r) y.h, y.r FROM unnest(%s::text[], %s::text[]) AS y(h, r)
                             JOIN casos_resumen e ON e.historia = y.h ORDER BY y.r, y.h) x
                       WHERE c.historia = x.h AND NOT EXISTS (SELECT 1 FROM casos_resumen d WHERE d.historia = x.r)""",
                    [hs, rs])
    log(f"Historias: {len(cambios)} noticias cambian de caso")
    return len(cambios)
