"""Páginas que genera el servidor en cada visita (Jinja2), porque cambian cada pocos minutos y
deben llegar con el contenido en el HTML: la de últimas noticias y su feed RSS.

Usan la misma hoja de estilos que la web compilada (frontend/, Tailwind): su nombre lleva una
huella, así que se lee de web/index.html. Tailwind incluye las clases de estas plantillas
porque frontend/src/styles.css las declara como fuente (@source).
"""
import json
import re
from datetime import date, datetime, time, timezone
from email.utils import format_datetime
from functools import lru_cache
from html import escape

from jinja2 import Environment, FileSystemLoader, select_autoescape

from .config import RAIZ

PLANTILLAS = RAIZ / "corrupcion" / "plantillas"
WEB = RAIZ / "web"
NOMBRE = "Índice de corrupción en España"
COLORES = {"PP": "--pp", "PSOE": "--psoe", "Vox": "--vox", "Podemos": "--podemos", "Sumar": "--sumar",
           "Junts": "--junts", "ERC": "--erc", "PNV": "--pnv", "Bildu": "--bildu", "Cs": "--cs", "CC": "--cc",
           "BNG": "--bng", "IU": "--iu", "Compromís": "--compromis", "UPN": "--upn", "Otro": "--otro"}
MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre",
         "octubre", "noviembre", "diciembre"]

entorno = Environment(loader=FileSystemLoader(PLANTILLAS), autoescape=select_autoescape(["html", "xml"]),
                      trim_blocks=True, lstrip_blocks=True)
entorno.filters["fecha_larga"] = lambda d: f"{d.day} de {MESES[d.month - 1]} de {d.year}"
entorno.filters["color_partido"] = lambda p: f"var({COLORES.get(p, '--otro')})"


@lru_cache(maxsize=1)
def _recursos():
    """Hoja de estilos compilada (con huella) e icono, leídos de web/index.html"""
    try:
        html = (WEB / "index.html").read_text(encoding="utf-8")
    except FileNotFoundError:
        return []
    return re.findall(r'<link rel="stylesheet"[^>]*href="([^"]+)"', html)


def ultimas(casos, orden, sitio):
    url = f"{sitio}/ultimas-noticias/"
    # Datos estructurados: lista de los casos, cada uno con su ancla en esta página
    jsonld = {
        "@context": "https://schema.org", "@type": "ItemList", "name": "Últimas noticias de corrupción en España",
        "url": url, "numberOfItems": len(casos),
        "itemListElement": [{"@type": "ListItem", "position": i, "name": c["resumen"], "url": sitio + c["url"]}
                            for i, c in enumerate(casos[:30], 1)],
    }
    # Migas de pan «Inicio › Últimas noticias», como las páginas de Vite (src/seo.ts)
    migas = {
        "@context": "https://schema.org", "@type": "BreadcrumbList",
        "itemListElement": [{"@type": "ListItem", "position": 1, "name": "Inicio", "item": f"{sitio}/"},
                            {"@type": "ListItem", "position": 2, "name": "Últimas noticias", "item": url}],
    }
    return entorno.get_template("ultimas.html").render(
        casos=casos, orden=orden, url=url, sitio=sitio, nombre=NOMBRE, estilos=_recursos(), seccion="/ultimas-noticias/",
        jsonld=[json.dumps(d, ensure_ascii=False).replace("</", "<\\/") for d in (jsonld, migas)],
        actualizado=max((c["ultima"] for c in casos), default=None),
    )


def feed(casos, sitio):
    """RSS 2.0: un elemento por caso, con el resumen como título y los medios en la descripción"""
    url = f"{sitio}/ultimas-noticias/"

    def fecha_rss(d):
        return format_datetime(datetime.combine(d, time(12), tzinfo=timezone.utc))

    items = []
    for c in casos:
        enlace = sitio + c["url"]
        medios = ", ".join(e["medio"] for e in c["enlaces"])
        partidos = f" · Partidos implicados según el titular: {', '.join(c['partidos'])}" if c["partidos"] else ""
        fase = c["fase"] or "mención"
        descripcion = escape(f"Fase: {fase}{partidos} · Publicado por: {medios}")
        items.append(
            f"<item><title>{escape(c['resumen'])}</title><link>{enlace}</link>"
            f"<guid isPermaLink=\"false\">caso-{c['id']}</guid><pubDate>{fecha_rss(c['ultima'])}</pubDate>"
            f"<description>{descripcion}</description></item>")
    ahora = fecha_rss(max((c["ultima"] for c in casos), default=date.today()))
    return (f'<?xml version="1.0" encoding="UTF-8"?><rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom"><channel>'
            f"<title>Últimas noticias de corrupción · {NOMBRE}</title><link>{url}</link>"
            f'<atom:link href="{url}feed.xml" rel="self" type="application/rss+xml"/>'
            f"<description>Los casos de corrupción que publica la prensa española, resumidos y con los medios que los publicaron.</description>"
            f"<language>es-es</language><lastBuildDate>{ahora}</lastBuildDate>{''.join(items)}</channel></rss>")
