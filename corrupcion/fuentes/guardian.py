"""The Guardian Open Platform: archivo desde 1999, en inglés.
Necesita una clave gratuita: https://open-platform.theguardian.com/access/"""
import time
from datetime import date

import requests

from .. import config
from ..texto import clave_historia

URL = "https://content.guardianapis.com/search"
CONSULTA = 'Spain AND (corruption OR bribery OR embezzlement OR "money laundering" OR graft)'


def descargar(desde: date, hasta: date, consulta: str = CONSULTA, log=print):
    clave = config.get("GUARDIAN_API_KEY")
    if not clave:
        raise SystemExit("Falta GUARDIAN_API_KEY en .env. Pide una clave gratuita en "
                         "https://open-platform.theguardian.com/access/")
    pagina, total = 1, 1
    while pagina <= total:
        r = requests.get(URL, params={
            "q": consulta, "from-date": desde.isoformat(), "to-date": hasta.isoformat(),
            "page-size": 50, "page": pagina, "order-by": "oldest",
            "show-fields": "trailText", "api-key": clave,
        }, timeout=60)
        if r.status_code in (401, 403):
            raise SystemExit("The Guardian rechazó la clave (GUARDIAN_API_KEY). Revisa el .env.")
        r.raise_for_status()
        resp = r.json()["response"]
        total = resp.get("pages", 0)
        lote = []
        for x in resp.get("results", []):
            titulo = x["webTitle"].strip()
            lote.append({
                "url": x["webUrl"], "titulo": titulo,
                "resumen": (x.get("fields") or {}).get("trailText"),
                "fecha": x["webPublicationDate"][:10], "medio": "theguardian.com",
                "idioma": "English", "fuente": "guardian", "historia": clave_historia(titulo),
            })
        log(f"  Guardian página {pagina}/{total}: {len(lote)} artículos")
        yield lote
        pagina += 1
        time.sleep(1)
