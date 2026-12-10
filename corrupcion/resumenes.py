"""Resumen propio de cada caso reciente, redactado por IA a partir de sus titulares.

La sección de últimas noticias no reproduce los titulares de los medios: muestra un titular
nuevo por caso, escrito con otras palabras, y cita los medios que lo publicaron con enlace a
cada noticia. Así es contenido propio (posiciona, y no duplica a los medios) y la cita queda
reducida a nombre y enlace.

El riesgo es que la redacción cambie los hechos (de «investigado» a «condenado»). Por eso:
  - el modelo recibe la fase que detectan nuestras reglas y la orden de respetarla;
  - solo puede usar hechos de los titulares, sin datos nuevos ni adjetivos;
  - la fase, la gravedad y los partidos que se muestran no salen del resumen, sino de las reglas
    y del clasificador;
  - se descarta el resumen que copia un titular;
  - la página avisa de que es un resumen automático y enlaza las noticias originales.

Tabla casos_resumen: historia -> resumen, con la gravedad del caso cuando se redactó (si el
caso se agrava, se vuelve a redactar).
"""
import time

from . import config
from .partidos import CuotaAgotada, pedir_json
from .texto import normalizar

DIAS = 7
LOTE = 20
MAX_TITULARES = 5
# Qué casos entran en la sección (y se redactan): de «denuncia o investigación» en adelante, o
# los que publican varios medios. Fuera quedan las columnas de opinión sueltas
GRAVEDAD_MINIMA = 3
MEDIOS_MINIMOS = 3
# Un resumen que comparte más de esta parte de sus palabras con un titular es una copia
MAX_PARECIDO = 0.85

ESQUEMA = {
    "type": "object", "additionalProperties": False, "required": ["r"],
    "properties": {"r": {"type": "array", "items": {
        "type": "object", "additionalProperties": False, "required": ["i", "t"],
        "properties": {"i": {"type": "integer"}, "t": {"type": "string"}}}}},
}

PROMPT = """Redactas los titulares de una web que recopila noticias de corrupción en España.

Para cada caso recibes los titulares que publicaron distintos medios y la fase judicial que
hemos detectado. Escribe UN titular nuevo por caso, en español, de 8 a 22 palabras.

Reglas:
- Con tus propias palabras: no copies ninguno de los titulares; cambia la estructura y el vocabulario,
  y empieza la frase de forma distinta a como empiezan los titulares.
- Solo hechos que estén en los titulares: no añadas nombres, cifras, cargos, partidos ni fechas.
- Respeta la fase: si nadie ha sido condenado, no digas «condenado»; usa «investigado»,
  «imputado», «acusado», «presunto»... como los titulares. Una absolución o un archivo, tal cual.
- Si es una opinión, una acusación política o una declaración, atribúyela: «X acusa a Y de...»,
  «Según X...». No la presentes como un hecho.
- Tono neutro: sin adjetivos valorativos, sin comillas de los titulares, sin exclamaciones.
- Si los titulares mezclan hechos distintos, resume el más repetido.

Devuelve SOLO este JSON, con una entrada por caso y en el mismo orden:
{{"r": [{{"i": 1, "t": "..."}}]}}

Casos:
{casos}"""


def pendientes(con, dias=DIAS):
    """Casos con noticias en los últimos `dias` sin resumen, o que se han agravado desde el suyo."""
    filas = con.execute("""
        WITH recientes AS (
            SELECT DISTINCT historia FROM noticias WHERE relevante AND fecha >= current_date - %s::int
        )
        SELECT n.historia, n.titulo, n.fecha, n.gravedad, n.fase, n.medio, r.gravedad AS gravedad_resumen
        FROM noticias n JOIN recientes USING (historia)
        LEFT JOIN casos_resumen r USING (historia)
        WHERE n.relevante
        ORDER BY n.historia, n.gravedad DESC, n.fecha""", [dias]).fetchall()
    casos = {}
    for f in filas:
        c = casos.setdefault(f["historia"], {"historia": f["historia"], "gravedad": f["gravedad"], "fase": f["fase"],
                                             "ultima": f["fecha"], "titulos": [], "medios": set(),
                                             "previa": f["gravedad_resumen"]})
        c["ultima"] = max(c["ultima"], f["fecha"])
        c["medios"].add(f["medio"])
        if f["titulo"] not in c["titulos"] and len(c["titulos"]) < MAX_TITULARES:
            c["titulos"].append(f["titulo"])
    lista = [c for c in casos.values()
             if (c["gravedad"] >= GRAVEDAD_MINIMA or len(c["medios"]) >= MEDIOS_MINIMOS)
             and (c["previa"] is None or c["previa"] < c["gravedad"])]
    return sorted(lista, key=lambda c: c["ultima"], reverse=True)


def _parecido(a, b):
    pa, pb = set(normalizar(a).split()), set(normalizar(b).split())
    return len(pa & pb) / (len(pa | pb) or 1)


def redactar_lote(casos, modelo=None):
    """[{titulos, fase}] -> [resumen o None] (None: copió un titular; se reintentará)"""
    bloques = []
    for i, c in enumerate(casos, 1):
        lineas = "\n".join(f"- {t[:300]}" for t in c["titulos"])
        bloques.append(f"Caso {i} (fase detectada: {c['fase'] or 'mención'}):\n{lineas}")
    respuesta = pedir_json(PROMPT.format(casos="\n\n".join(bloques)), ESQUEMA, "resumenes", modelo)
    textos = {int(e["i"]): (e.get("t") or "").strip() for e in respuesta["r"]}
    if len(textos) != len(casos):
        raise ValueError(f"el modelo devolvió {len(textos)} resúmenes para {len(casos)} casos")
    salida = []
    for i, c in enumerate(casos, 1):
        t = textos.get(i, "").rstrip(".")
        copiado = any(_parecido(t, x) > MAX_PARECIDO for x in c["titulos"])
        salida.append(t if t and not copiado and 20 <= len(t) <= 220 else None)
    return salida


def resumir_pendientes(con, max_peticiones=None, dias=DIAS, log=print):
    from .partidos import modelo_configurado
    casos = pendientes(con, dias)
    if not casos:
        return 0
    modelo = modelo_configurado()
    pausa = float(config.get("LLM_PAUSA", 4))
    hechos = peticiones = 0
    for k in range(0, len(casos), LOTE):
        if max_peticiones is not None and peticiones >= max_peticiones:
            break
        lote = casos[k:k + LOTE]
        peticiones += 1
        try:
            resumenes = redactar_lote(lote)
        except CuotaAgotada as e:
            log(f"Resúmenes: cuota de {modelo} agotada ({e})")
            break
        except Exception as e:
            log(f"Resúmenes: lote fallido ({e}); queda pendiente")
            continue
        validos = [(c, r) for c, r in zip(lote, resumenes) if r]
        if validos:
            con.execute("""
                INSERT INTO casos_resumen (historia, resumen, gravedad, modelo)
                SELECT h, r, g, %s FROM unnest(%s::text[], %s::text[], %s::real[]) AS x(h, r, g)
                ON CONFLICT (historia) DO UPDATE SET resumen = EXCLUDED.resumen, gravedad = EXCLUDED.gravedad,
                    modelo = EXCLUDED.modelo, creado = now()""",
                [modelo, [c["historia"] for c, _ in validos], [r for _, r in validos], [c["gravedad"] for c, _ in validos]])
        hechos += len(validos)
        time.sleep(pausa)
    log(f"Resúmenes: {hechos} casos redactados con {modelo}, {len(casos) - hechos} pendientes")
    return hechos
