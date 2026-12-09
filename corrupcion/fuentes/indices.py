"""Índices internacionales anuales de percepción de la corrupción en España.

  ipc   Índice de Percepción de la Corrupción de Transparency International (0-100,
        más alto = menos corrupción percibida). Vía el CSV de Our World in Data.
  wgi   Control de la Corrupción del Banco Mundial (Worldwide Governance Indicators),
        puntuación 0-100 (más alto = mejor control). Licencia CC BY 4.0.
"""
import csv
import io

import requests

CABECERAS = {"User-Agent": "Mozilla/5.0 (indice-corrupcion-es)"}
URL_IPC = ("https://ourworldindata.org/grapher/corruption-perceptions-index.csv"
           "?v=1&csvType=full&useColumnShortNames=true")
URL_WGI = ("https://api.worldbank.org/v2/country/ESP/indicator/GOV_WGI_CC_SC"
           "?format=json&per_page=200")


def ipc():
    r = requests.get(URL_IPC, headers=CABECERAS, timeout=60)
    r.raise_for_status()
    filas = []
    for f in csv.DictReader(io.StringIO(r.content.decode("utf-8-sig"))):
        if f.get("code") == "ESP" and f.get("cpi_score"):
            filas.append((int(f["year"]), "ipc", float(f["cpi_score"])))
    if not filas:
        raise RuntimeError("el CSV del IPC no trae datos de España (¿ha cambiado el formato?)")
    return filas


def wgi():
    r = requests.get(URL_WGI, headers=CABECERAS, timeout=60)
    r.raise_for_status()
    datos = r.json()
    if len(datos) < 2 or not datos[1]:
        raise RuntimeError(f"respuesta inesperada del Banco Mundial: {str(datos)[:200]}")
    return [(int(x["date"]), "wgi", round(float(x["value"]), 2))
            for x in datos[1] if x.get("value") is not None]
