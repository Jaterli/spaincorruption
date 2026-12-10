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

Antes de guardar, una segunda llamada al modelo revisa cada texto contra los titulares y descarta
los que añaden o cambian algún dato (se vuelven a redactar en la siguiente pasada). Solo se
publica lo que ha pasado esa revisión (contexto no nulo).

Tabla casos_resumen: historia -> resumen y contexto, con la gravedad del caso cuando se redactó
(si el caso se agrava, se vuelve a redactar).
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
        "type": "object", "additionalProperties": False, "required": ["i", "t", "c"],
        "properties": {"i": {"type": "integer"}, "t": {"type": "string"}, "c": {"type": "string"}}}}},
}

PROMPT = """Redactas los titulares de una web que recopila noticias de corrupción en España.

Para cada caso recibes los titulares que publicaron distintos medios y la fase judicial que
hemos detectado. Escribe para cada caso, en español:
  t: UN titular nuevo, de 8 a 22 palabras.
  c: un párrafo de 1 o 2 frases (20 a 60 palabras) que cuente qué ha pasado, solo con lo que
     dicen los titulares. Si no dan para más, una frase basta.

Reglas:
- Con tus propias palabras: no copies ninguno de los titulares; cambia la estructura y el vocabulario,
  y empieza la frase de forma distinta a como empiezan los titulares.
- Solo hechos que estén en los titulares: no añadas nombres, cifras, cargos, partidos, lugares ni
  fechas. Tampoco cargos o descripciones de personas que conozcas por tu cuenta: si el titular dice
  «Zapatero» o «Sánchez», escribe eso, no «el expresidente» ni «el presidente del Gobierno».
  Ni circunstancias que no se dicen («en el juicio», «inmigrantes», «la localidad malagueña»).
- Respeta la fase: si nadie ha sido condenado, no digas «condenado»; usa «investigado»,
  «imputado», «acusado», «presunto»... como los titulares. Una absolución o un archivo, tal cual.
- Si es una opinión, una acusación política o una declaración, atribúyela: «X acusa a Y de...»,
  «Según X...». No la presentes como un hecho. Un titular que empieza por un nombre y dos puntos
  («Susana Escribano: ...») suele ser una columna de opinión: «Una columna de X sostiene que...».
- Tono neutro: sin adjetivos valorativos, sin comillas de los titulares, sin exclamaciones.
- Vocabulario corriente: «alcalde», «exalcalde», «juez», «condena» (no «regidor», «edil» como
  sinónimo rebuscado, «exregente», «sanción» por «condena»...).
- Si los titulares mezclan hechos distintos, resume el más repetido.
- En el párrafo, lo mismo: solo lo que dicen los titulares, con «presunto» y «según».
- Tribunales, fiscalías, cuerpos policiales e instituciones, con el nombre exacto que dan los
  titulares: no deduzcas cuál hizo qué (si el titular dice «el TSJA», no escribas «la Audiencia»).
- Nada de frases de relleno sobre cómo sigue el proceso («la causa continúa», «se investiga»)
  si los titulares no lo dicen.
- La fase detectada es solo para que elijas bien los verbos: no la menciones ni hables de «fase».

Devuelve SOLO este JSON, con una entrada por caso y en el mismo orden:
{{"r": [{{"i": 1, "t": "...", "c": "..."}}]}}

Casos:
{casos}"""


def pendientes(con, dias=DIAS):
    """Casos con noticias en los últimos `dias` sin resumen, o que se han agravado desde el suyo."""
    filas = con.execute("""
        WITH recientes AS (
            SELECT DISTINCT historia FROM noticias WHERE relevante AND fecha >= current_date - %s::int
        )
        SELECT n.historia, n.titulo, n.fecha, n.gravedad, n.fase, n.medio, r.gravedad AS gravedad_resumen,
               r.contexto IS NULL AND r.historia IS NOT NULL AS sin_contexto
        FROM noticias n JOIN recientes USING (historia)
        LEFT JOIN casos_resumen r USING (historia)
        WHERE n.relevante
        ORDER BY n.historia, n.gravedad DESC, n.fecha""", [dias]).fetchall()
    casos = {}
    for f in filas:
        c = casos.setdefault(f["historia"], {"historia": f["historia"], "gravedad": f["gravedad"], "fase": f["fase"],
                                             "ultima": f["fecha"], "titulos": [], "medios": set(),
                                             "previa": f["gravedad_resumen"], "sin_contexto": f["sin_contexto"]})
        c["ultima"] = max(c["ultima"], f["fecha"])
        c["medios"].add(f["medio"])
        if f["titulo"] not in c["titulos"] and len(c["titulos"]) < MAX_TITULARES:
            c["titulos"].append(f["titulo"])
    lista = [c for c in casos.values()
             if (c["gravedad"] >= GRAVEDAD_MINIMA or len(c["medios"]) >= MEDIOS_MINIMOS)
             and (c["previa"] is None or c["previa"] < c["gravedad"] or c["sin_contexto"])]
    return sorted(lista, key=lambda c: c["ultima"], reverse=True)


def _parecido(a, b):
    pa, pb = set(normalizar(a).split()), set(normalizar(b).split())
    return len(pa & pb) / (len(pa | pb) or 1)


ESQUEMA_REVISION = {
    "type": "object", "additionalProperties": False, "required": ["r"],
    "properties": {"r": {"type": "array", "items": {
        "type": "object", "additionalProperties": False, "required": ["i", "ok", "motivo"],
        "properties": {"i": {"type": "integer"}, "ok": {"type": "boolean"}, "motivo": {"type": "string"}}}}},
}

