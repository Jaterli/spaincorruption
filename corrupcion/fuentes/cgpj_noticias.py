"""Noticias judiciales del Consejo General del Poder Judicial (RSS «Noticias Judiciales»).

Las comunicaciones de los tribunales (Supremo, Audiencia Nacional, tribunales superiores,
audiencias provinciales): sentencias, autos de procesamiento, imputaciones, juicios. Es la
fuente primaria de lo que luego cuenta la prensa.

Condiciones: el aviso legal del CGPJ no publica condiciones de reutilización (diciembre de
2026) y el canal lleva «Copyright © Consejo General del Poder Judicial». Por eso se guarda y
se muestra solo lo que el propio CGPJ distribuye en el RSS (titular y extracto), citando la
fuente y enlazando a la noticia completa. Para mostrar el texto entero haría falta su
autorización expresa (Oficina de Comunicación del CGPJ).

El RSS trae las ~100 noticias del último mes: leyéndolo cada hora, la app va acumulando archivo.
"""
import html
import re
from datetime import datetime
from email.utils import parsedate_to_datetime
import xml.etree.ElementTree as ET

import requests

URL = "https://www.poderjudicial.es/cgpj/es/Poder-Judicial/ch.Noticias-Judiciales.formato1/"
CABECERAS = {"User-Agent": "Mozilla/5.0 (indice-corrupcion-es)"}
FUENTE = "cgpj"

# Órgano a partir de la ruta de la noticia (/Poder-Judicial/<tipo>/<órgano>/...)
_ORGANOS = {"Tribunal-Supremo": "Tribunal Supremo", "Audiencia-Nacional": "Audiencia Nacional",
            "Consejo-General-del-Poder-Judicial": "CGPJ"}


def _texto(fragmento):
    # El CGPJ escapa dos veces el HTML del extracto (&amp;oacute;)
    t = html.unescape(html.unescape(fragmento or ""))
    t = re.sub(r"<[^>]+>", " ", t)
    t = re.sub(r"<[^>]*$", "…", t)  # el RSS corta el extracto, a veces a mitad de una etiqueta
    return re.sub(r"[ \t]+", " ", re.sub(r"\s*\n\s*", "\n", t)).strip()


# La ruta va sin tildes ni eñes
_TILDES = {"Andalucia": "Andalucía", "Aragon": "Aragón", "Pais Vasco": "País Vasco", "Leon": "León",
           "Cataluna": "Cataluña", "Region de Murcia": "Región de Murcia", "Asturias": "Asturias"}


def _con_tildes(t):
    for a, b in _TILDES.items():
        t = t.replace(a, b)
    return t


def _organo(url):
    if "/Poder-Judicial/" not in url:
        return None  # p. ej. «/cgpj/Archivo de notas de prensa/…» (las del TSJ de Cantabria): sin órgano en la ruta
    partes = url.split("/Poder-Judicial/", 1)[1].split("/")
    if partes and partes[0] in _ORGANOS:
        return _ORGANOS[partes[0]]
    if len(partes) > 1 and partes[0] == "Tribunales-Superiores-de-Justicia":
        return _con_tildes(partes[1].replace("--", ", ").replace("-", " "))  # «TSJ Andalucía, Ceuta y Melilla»
    return partes[0].replace("-", " ") if partes else None


def descargar():
    """[{url, titulo, extracto, fecha, organo}] del RSS, de la más reciente a la más antigua"""
    r = requests.get(URL, headers=CABECERAS, timeout=30)
    r.raise_for_status()
    raiz = ET.fromstring(r.content)
    out = []
    for it in raiz.iter("item"):
        url = (it.findtext("link") or "").strip().replace("http://", "https://", 1).replace(" ", "%20")
        titulo = re.sub(r"\s+", " ", it.findtext("title") or "").strip()
        if not url or not titulo:
            continue
        try:
            fecha = parsedate_to_datetime(it.findtext("pubDate"))
        except (TypeError, ValueError):
            fecha = datetime.now().astimezone()
        out.append({"url": url, "titulo": titulo, "extracto": _texto(it.findtext("description")),
                    "fecha": fecha, "organo": _organo(url)})
    return out
