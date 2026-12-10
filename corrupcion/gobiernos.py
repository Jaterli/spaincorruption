"""Gobiernos de España, para marcarlos en la gráfica y dar el índice medio de cada uno.

Fechas: toma de posesión del presidente y cese (BOE). Al investir un nuevo presidente,
cerrar el último tramo y añadir el nuevo Gobierno.
"""
from datetime import date

GOBIERNOS = [
    {"nombre": "Rajoy II", "partidos": "PP", "desde": "2016-10-31", "hasta": "2018-06-01"},
    {"nombre": "Sánchez I", "partidos": "PSOE", "desde": "2018-06-02", "hasta": "2020-01-07"},
    {"nombre": "Sánchez II", "partidos": "PSOE y Unidas Podemos", "desde": "2020-01-08", "hasta": "2023-11-16"},
    {"nombre": "Sánchez III", "partidos": "PSOE y Sumar", "desde": "2023-11-17", "hasta": "2026-11-30"},
    # Real Decreto 1084/2026: cese tras las elecciones del 29-N; sigue en funciones hasta la investidura
    {"nombre": "Sánchez III (en funciones)", "partidos": "PSOE y Sumar", "desde": "2026-12-01", "hasta": None},
]


def gobierno_del_mes(periodo: str):
    """Gobierno que ocupaba la mayor parte del mes AAAA-MM (el del día 15)."""
    dia = date.fromisoformat(periodo + "-15")
    for g in GOBIERNOS:
        if date.fromisoformat(g["desde"]) <= dia and (g["hasta"] is None or dia <= date.fromisoformat(g["hasta"])):
            return g
    return None