PROMPT_REVISION = """Revisas textos que resumen titulares de prensa sobre corrupción. Para cada caso,
compara el TEXTO con los TITULARES originales y responde si el texto es fiel.

ok = false si el texto:
- añade cualquier dato que no esté en los titulares: nombres, cargos o profesiones («exfiscal»,
  «empresario»...), relaciones entre personas, instituciones, cifras, fechas, lugares o quién hizo qué;
- cambia un dato: otro tribunal u organismo, otra cifra, otra persona;
- presenta la situación judicial más grave o más leve que los titulares (p. ej. «condenado» si
  solo está investigado, o un hecho como probado si los titulares dicen «presunto»);
- presenta como hecho lo que en los titulares es una opinión o acusación de alguien (un titular
  que empieza por un nombre y dos puntos suele ser una columna de opinión: debe atribuirse).
Reformular con otras palabras, resumir u omitir detalles NO es motivo para rechazar.

Devuelve SOLO este JSON, una entrada por caso y en el mismo orden (motivo: vacío si ok es true):
{{"r": [{{"i": 1, "ok": true, "motivo": ""}}]}}

Casos:
{casos}"""


def revisar_lote(casos, textos, modelo=None):
    """Segunda comprobación: ¿añade o cambia algún dato? -> [(fiel, motivo)]"""
    bloques = []
    for i, (c, (t, contexto)) in enumerate(zip(casos, textos), 1):
        originales = "\n".join(f"- {x[:300]}" for x in c["titulos"])
        bloques.append(f"Caso {i}\nTITULARES:\n{originales}\nTEXTO: {t}. {contexto}")
    respuesta = pedir_json(PROMPT_REVISION.format(casos="\n\n".join(bloques)), ESQUEMA_REVISION, "revision", modelo)
    veredictos = {int(e["i"]): (bool(e["ok"]), e.get("motivo") or "") for e in respuesta["r"]}
    if len(veredictos) != len(casos):
        raise ValueError(f"la revisión devolvió {len(veredictos)} veredictos para {len(casos)} casos")
    return [veredictos[i] for i in range(1, len(casos) + 1)]


def redactar_lote(casos, modelo=None):
    """[{titulos, fase}] -> [(titular, contexto) o None] (None: copió un titular o no vale; se reintentará)"""
    bloques = []
    for i, c in enumerate(casos, 1):
        lineas = "\n".join(f"- {t[:300]}" for t in c["titulos"])
        bloques.append(f"Caso {i} (fase detectada: {c['fase'] or 'mención'}):\n{lineas}")
    respuesta = pedir_json(PROMPT.format(casos="\n\n".join(bloques)), ESQUEMA, "resumenes", modelo)
    textos = {int(e["i"]): ((e.get("t") or "").strip(), (e.get("c") or "").strip()) for e in respuesta["r"]}
    if len(textos) != len(casos):
        raise ValueError(f"el modelo devolvió {len(textos)} resúmenes para {len(casos)} casos")
    salida = []
    for i, c in enumerate(casos, 1):
        t, contexto = textos.get(i, ("", ""))
        t = t.rstrip(".")
        copiado = any(_parecido(t, x) > MAX_PARECIDO for x in c["titulos"])
        # Sin restos de las instrucciones en el texto («fase detectada»)
        filtrado = "fase" in normalizar(contexto) or "detectad" in normalizar(contexto)
        valido = t and not copiado and not filtrado and 20 <= len(t) <= 220 and 40 <= len(contexto) <= 600
        salida.append((t, contexto) if valido else None)
    # Los que pasan las comprobaciones locales, a la revisión: fuera los que añaden o cambian datos
    pendientes_revision = [(k, c, r) for k, (c, r) in enumerate(zip(casos, salida)) if r]
    if pendientes_revision:
        veredictos = revisar_lote([c for _, c, _ in pendientes_revision], [r for _, _, r in pendientes_revision], modelo)
        for (k, _, _), (fiel, _motivo) in zip(pendientes_revision, veredictos):
            if not fiel:
                salida[k] = None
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
            historias = [c["historia"] for c, _ in validos]
            con.execute("""
                INSERT INTO casos_resumen (historia, resumen, contexto, gravedad, modelo)
                SELECT h, r, x.c, g, %s FROM unnest(%s::text[], %s::text[], %s::text[], %s::real[]) AS x(h, r, c, g)
                ON CONFLICT (historia) DO UPDATE SET resumen = EXCLUDED.resumen, contexto = EXCLUDED.contexto,
                    gravedad = EXCLUDED.gravedad, modelo = EXCLUDED.modelo, creado = now()""",
                [modelo, historias, [r[0] for _, r in validos], [r[1] for _, r in validos],
                 [c["gravedad"] for c, _ in validos]])
            # Cada caso con resumen tiene su página, con un id que ya no cambia
            con.execute("""
                INSERT INTO casos_pagina (id, historia)
                SELECT left(md5(h), 10), h FROM unnest(%s::text[]) AS h
                WHERE NOT EXISTS (SELECT 1 FROM casos_pagina p WHERE p.historia = h)
                ON CONFLICT (id) DO NOTHING""", [historias])
        hechos += len(validos)
        time.sleep(pausa)
    log(f"Resúmenes: {hechos} casos redactados con {modelo}, {len(casos) - hechos} pendientes")
    return hechos
