"""Histórico de la cobertura (2017-hoy) a partir del GKG de GDELT en Google BigQuery.

Los ficheros GKG de 15 minutos (gkg.py) dan el día a día. Para los años anteriores, bajar
uno a uno los ~350.000 ficheros llevaría más de una semana; el mismo GKG está publicado como
dataset público en BigQuery (`gdelt-bq.gdeltv2.gkg_partitioned`), y una sola consulta lo
recorre entero (unos 800 GB leídos, dentro del terabyte gratuito mensual).

Flujo:
  1. `python cli.py sql-bigquery` imprime la consulta. Se ejecuta UNA vez en la consola de
     BigQuery y guarda el resultado en una tabla propia (gdelt_es.prensa).
  2. Esa tabla se descarga como CSV (por años, desde la consola; leerla apenas gasta cuota).
  3. `python cli.py importar-gkg fichero.csv ...` la carga en Postgres con el mismo criterio
     que gkg.procesar(): recuento por fichero de 15 min en gkg_ficheros y noticias de corrupción.

La consulta hace en BigQuery lo que gkg.procesar() hace en Python, salvo el filtro fino de
corrupción: BigQuery devuelve, por fichero, el total de titulares de medios españoles y los
titulares *candidatos* (un filtro amplio por raíces de palabras); aquí se les aplica
puntuar_keywords(), el mismo filtro que al resto de fuentes.
"""
import csv
import sys
from datetime import datetime, timezone

from .. import historias
from ..db import guardar_ficheros_gkg, insertar_noticias_puntuadas, recalcular_serie_gkg
from ..puntuacion import puntuar_keywords
from ..texto import clave_historia
from .gkg import IDIOMAS, MEDIOS_ESPANOLES, _limpiar_titulo

TABLA_DESTINO = "gdelt_es.prensa"
DESDE, HASTA = "2017-01-01", "2026-12-10"  # HASTA excluido; lo reciente ya lo cubre gkg.py

# Filtro amplio (superconjunto de TERMINOS_CORRUPCION) sobre el titular en minúsculas y sin
# tildes. Solo decide qué titulares viajan de BigQuery; el filtro de verdad es puntuar_keywords
CANDIDATOS = (
    r"corrup|malvers|cohech|soborn|prevaric|influencias|blanque|mordida|comision(es)? ilegal"
    r"|financiacion ilegal|caja b|desvio de fondos|\baman|fraude|apropiacion indebida|enchuf"
    r"|nepotis|puerta giratoria"
    r"|bribe|embezzl|kickback|launder|graft|peddling|slush"
)


def sql():
    medios = ", ".join(f"'{m}'" for m in sorted(MEDIOS_ESPANOLES))
    idiomas = "|".join(sorted(IDIOMAS))
    return f"""-- Histórico de titulares de la prensa española en el GKG de GDELT ({DESDE} a {HASTA}).
-- Generada por `python cli.py sql-bigquery`. Lee ~800 GB: ejecútala UNA sola vez.
CREATE OR REPLACE TABLE {TABLA_DESTINO} AS
WITH articulos AS (
  SELECT
    DATE AS momento,
    SourceCommonName AS medio,
    REGEXP_REPLACE(LOWER(SourceCommonName), r'^www\\.', '') AS dominio,
    DocumentIdentifier AS url,
    SAFE_CAST(SPLIT(V2Tone, ',')[SAFE_OFFSET(0)] AS FLOAT64) AS tono,
    REGEXP_EXTRACT(TranslationInfo, r'srclc:(\\w+)') AS idioma,
    REGEXP_EXTRACT(Extras, r'<PAGE_TITLE>(.*?)</PAGE_TITLE>') AS titulo
  FROM `gdelt-bq.gdeltv2.gkg_partitioned`
  WHERE _PARTITIONTIME >= TIMESTAMP('{DESDE}') AND _PARTITIONTIME < TIMESTAMP('{HASTA}')
    AND REGEXP_CONTAINS(TranslationInfo, r'srclc:({idiomas})\\b')
),
espanoles AS (
  SELECT *,
    REGEXP_REPLACE(NORMALIZE(LOWER(
      REGEXP_REPLACE(titulo, r'&([a-zA-Z])(acute|grave|tilde|uml|circ);', r'\\1')), NFD), r'\\p{{M}}', '') AS t
  FROM articulos
  WHERE titulo IS NOT NULL AND STARTS_WITH(url, 'http')
    AND (REGEXP_CONTAINS(dominio, r'\\.(es|cat|eus|gal)$') OR dominio IN ({medios}))
),
por_fichero AS (
  SELECT momento, COUNT(*) AS total,
    ARRAY_AGG(IF(REGEXP_CONTAINS(t, r'{CANDIDATOS}'),
                 STRUCT(medio, url, tono, idioma, titulo), NULL) IGNORE NULLS) AS candidatas
  FROM espanoles
  GROUP BY momento
)
SELECT momento, total, c.medio, c.url, c.tono, c.idioma, c.titulo
FROM por_fichero LEFT JOIN UNNEST(candidatas) AS c
"""


