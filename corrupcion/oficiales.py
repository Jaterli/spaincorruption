"""Fuentes oficiales: lo que comunican los tribunales, junto a cómo lo contó la prensa.

Hoy, solo las noticias judiciales del CGPJ (fuentes/cgpj_noticias.py): las demás fuentes
revisadas en diciembre de 2026 no sirven para esto:
  - Fiscalía: su aviso legal prohíbe reproducir sin autorización expresa, y sus notas son
    institucionales (convenios, actos), no de casos.
  - Congreso: permite reutilizar citando la fuente, pero su web rechaza las descargas
    automáticas (403).
  - Tribunal de Cuentas: permite reproducir sin fines comerciales, pero publica informes de
    fiscalización, no sentencias ni imputaciones.

Cada nota pasa por el mismo clasificador con IA que los casos de la prensa (todas: son pocas,
unas 100 al mes, y las palabras clave dejaban fuera casos claros). Las que son corrupción en
España se enlazan con el caso de la prensa que cuenta lo mismo (mismas palabras distintivas,
publicado entre 2 días antes y 4 después).
"""
import math
import traceback
from collections import Counter
from datetime import timedelta

from . import clasificador
from .fuentes import cgpj_noticias
from .partidos import disponible, modelo_configurado
from .texto import _VACIAS, normalizar

LOTE = 25
# Palabras de cualquier noticia judicial: no sirven para saber si dos titulares cuentan lo mismo
_COMUNES = set("""audiencia tribunal supremo superior justicia nacional provincial juzgado juez jueza
instructor instructora sala seccion condena condenado condenada condenados absuelve absuelto absueltos
prision carcel anos meses delito delitos acusado acusada acusados confirma revoca juicio sentencia
investigado investigados imputado procesado procesamiento fiscal fiscalia exalcalde alcalde alcaldesa
presunto presunta caso causa pena penas euros millones contra sobre tras""".split())


def guardar_nuevas(con, notas):
    if not notas:
        return 0
    filas = con.execute("""
        INSERT INTO notas_oficiales (fuente, url, titulo, extracto, fecha, organo)
        SELECT %s, u, t, e, f, o FROM unnest(%s::text[], %s::text[], %s::text[], %s::timestamptz[], %s::text[])
            AS x(u, t, e, f, o)
        ON CONFLICT (url) DO NOTHING RETURNING id""",
        [cgpj_noticias.FUENTE, [n["url"] for n in notas], [n["titulo"] for n in notas],
         [n["extracto"] for n in notas], [n["fecha"] for n in notas], [n["organo"] for n in notas]]).fetchall()
    return len(filas)


def _clasificar(con, log):
    pendientes = [dict(f) for f in con.execute(
        "SELECT id, titulo, extracto, fecha FROM notas_oficiales WHERE clasificado IS NULL ORDER BY fecha DESC")]
    if not pendientes or not disponible():
        return 0
    casos = [{"id": p["id"], "fecha": p["fecha"].date(),
              # El titular y el arranque del extracto, como si fueran dos titulares del mismo caso
              "titulos": [p["titulo"], (p["extracto"] or "")[:400]]} for p in pendientes]

    def guardar(con, lote, res, modelo):
        con.execute("""
            UPDATE notas_oficiales n SET es = x.e, tipo = x.t, fase = x.f,
                partidos = COALESCE(string_to_array(NULLIF(x.p, ''), '|'), '{}'), modelo = %s, clasificado = now()
            FROM unnest(%s::bigint[], %s::boolean[], %s::text[], %s::text[], %s::text[]) AS x(i, e, t, f, p)
            WHERE n.id = x.i""",
            [modelo, [c["id"] for c in lote], [r["es"] for r in res], [r["tipo"] for r in res],
             [r["fase"] for r in res], ["|".join(r["partidos"]) for r in res]])

    return clasificador.procesar_lotes(con, casos, clasificador.clasificar_lote, guardar, "Notas oficiales",
                                       LOTE, max_peticiones=8, paralelo=2, log=log)


def _palabras(titulo):
    return {w for w in normalizar(titulo).split() if len(w) >= 4 and w not in _VACIAS and w not in _COMUNES}


