"""Ficheros en bruto del GKG de GDELT (Global Knowledge Graph 2.1), flujo traducido.

Sustituye a la API de búsqueda de GDELT, que bloquea las peticiones (429). GDELT
publica cada 15 minutos un fichero con todos los artículos no ingleses que ha
procesado, con sus temas, su tono y su titular:

  http://data.gdeltproject.org/gdeltv2/AAAAMMDDHHMMSS.translation.gkg.csv.zip

Cada fichero ocupa unos 10-13 MB comprimido. Se descarga a memoria, se lee línea a
línea (sin descomprimirlo entero) y se descarta: no se guarda nada en disco.

Se usa como fuente de titulares de toda la prensa española (unos 150 cada 15 minutos),
con el mismo filtro por palabras clave que el resto de fuentes (puntuacion.py). Los temas
que asigna GDELT (CORRUPTION, WB_832_ANTI_CORRUPTION...) no sirven como filtro: en una
prueba, solo 2 de 50 artículos etiquetados así trataban de corrupción (p. ej. el incendio
de un autobús salía como ANTI_CORRUPTION_AUTHORITIES).

De cada fichero salen:
  - las noticias de medios españoles cuyo titular trata de corrupción (solo esas se guardan);
  - el recuento de titulares de medios españoles y de cuántos tratan de corrupción, con
    su tono medio (el que calcula GDELT sobre el texto), para la serie de cobertura.

Documentación del formato: http://data.gdeltproject.org/documentation/GDELT-Global_Knowledge_Graph_Codebook-V2.1.pdf
"""
import html
import io
import re
import zipfile
from datetime import datetime, timedelta, timezone

import requests

from ..puntuacion import puntuar_keywords
from ..texto import clave_historia

BASE = "http://data.gdeltproject.org/gdeltv2/"
ULTIMO = BASE + "lastupdate-translation.txt"
CABECERAS = {"User-Agent": "indice-corrupcion-es/1.0"}
PASO = timedelta(minutes=15)

# Columnas del GKG 2.1 (empezando en 0)
C_FECHA, C_DOMINIO, C_URL, C_TONO, C_TRADUCCION, C_EXTRAS = 1, 3, 4, 15, 25, 26

IDIOMAS = {"spa", "cat", "glg", "eus"}
# Medios españoles con dominio que no es .es. Los .es, .cat, .eus y .gal se aceptan siempre
MEDIOS_ESPANOLES = {
    "lavanguardia.com", "elconfidencial.com", "elespanol.com", "vozpopuli.com",
    "europapress.tv", "periodistadigital.com", "elidealgallego.com", "elperiodico.com",
    "elmundo.com", "expansion.com", "okdiario.com", "theobjective.com", "elplural.com",
    "libertaddigital.com", "elindependiente.com", "lainformacion.com", "esdiario.com",
    "elnacional.cat", "antena3.com", "lasexta.com", "cuatro.com", "telecinco.es",
    "elcorreo.com", "diariovasco.com", "larioja.com", "levante-emv.com", "noticiasdenavarra.com",
    "noticiasdegipuzkoa.eus", "elperiodicodearagon.com", "elperiodicoextremadura.com",
    "elperiodicomediterraneo.com", "diariodemallorca.es", "huffingtonpost.es", "publico.es",
    "eldiario.es", "infolibre.es", "newtral.es", "cadenaser.com", "ondacero.es", "cope.es",
    "rtve.es", "20minutos.es", "europapress.es", "elcomercio.es", "abc.es", "elpais.com",
    "elmundo.es", "larazon.es", "eleconomista.es", "cincodias.elpais.com", "elsaltodiario.com",
    "eldebate.com", "vozlibre.com", "confilegal.com", "lavozdegalicia.es", "farodevigo.es",
}
RE_TITULO = re.compile(r"<PAGE_TITLE>(.*?)</PAGE_TITLE>")
RE_IDIOMA = re.compile(r"srclc:(\w+)")


def es_medio_espanol(dominio: str) -> bool:
    d = (dominio or "").lower()
    if d.startswith("www."):
        d = d[4:]
    return d.endswith((".es", ".cat", ".eus", ".gal")) or d in MEDIOS_ESPANOLES


def _limpiar_titulo(t: str) -> str:
    t = re.sub(r"\s+", " ", html.unescape(t)).strip()
    # «Titular | Nombre del medio»: quitar el nombre del medio
    if " | " in t:
        cabeza, cola = t.rsplit(" | ", 1)
        if len(cola) <= 60 and len(cabeza) >= 20:
            t = cabeza
    return t


def ts(d: datetime) -> str:
    return d.strftime("%Y%m%d%H%M%S")


def ultimo_disponible() -> datetime:
    r = requests.get(ULTIMO, headers=CABECERAS, timeout=30)
    r.raise_for_status()
    m = re.search(r"/(\d{14})\.translation\.gkg\.csv\.zip", r.text)
    if not m:
        raise RuntimeError(f"respuesta inesperada de {ULTIMO}: {r.text[:200]!r}")
    return datetime.strptime(m.group(1), "%Y%m%d%H%M%S").replace(tzinfo=timezone.utc)


class FicheroNoDisponible(Exception):
    """El fichero de ese cuarto de hora no existe (GDELT a veces se salta alguno)."""


def procesar(momento: datetime):
    """Descarga y lee el fichero de un cuarto de hora. Devuelve (noticias, estadisticas)."""
    url = f"{BASE}{ts(momento)}.translation.gkg.csv.zip"
    r = requests.get(url, headers=CABECERAS, timeout=120)
    if r.status_code == 404:
        raise FicheroNoDisponible(url)
    r.raise_for_status()

    noticias, total, corrupcion, suma_tono = [], 0, 0, 0.0
    with zipfile.ZipFile(io.BytesIO(r.content)) as z, z.open(z.namelist()[0]) as f:
        for linea in io.TextIOWrapper(f, encoding="utf-8", errors="replace"):
            c = linea.rstrip("\n").split("\t")
            if len(c) <= C_EXTRAS:
                continue
            idioma = RE_IDIOMA.search(c[C_TRADUCCION])
            if not idioma or idioma.group(1) not in IDIOMAS or not es_medio_espanol(c[C_DOMINIO]):
                continue
            titulo = RE_TITULO.search(c[C_EXTRAS])
            if not titulo or not c[C_URL].startswith("http"):
                continue
            titulo = _limpiar_titulo(titulo.group(1))
            total += 1
            if not puntuar_keywords(titulo)["relevante"]:
                continue
            corrupcion += 1
            try:
                suma_tono += float(c[C_TONO].split(",")[0])
            except ValueError:
                pass
            noticias.append({
                "url": c[C_URL], "titulo": titulo, "resumen": None,
                "fecha": f"{c[C_FECHA][:4]}-{c[C_FECHA][4:6]}-{c[C_FECHA][6:8]}",
                "medio": c[C_DOMINIO], "idioma": idioma.group(1), "fuente": "gkg",
                "historia": clave_historia(titulo),
            })
    return noticias, {"total": total, "corrupcion": corrupcion, "suma_tono": suma_tono}
