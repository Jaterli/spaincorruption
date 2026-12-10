"""Repositorio de datos sobre procesos por corrupción del CGPJ.

https://www.poderjudicial.es/cgpj/es/Temas/Transparencia/Repositorio-de-datos-sobre-procesos-por-corrupcion/

Publica un Excel por año («Informe anual AAAA Resumen nacional») con una hoja por
tipo de órgano judicial. Se extraen tres cifras nacionales por año:

  procesados    personas físicas y jurídicas con auto de procesamiento o de apertura
                de juicio oral (fase de instrucción)
  condenas      sentencias condenatorias (total o parcialmente) de todos los órganos
  absoluciones  sentencias absolutorias

Validación: la suma de «procesados» de 2025 (127) coincide con la nota de prensa del
CGPJ de ese año.
"""
import io
import re
import time
import unicodedata
from urllib.parse import quote, urljoin

import requests

BASE = "https://www.poderjudicial.es"
LISTADO = (BASE + "/cgpj/es/Temas/Transparencia/Repositorio-de-datos-sobre-procesos-por-corrupcion/"
           "Ficheros-reutilizables/")
PERIODO_ANUAL = "f8b50c3bb1b0a210VgnVCM100000cb34e20a____"
CABECERAS = {"User-Agent": "Mozilla/5.0 (indice-corrupcion-es)"}
PRIMER_ANIO = 2015


def _norm(t) -> str:
    t = unicodedata.normalize("NFKD", str(t or ""))
    return re.sub(r"\s+", " ", "".join(c for c in t if not unicodedata.combining(c))).strip().lower()


def _get(url):
    r = requests.get(url, headers=CABECERAS, timeout=60)
    r.raise_for_status()
    time.sleep(1)  # ser amables con el servidor del CGPJ
    return r


def url_excel_anual(anio: int):
    """Devuelve la URL del Excel «Resumen nacional» de un año, o None si no existe."""
    listado = _get(f"{LISTADO}?filtroAnio={anio}&filtroPeriodo={PERIODO_ANUAL}").text
    m = re.search(r'href="([^"]+)"[^>]*>[^<]*Resumen nacional', listado, re.I)
    if not m:
        return None
    ficha = _get(urljoin(BASE, m.group(1))).text
    x = re.search(r'href="([^"]+\.xlsx?)"', ficha, re.I)
    if not x:
        return None
    # La ruta trae espacios y tildes: se codifica en UTF-8
    return urljoin(BASE, quote(x.group(1), safe="/:%"))


# ---------------- Lectura del Excel ----------------

def _filas(ws):
    return [list(r) for r in ws.iter_rows(values_only=True)]


def _num(v):
    return v if isinstance(v, (int, float)) and not isinstance(v, bool) else 0


def _es_total(etiqueta) -> bool:
    return _norm(etiqueta) in ("espana", "total")


def _etiqueta(fila):
    return next((c for c in fila if isinstance(c, str) and c.strip()), None)


def _fila_total(filas, desde=0):
    for i in range(desde, len(filas)):
        if _es_total(_etiqueta(filas[i])):
            return filas[i]
    return None


def _procesados(hoja_filas, nombre):
    """Personas en fase de instrucción: suma de las columnas por sexo y origen (y
    personas jurídicas) en la fila del total nacional."""
    n = _norm(nombre)
    filas = hoja_filas
    if n in ("ji acusados", "jci procesados"):
        tot = _fila_total(filas)
        return sum(_num(v) for v in tot) if tot else 0
    if n == "tsj fase instruccion":
        tot = _fila_total(filas)
        # Solo las 6 primeras cifras (personas por sexo y origen); después vienen
        # número de procedimientos
        numeros = [v for v in tot if isinstance(v, (int, float))] if tot else []
        return sum(numeros[:6])
    if n == "ts instruccion":
        # Disposición vertical: etiqueta en una celda y valor a la derecha
        total = 0
        for f in filas:
            et = _norm(_etiqueta(f))
            if et.startswith(("hombre", "mujer")):
                total += sum(_num(v) for v in f)
        return total
    return 0


def _sentencias(filas):
    """Devuelve (condenas, absoluciones) de una hoja de terminación."""
    # 1) Disposición horizontal: una fila de cabeceras con «Sentencia ...»
    for i, f in enumerate(filas):
        cols = [(j, _norm(c)) for j, c in enumerate(f) if isinstance(c, str) and "sentencia" in _norm(c)]
        if len(cols) < 2:
            continue
        # Si las cabeceras se repiten por bloques (abreviados, sumarios, jurado, total),
        # el último bloque es el total
        grupos, actual = [], []
        for j, c in cols:
            if actual and "condenatoria con" in c and "condenatoria con" in actual[0][1]:
                grupos.append(actual)
                actual = []
            actual.append((j, c))
        grupos.append(actual)
        bloque = grupos[-1]
        tot = _fila_total(filas, i + 1)
        if tot is None:
            # Sin fila de total: sumar todas las filas de datos que siguen (p. ej. AN)
            datos = [r for r in filas[i + 1:] if _etiqueta(r) and any(_num(v) for v in r)]
            tot = [sum(_num(r[j]) if j < len(r) else 0 for r in datos) for j in range(max(map(len, datos), default=0))]
        conde = sum(_num(tot[j]) for j, c in bloque if "condenatoria" in c and j < len(tot))
        absol = sum(_num(tot[j]) for j, c in bloque if "absolutoria" in c and j < len(tot))
        return conde, absol
    # 2) Disposición vertical: etiqueta en una fila y valor a la derecha
    conde = absol = 0
    for f in filas:
        et = _norm(_etiqueta(f))
        valores = [_num(v) for v in f if isinstance(v, (int, float))]
        if not valores:
            continue
        if "condenatoria" in et:
            conde += valores[-1]
        elif "absolutoria" in et:
            absol += valores[-1]
    return conde, absol


def leer_excel(contenido: bytes) -> dict:
    import openpyxl

    wb = openpyxl.load_workbook(io.BytesIO(contenido), data_only=True, read_only=True)
    res = {"procesados": 0, "condenas": 0, "absoluciones": 0}
    for ws in wb.worksheets:
        nombre = _norm(ws.title)
        filas = _filas(ws)
        res["procesados"] += _procesados(filas, nombre)
        if "terminacion" in nombre:
            c, a = _sentencias(filas)
            res["condenas"] += c
            res["absoluciones"] += a
        elif nombre == "ts enjuiciamiento":
            c, a = _sentencias(filas)
            res["condenas"] += c
            res["absoluciones"] += a
    return {k: int(v) for k, v in res.items()}


def descargar(anios, log=print):
    """Devuelve filas (anio, metrica, valor) para los años con informe publicado."""
    filas = []
    for anio in anios:
        try:
            url = url_excel_anual(anio)
        except requests.RequestException as e:
            log(f"  CGPJ {anio}: error al buscar el informe ({e})")
            continue
        if not url:
            log(f"  CGPJ {anio}: sin informe anual publicado")
            continue
        datos = leer_excel(_get(url).content)
        log(f"  CGPJ {anio}: {datos}")
        filas += [(anio, k, v) for k, v in datos.items()]
    return filas
