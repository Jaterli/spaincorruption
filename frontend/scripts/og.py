"""Imágenes para compartir (Open Graph / X) de cada página: 1200×630, con el estilo del hero.

Azul marino con textura de puntos, la foto del hero a la derecha fundida con el azul, el logo y el
nombre de la web, y el título de la página en grande. Se generan una vez y se publican como ficheros
(public/og/*.jpg); hay que volver a generarlas solo si cambian los títulos o la foto:

    ..\\.venv\\Scripts\\python.exe scripts\\og.py        (desde frontend/)

Usa la tipografía Segoe UI de Windows; en otro sistema, cambia FUENTES por una TTF equivalente.
"""
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

AQUI = Path(__file__).resolve().parent.parent
SALIDA = AQUI / "public" / "og"
FOTO = AQUI / "public" / "hero" / "sobre-1600.webp"
FUENTES = {"negrita": "C:/Windows/Fonts/segoeuib.ttf", "normal": "C:/Windows/Fonts/segoeui.ttf"}
W, H = 1200, 630
AZUL = (13, 24, 40)
AZUL_CLARO = (157, 182, 218)

# archivo, título, subtítulo (los títulos, como el h1 de cada página)
PAGINAS = [
    ("portada", "Cuánta corrupción publica la prensa española, mes a mes", "Casos, gravedad, partidos y medios desde 2019"),
    ("ultimas", "Últimas noticias de corrupción", "Los casos de la última semana en la prensa española"),
    ("tribunales", "Lo que dicen los tribunales", "Sentencias, imputaciones y juicios por corrupción"),
    ("partidos", "Partidos implicados en casos de corrupción", "Evolución, fase judicial y casos con cada Gobierno"),
    ("acusaciones", "Quién acusa a quién de corrupción", "Acusaciones entre partidos en la prensa desde 2019"),
    ("medios", "Cómo cuenta la corrupción cada medio", "Enfoque PP − PSOE, tipo de noticias y ficha de cada medio"),
    ("metodologia", "Metodología", "Fuentes, clasificación con IA, precisión y datos abiertos"),
]


def fuente(tipo, tam):
    return ImageFont.truetype(FUENTES[tipo], tam)


def fondo():
    img = Image.new("RGB", (W, H), AZUL)
    # Foto a la derecha: el sobre queda en la parte izquierda del recorte, junto al texto
    foto = Image.open(FOTO).convert("RGB")
    foto = foto.resize((round(foto.width * H / foto.height), H), Image.LANCZOS)
    ancho = 700
    foto = foto.crop((60, 0, 60 + ancho, H))
    foto = Image.blend(foto, Image.new("RGB", foto.size, AZUL), 0.25)  # algo más oscura, como en el hero
    mascara = Image.new("L", foto.size, 0)
    d = ImageDraw.Draw(mascara)
    inicio, fin = 60, 360  # de transparente a opaca, de izquierda a derecha
    for x in range(ancho):
        d.line([(x, 0), (x, H)], fill=max(0, min(255, round(255 * (x - inicio) / (fin - inicio)))))
    img.paste(foto, (W - ancho, 0), mascara)
    # Textura de puntos sobre todo
    capa = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(capa)
    for y in range(12, H, 24):
        for x in range(12, W, 24):
            d.ellipse([x - 1, y - 1, x + 1, y + 1], fill=(150, 182, 230, 45))
    return Image.alpha_composite(img.convert("RGBA"), capa)


def logo(d, x, y, t=56):
    """El dibujo del favicon (public/favicon.svg), a tamaño t"""
    e = t / 32
    d.rounded_rectangle([x, y, x + t, y + t], radius=round(7 * e), fill=(59, 64, 72))
    puntos = [(6, 22), (11, 16), (15, 19), (20, 10), (26, 14)]
    d.line([(x + px * e, y + py * e) for px, py in puntos], fill="white", width=round(2.6 * e), joint="curve")
    cx, cy, r = x + 20 * e, y + 10 * e, 2.2 * e
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill="white")


def lineas(d, texto, f, ancho):
    out, actual = [], ""
    for palabra in texto.split():
        prueba = f"{actual} {palabra}".strip()
        if d.textlength(prueba, font=f) <= ancho:
            actual = prueba
        else:
            out.append(actual)
            actual = palabra
    return out + [actual]


def imagen(titulo, subtitulo):
    img = fondo()
    d = ImageDraw.Draw(img)
    logo(d, 64, 56)
    d.text((136, 84), "Índice de corrupción en España", font=fuente("negrita", 30), fill="white", anchor="lm")
    # Título: el mayor tamaño con el que quepa en 3 líneas de 640 px
    for tam in (66, 60, 54, 48):
        f = fuente("negrita", tam)
        ls = lineas(d, titulo, f, 640)
        if len(ls) <= 3:
            break
    alto = round(tam * 1.18)
    y = 330 - (len(ls) * alto) // 2 - 10
    for linea in ls:
        d.text((64, y), linea, font=f, fill="white")
        y += alto
    d.text((64, y + 14), subtitulo, font=fuente("normal", 28), fill=AZUL_CLARO)
    d.text((64, 568), "spaincorruption.jaterli.com", font=fuente("normal", 24), fill=AZUL_CLARO, anchor="lm")
    return img.convert("RGB")


if __name__ == "__main__":
    SALIDA.mkdir(parents=True, exist_ok=True)
    for archivo, titulo, sub in PAGINAS:
        ruta = SALIDA / f"{archivo}.jpg"
        imagen(titulo, sub).save(ruta, "JPEG", quality=86, optimize=True, progressive=True)
        print(f"{ruta.relative_to(AQUI)}  {ruta.stat().st_size // 1024} KB")
