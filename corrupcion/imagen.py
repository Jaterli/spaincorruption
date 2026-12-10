"""Imagen de cada caso para las vistas previas al compartir (Open Graph, 1200×630): el titular
del caso, su fase, los partidos y cuántos medios lo publicaron. La dibuja Pillow la primera vez
que se pide y se guarda en memoria; los cambios del caso cambian su dirección (?v=...)."""
import io
from functools import lru_cache

from PIL import Image, ImageDraw, ImageFont

ANCHO, ALTO = 1200, 630
FONDO, TEXTO, SECUNDARIO, GRAFITO, EJE = "#f6f6f4", "#191919", "#666666", "#3b4048", "#b9b9b5"
PARTIDOS = {"PP": "#1d6fc4", "PSOE": "#d42a20", "Vox": "#4c9a28", "Podemos": "#6b3fa0", "Sumar": "#d0246c",
            "Junts": "#0f9c8c", "ERC": "#cf8e00", "PNV": "#1d7a3a", "Bildu": "#7ea21a", "Cs": "#eb7300", "CC": "#c9a000",
            "BNG": "#3f95c6", "IU": "#a3171f", "Compromís": "#e0601b", "UPN": "#2b4a8f", "Otro": "#8a8a8a"}
# Linux (Docker: fonts-dejavu-core) y Windows (desarrollo)
FUENTES = {
    "negrita": ["/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", "C:/Windows/Fonts/segoeuib.ttf"],
    "normal": ["/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "C:/Windows/Fonts/segoeui.ttf"],
}


@lru_cache(maxsize=16)
def _fuente(tipo, tam):
    for ruta in FUENTES[tipo]:
        try:
            return ImageFont.truetype(ruta, tam)
        except OSError:
            continue
    return ImageFont.load_default(tam)


def _lineas(dibujo, texto, fuente, ancho):
    """Reparte el texto en líneas que quepan en `ancho` píxeles"""
    lineas, actual = [], ""
    for palabra in texto.split():
        prueba = f"{actual} {palabra}".strip()
        if dibujo.textlength(prueba, font=fuente) <= ancho:
            actual = prueba
        else:
            if actual:
                lineas.append(actual)
            actual = palabra
    if actual:
        lineas.append(actual)
    return lineas


@lru_cache(maxsize=256)
def tarjeta(titular, fase, partidos, medios, fecha):
    """PNG del caso. partidos: tupla; fecha: texto ya formateado"""
    img = Image.new("RGB", (ANCHO, ALTO), FONDO)
    d = ImageDraw.Draw(img)
    x0, ancho = 80, ANCHO - 160
    d.rectangle([0, 0, 12, ALTO], fill=GRAFITO)
    d.text((x0, 56), "Índice de corrupción en España · Últimas noticias", font=_fuente("normal", 26), fill=SECUNDARIO)

    # Fase (como en la web: fondo oscuro desde «juicio») y partidos
    y = 112
    etiqueta = (fase or "mención")[0].upper() + (fase or "mención")[1:]
    f_et = _fuente("negrita", 24)
    w = d.textlength(etiqueta, font=f_et) + 28
    d.rounded_rectangle([x0, y, x0 + w, y + 42], radius=6, fill=GRAFITO)
    d.text((x0 + 14, y + 7), etiqueta, font=f_et, fill="#ffffff")
    xp = x0 + w + 24
    for p in partidos:
        d.ellipse([xp, y + 13, xp + 16, y + 29], fill=PARTIDOS.get(p, PARTIDOS["Otro"]))
        nombre = "Otros" if p == "Otro" else p
        d.text((xp + 24, y + 6), nombre, font=_fuente("negrita", 26), fill=TEXTO)
        xp += 24 + d.textlength(nombre, font=_fuente("negrita", 26)) + 28

    # Titular: el mayor tamaño con el que quepa en 4 líneas
    for tam in (60, 54, 48, 42, 38):
        f_tit = _fuente("negrita", tam)
        lineas = _lineas(d, titular, f_tit, ancho)
        if len(lineas) <= 4:
            break
    lineas = lineas[:4]
    y = 190
    for linea in lineas:
        d.text((x0, y), linea, font=f_tit, fill=TEXTO)
        y += int(tam * 1.22)

    d.line([x0, ALTO - 96, ANCHO - 80, ALTO - 96], fill=EJE, width=2)
    pie = f"{fecha} · {'1 medio' if medios == 1 else f'{medios} medios'}"
    d.text((x0, ALTO - 74), pie, font=_fuente("normal", 26), fill=SECUNDARIO)
    dominio = "spaincorruption.jaterli.com"
    f_dom = _fuente("negrita", 26)
    d.text((ANCHO - 80 - d.textlength(dominio, font=f_dom), ALTO - 74), dominio, font=f_dom, fill=GRAFITO)

    salida = io.BytesIO()
    img.save(salida, "PNG", optimize=True)
    return salida.getvalue()
