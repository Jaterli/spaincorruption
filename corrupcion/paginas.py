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
from urllib.parse import quote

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
entorno.filters["urlq"] = lambda s: quote(s, safe="")
entorno.filters["fecha_iso_larga"] = lambda s: entorno.filters["fecha_larga"](date.fromisoformat(str(s)[:10]))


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
    return entorno.get_template("ultimas.html").render(
        casos=casos, orden=orden, url=url, sitio=sitio, nombre=NOMBRE, estilos=_recursos(),
        jsonld=json.dumps(jsonld, ensure_ascii=False).replace("</", "<\\/"),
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


def version_imagen(c):
    """Cambia cuando cambia lo que dibuja la imagen: así las redes no muestran una antigua"""
    import hashlib
    clave = f"{c['resumen']}|{c['fase']}|{','.join(c['partidos'])}|{c['medios']}|{c['ultima']}"
    return hashlib.md5(clave.encode()).hexdigest()[:8]


def caso(c, otros, sitio):
    url = sitio + c["url"]
    imagen = f"{sitio}/caso/{c['id']}/imagen.png?v={version_imagen(c)}"
    autor = {"@type": "Organization", "name": NOMBRE, "url": f"{sitio}/"}
    jsonld = {
        "@context": "https://schema.org", "@type": "Article", "headline": c["resumen"][:110],
        "description": c["contexto"] or c["resumen"], "inLanguage": "es", "url": url, "mainEntityOfPage": url,
        "image": [imagen], "datePublished": c["primera"].isoformat(), "dateModified": c["ultima"].isoformat(),
        "author": autor, "publisher": autor,
        # Las noticias en las que se basa, de cada medio
        "citation": [{"@type": "NewsArticle", "url": e["url"], "publisher": {"@type": "Organization", "name": e["medio"]}}
                     for e in c["enlaces"][:30]],
    }
    return entorno.get_template("caso.html").render(
        c=c, otros=otros, url=url, imagen=imagen, sitio=sitio, nombre=NOMBRE, estilos=_recursos(),
        jsonld=json.dumps(jsonld, ensure_ascii=False).replace("</", "<\\/"))


def aviso(titulo, texto, sitio):
    """Página sencilla para «no existe» o «retirado»"""
    return entorno.from_string("""{% extends "base.html" %}{% block titulo %}{{ titulo }} · {{ nombre }}{% endblock %}
{% block meta %}<meta name="robots" content="noindex">{% endblock %}
{% block contenido %}<main class="max-w-[760px]"><a href="/ultimas-noticias/" class="mb-[18px] inline-block text-sm no-underline">← Últimas noticias</a>
<h1 class="mb-3 text-[28px] font-bold tracking-tight">{{ titulo }}</h1><p>{{ texto }}</p></main>{% endblock %}""").render(
        titulo=titulo, texto=texto, sitio=sitio, nombre=NOMBRE, estilos=_recursos())