# Peso mínimo de lo que comparten la nota y el titular (suma del IDF de las palabras comunes):
# dos nombres propios («jordi», «pujol», ~5 cada uno) bastan; dos palabras corrientes, no
PESO_MINIMO = 9.0
PARECIDO_MINIMO = 0.35   # peso común ÷ peso del más corto de los dos


def _enlazar(con):
    """Caso de la prensa que cuenta lo mismo que cada nota (de corrupción) aún sin enlazar. Cada
    palabra pesa según lo rara que es en los titulares de la prensa (IDF, como historias.py)"""
    notas = con.execute("""SELECT id, titulo, fecha FROM notas_oficiales
                           WHERE es AND historia IS NULL AND fecha >= now() - interval '60 days'""").fetchall()
    if not notas:
        return 0
    titulos = [f["titulo"] for f in con.execute(
        "SELECT titulo FROM noticias WHERE relevante AND fecha >= current_date - 365")]
    df = Counter(w for t in titulos for w in _palabras(t))
    idf = {w: math.log(len(titulos) / f) for w, f in df.items()}
    peso = lambda ws: sum(idf.get(w, math.log(len(titulos) or 1)) for w in ws)
    n = 0
    for nota in notas:
        a = _palabras(nota["titulo"])
        candidatos = con.execute("""
            SELECT historia, titulo FROM noticias
            WHERE relevante AND fecha BETWEEN %s AND %s""",
            [nota["fecha"].date() - timedelta(days=2), nota["fecha"].date() + timedelta(days=4)]).fetchall()
        mejor, puntos = None, 0.0
        for c in candidatos:
            b = _palabras(c["titulo"])
            comunes = a & b
            if len(comunes) < 2 or peso(comunes) < PESO_MINIMO:
                continue
            p = peso(comunes) / (min(peso(a), peso(b)) or 1)
            if p > puntos:
                mejor, puntos = c["historia"], p
        if mejor and puntos >= PARECIDO_MINIMO:
            con.execute("UPDATE notas_oficiales SET historia = %s WHERE id = %s", [mejor, nota["id"]])
            n += 1
    return n


def actualizar(con, log=print):
    """Descarga el RSS, guarda lo nuevo, lo clasifica y lo enlaza con la prensa"""
    try:
        nuevas = guardar_nuevas(con, cgpj_noticias.descargar())
    except Exception as e:
        log(f"Notas oficiales: no se pudo leer el RSS del CGPJ ({e})")
        nuevas = 0
    try:
        clasificadas = _clasificar(con, log)
        enlazadas = _enlazar(con)
    except Exception:
        log("Notas oficiales: error\n" + traceback.format_exc())
        return nuevas
    if nuevas or clasificadas or enlazadas:
        log(f"Notas oficiales: {nuevas} nuevas, {clasificadas} clasificadas, {enlazadas} enlazadas con la prensa")
    return nuevas


def lista(con, solo_corrupcion=True, desde=0, limite=20):
    """Notas (de corrupción, por defecto), de la más reciente a la más antigua, con el caso de
    la prensa enlazado: cuántos medios lo publicaron y hasta 3 de sus noticias"""
    filtro = "WHERE n.es" if solo_corrupcion else ""
    return con.execute(f"""
        SELECT n.id, n.fuente, n.url, n.titulo, n.extracto, n.fecha, n.organo, n.tipo, n.fase, n.partidos,
               p.medios, p.enlaces, COUNT(*) OVER ()::int AS total
        FROM notas_oficiales n
        LEFT JOIN LATERAL (
            SELECT COUNT(DISTINCT x.medio)::int AS medios,
                   (SELECT json_agg(json_build_object('medio', y.medio, 'url', y.url, 'titulo', y.titulo))
                    FROM (SELECT DISTINCT ON (medio) medio, url, titulo, fecha FROM noticias
                          WHERE historia = n.historia AND relevante AND medio IS NOT NULL
                          ORDER BY medio, fecha LIMIT 3) y) AS enlaces
            FROM noticias x WHERE n.historia IS NOT NULL AND x.historia = n.historia AND x.relevante
        ) p ON true
        {filtro}
        ORDER BY n.fecha DESC, n.id DESC LIMIT %s OFFSET %s""", [limite, desde]).fetchall()
