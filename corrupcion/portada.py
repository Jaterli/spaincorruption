"""La portada con las cifras del día en el HTML (SEO).

La portada se prerenderiza al compilar (frontend/scripts/prerender.mjs), así que su HTML lleva el
texto, pero no los datos: el índice, los casos o los titulares llegan después por la API. Google
suele ejecutar JavaScript, pero tarde; otros buscadores y las vistas previas de las redes, no.

Al servir la portada, el servidor añade:
  - una frase con el índice del último mes cerrado y los casos del mes en curso, dentro del
    <p data-resumen-dia> del hero (frontend/src/paneles/Hero.tsx), y la misma frase en
    window.__RESUMEN_DIA__: React la lee en su primer dibujado y el HTML coincide al hidratar;
  - la descripción de la página (y la de Open Graph y X) con ese mismo dato.

La respuesta entra en la caché del servidor (cache.py): solo se recalcula cuando cambian los datos.
"""
import html
import json
import re
from pathlib import Path

from . import indice

MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre",
         "octubre", "noviembre", "diciembre"]
MAX_DESCRIPCION = 155

_plantilla = {"mtime": None, "html": ""}


def _leer(ruta: Path) -> str:
    """index.html compilado; se vuelve a leer si cambia (tras un npm run build)"""
    mtime = ruta.stat().st_mtime
    if _plantilla["mtime"] != mtime:
        _plantilla.update(mtime=mtime, html=ruta.read_text(encoding="utf-8"))
    return _plantilla["html"]


def _mes(periodo: str) -> str:
    a, m = periodo.split("-")
    return f"{MESES[int(m) - 1]} de {a}"


def _num(n) -> str:
    return f"{round(n):,}".replace(",", ".")


def resumen(con):
    """(frase para el hero, descripción para buscadores), o None si no hay serie"""
    serie = indice.serie(con, "mes")
    cerrados = [d for d in serie if not d["parcial"] and d.get("indice") is not None]
    if not cerrados:
        return None
    ultimo = cerrados[-1]
    en_curso = next((d for d in serie if d["parcial"]), None)
    frase = (f"En {_mes(ultimo['periodo'])}, el índice fue de {_num(ultimo['indice'])} "
             f"(100 = media desde 2019), con {_num(ultimo['historias'])} casos de corrupción.")
    if en_curso:
        frase += f" En {_mes(en_curso['periodo'])} van {_num(en_curso['historias'])}."
    descripcion = (f"Índice de corrupción en la prensa española: {_num(ultimo['indice'])} en "
                   f"{_mes(ultimo['periodo'])} (100 = media desde 2019). Casos, partidos y enfoque de cada medio.")
    return frase, descripcion if len(descripcion) <= MAX_DESCRIPCION else None


def _con_atributo(html_doc: str, patron: str, valor: str) -> str:
    """Cambia el content="" de la etiqueta meta que encaja con `patron`"""
    return re.sub(rf'(<meta {patron} content=")[^"]*(")', lambda m: m.group(1) + html.escape(valor, quote=True) + m.group(2),
                  html_doc, count=1)


def html_portada(con, ruta_index: Path) -> str:
    doc = _leer(ruta_index)
    datos = resumen(con)
    if not datos:
        return doc
    frase, descripcion = datos
    doc = re.sub(r'(<p data-resumen-dia="1"[^>]*>)(</p>)', lambda m: m.group(1) + html.escape(frase) + m.group(2), doc, count=1)
    # Antes del primer script de la página: la frase, para el primer dibujado de React
    dato = json.dumps(frase, ensure_ascii=False).replace("</", "<\\/")
    doc = doc.replace('<script type="module"', f"<script>window.__RESUMEN_DIA__={dato}</script>\n<script type=\"module\"", 1)
    if descripcion:
        doc = _con_atributo(doc, 'name="description"', descripcion)
        doc = _con_atributo(doc, 'property="og:description"', descripcion)
        doc = _con_atributo(doc, 'name="twitter:description"', descripcion)
    return doc
