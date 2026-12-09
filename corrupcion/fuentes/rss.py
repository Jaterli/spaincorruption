"""RSS de medios españoles.

Complementa a GDELT con titulares del día. Los RSS no tienen histórico: cada lectura
devuelve las últimas noticias de cada medio, así que la app va acumulando archivo
desde el día en que empieza a leerlos. Por eso conviene leerlos varias veces al día.

Solo se guarda el titular, el enlace, la fecha y el arranque del resumen (sin HTML):
la web enlaza siempre al medio original.
"""
import html
import re
import time
from datetime import date, datetime, timezone

import feedparser
import requests

from ..texto import clave_historia

# Comprobados en diciembre de 2026. Se descartaron: RTVE (feed abandonado en 2022),
# Público (404), El Periódico (406) y La Razón (503).
FEEDS = {
    "elpais.com": "https://feeds.elpais.com/mrss-s/pages/ep/site/elpais.com/section/espana/portada",
    "eldiario.es": "https://www.eldiario.es/rss/politica/",
    "elmundo.es": "https://e00-elmundo.uecdn.es/elmundo/rss/espana.xml",
    "abc.es": "https://www.abc.es/rss/2.0/espana/",
    "lavanguardia.com": "https://www.lavanguardia.com/rss/politica.xml",
    "elconfidencial.com": "https://rss.elconfidencial.com/espana/",
    "europapress.es": "https://www.europapress.es/rss/rss.aspx?ch=00066",
    "20minutos.es": "https://www.20minutos.es/rss/nacional/",
    "infolibre.es": "https://www.infolibre.es/rss/",
    "elespanol.com": "https://www.elespanol.com/rss/espana/",
}
CABECERAS = {"User-Agent": "Mozilla/5.0 (indice-corrupcion-es)"}
MAX_RESUMEN = 300


def _texto(fragmento_html: str) -> str:
    t = re.sub(r"<[^>]+>", " ", fragmento_html or "")
    t = re.sub(r"\s+", " ", html.unescape(t)).strip()
    return t[:MAX_RESUMEN]


def _fecha(entrada):
    st = entrada.get("published_parsed") or entrada.get("updated_parsed")
    if not st:
        return date.today().isoformat()
    return datetime(*st[:6], tzinfo=timezone.utc).date().isoformat()


def leer_feed(medio: str, url: str):
    r = requests.get(url, headers=CABECERAS, timeout=30)
    r.raise_for_status()
    feed = feedparser.parse(r.content)
    noticias = []
    for e in feed.entries:
        enlace, titulo = e.get("link"), (e.get("title") or "").strip()
        if not enlace or not titulo:
            continue
        noticias.append({
            "url": enlace, "titulo": titulo, "resumen": _texto(e.get("summary")),
            "fecha": _fecha(e), "medio": medio, "idioma": "Spanish", "fuente": "rss",
            "historia": clave_historia(titulo),
        })
    return noticias


def descargar(log=print):
    """Lee todos los feeds. Un feed caído no detiene a los demás."""
    errores = []
    for medio, url in FEEDS.items():
        try:
            lote = leer_feed(medio, url)
            log(f"  RSS {medio}: {len(lote)} noticias")
            yield lote
        except Exception as e:
            errores.append(f"{medio}: {e}")
            log(f"  RSS {medio}: error ({e})")
        time.sleep(0.5)
    if errores and len(errores) == len(FEEDS):
        raise RuntimeError("todos los RSS fallaron: " + "; ".join(errores))