def _momento(valor: str) -> datetime:
    """DATE del GKG: AAAAMMDDHHMMSS (entero). Se acepta también con separadores."""
    cifras = "".join(ch for ch in valor if ch.isdigit())[:14]
    return datetime.strptime(cifras, "%Y%m%d%H%M%S").replace(tzinfo=timezone.utc)


def importar(con, rutas, log=print, lote_ficheros=500):
    """Carga los CSV exportados de la tabla de BigQuery. Se puede repetir sin duplicar: las
    noticias ya presentes se saltan y los recuentos de cada fichero de 15 min se recalculan
    (tras cambiar el filtro, repetir la importación y `cli.py puntuar --repuntuar`)."""
    csv.field_size_limit(sys.maxsize if sys.maxsize < 2**31 else 2**31 - 1)
    vistos, dias = set(), set()
    ficheros, noticias = [], []
    actual, est = None, None
    totales = {"ficheros": 0, "titulares": 0, "corrupcion": 0, "nuevas": 0}

    def cerrar_fichero():
        if actual is None:
            return
        ficheros.append((actual, est["total"], est["corrupcion"], est["suma_tono"], est["noticias"]))
        dias.add(actual.date())
        totales["ficheros"] += 1
        totales["titulares"] += est["total"]
        totales["corrupcion"] += est["corrupcion"]

    def volcar():
        guardar_ficheros_gkg(con, ficheros)
        totales["nuevas"] += insertar_noticias_puntuadas(con, noticias)
        ficheros.clear()
        noticias.clear()

    for ruta in rutas:
        with open(ruta, newline="", encoding="utf-8") as f:
            for fila in csv.DictReader(f):
                momento = _momento(fila["momento"])
                if momento != actual:
                    if momento in vistos:
                        raise SystemExit(f"{ruta}: el fichero {momento:%Y-%m-%d %H:%M} aparece en dos "
                                         "sitios. Exporta la tabla ordenada (ORDER BY momento).")
                    cerrar_fichero()
                    if len(ficheros) >= lote_ficheros:
                        volcar()
                        if totales["ficheros"] % 10_000 < lote_ficheros:
                            log(f"  {totales['ficheros']} ficheros, hasta {momento:%Y-%m-%d}; "
                                f"{totales['nuevas']} noticias nuevas")
                    vistos.add(momento)
                    actual = momento
                    est = {"total": int(fila["total"]), "corrupcion": 0, "suma_tono": 0.0, "noticias": 0}
                if not fila.get("titulo") or not fila.get("url"):
                    continue  # fichero sin ningún titular candidato
                titulo = _limpiar_titulo(fila["titulo"])
                res = puntuar_keywords(titulo)
                if not res["relevante"]:
                    continue
                est["corrupcion"] += 1
                est["noticias"] += 1
                try:
                    est["suma_tono"] += float(fila["tono"])
                except (TypeError, ValueError):
                    pass
                noticias.append({
                    "url": fila["url"], "titulo": titulo, "resumen": None,
                    "fecha": momento.date().isoformat(), "medio": fila["medio"],
                    "idioma": fila["idioma"], "fuente": "gkg", "historia": clave_historia(titulo),
                    **res,
                })
    cerrar_fichero()
    volcar()
    log(f"Recalculando la serie diaria de {len(dias)} días…")
    recalcular_serie_gkg(con, dias)
    historias.agrupar(con, log=log)
    log(f"Hecho: {totales['ficheros']} ficheros de 15 min, {totales['titulares']} titulares de "
        f"medios españoles, {totales['corrupcion']} de corrupción ({totales['nuevas']} noticias nuevas).")
    return totales
