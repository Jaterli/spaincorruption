"""Actualización automática de los datos.

Actualización diaria (actualizar):
  1. Descarga las noticias de los últimos días (GDELT, RSS y, si hay clave, The Guardian).
  2. Completa el histórico hacia atrás un tramo cada vez (RELLENO_DIAS_POR_EJECUCION),
     hasta llegar al inicio del archivo de GDELT (2017). Así la primera carga no
     bloquea el servidor durante horas y respeta los límites de GDELT.
  4. Puntúa las noticias nuevas.
  5. Una vez por semana, refresca las series anuales de contraste: CGPJ (procesos
     judiciales), Índice de Percepción de la Corrupción y Banco Mundial.

Lectura de RSS (actualizar_rss): cada hora, porque los RSS solo guardan las últimas
noticias de cada medio. Va en su propio hilo para no esperar a la descarga de GDELT.

Ficheros GKG de GDELT (actualizar_gkg): cada 15 minutos, en su propio hilo. Sustituyen
a la API de búsqueda para el día a día y alimentan la serie de cobertura y tono.

Se puede lanzar a mano (python cli.py actualizar), desde cron, o dejar que el
servidor la programe cada día (ACTUALIZACION_AUTOMATICA=1).
"""
import threading
import time
import traceback
from datetime import date, datetime, timedelta, timezone

from . import acusaciones, cache, clasificador, config, oficiales, historias, partidos, puntuacion, resumenes
from .db import (conexion, guardar_anuales, guardar_fichero_gkg, guardar_meta, insertar_noticias,
                 leer_meta, recalcular_serie_gkg)
from .fuentes import cgpj, gdelt, gkg, guardian, indices, rss

DIAS_RECIENTES = 3            # se vuelven a pedir por si GDELT indexa con retraso
_cerrojo = threading.Lock()   # evita dos actualizaciones a la vez en el mismo proceso


def _ahora():
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def _descargar(con, modulo, desde, hasta, log):
    n = 0
    for lote in modulo.descargar(desde, hasta, log=log):
        n += insertar_noticias(con, lote)
    return n


# pg advisory locks: una sola ejecución de cada tarea en todo el sistema
LLAVE_CERROJO = 727_001
LLAVE_RSS = 727_002
LLAVE_GKG = 727_003
_cerrojo_rss = threading.Lock()
_cerrojo_gkg = threading.Lock()


def _con_cerrojo(cerrojo_local, llave, tarea, log):
    """Ejecuta tarea(con) si nadie más (en este proceso ni en otro) la está ejecutando."""
    if not cerrojo_local.acquire(blocking=False):
        log("Ya hay una ejecución en curso en este proceso.")
        return None
    try:
        with conexion() as con:
            # Cerrojo en Postgres: evita que el servidor, otra réplica o la CLI
            # trabajen a la vez
            if not con.execute("SELECT pg_try_advisory_lock(%s) AS ok", (llave,)).fetchone()["ok"]:
                log("Otra ejecución está en curso (cerrojo en la base de datos).")
                return None
            try:
                return tarea(con)
            finally:
                # Las respuestas guardadas en la caché de la web dejan de valer (cache.py)
                try:
                    cache.marcar_cambio(con)
                except Exception:
                    log("Caché: no se pudo marcar el cambio de datos\n" + traceback.format_exc())
                con.execute("SELECT pg_advisory_unlock(%s)", (llave,))
    finally:
        cerrojo_local.release()


def actualizar(log=print):
    """Ejecuta una actualización completa. Devuelve un resumen, o None si no se pudo."""
    def tarea(con):
        try:
            return _actualizar(con, log)
        except Exception:
            log("Error en la actualización:\n" + traceback.format_exc())
            guardar_meta(con, "estado", "error")
            return None
    return _con_cerrojo(_cerrojo, LLAVE_CERROJO, tarea, log)


def actualizar_rss(log=print, forzar=False):
    """Lee los RSS y puntúa sus noticias. Rápido (unos segundos)."""
    def tarea(con):
        # Cada worker tiene su propio hilo de RSS: si otro acaba de leerlos, no repetir
        ultima = leer_meta(con, "ultima_rss")
        minutos = int(config.get("RSS_CADA_MINUTOS", 60))
        if not forzar and ultima and \
                datetime.now(timezone.utc) - datetime.fromisoformat(ultima) < timedelta(minutes=minutos / 2):
            return 0
        try:
            n = sum(insertar_noticias(con, lote) for lote in rss.descargar(log=log))
            p = puntuacion.puntuar_pendientes(con, fuente="rss", log=log)
            _agrupar_recientes(con, log)
            guardar_meta(con, "ultima_rss", _ahora())
            log(f"RSS: {n} noticias nuevas, {p} puntuadas")
            # Noticias judiciales del CGPJ (sección de tribunales): su RSS también es horario
            oficiales.actualizar(con, log)
            return n
        except Exception:
            log("Error leyendo RSS:\n" + traceback.format_exc())
            return None
    return _con_cerrojo(_cerrojo_rss, LLAVE_RSS, tarea, log)


def actualizar_gkg(log=print):
    """Procesa los ficheros GKG pendientes, del más antiguo al más reciente."""
    def tarea(con):
        try:
            ultimo = gkg.ultimo_disponible()
        except Exception as e:
            log(f"GKG: no se pudo consultar el último fichero ({e})")
            return None
        hecho = con.execute("SELECT max(momento) AS m FROM gkg_ficheros").fetchone()["m"]
        horas = float(config.get("GKG_HORAS_INICIALES", 24))
        if hecho is None:
            momento = ultimo - timedelta(hours=horas) + gkg.PASO
        else:
            # Tras una parada larga, no recuperar más de 7 días
            momento = max(hecho + gkg.PASO, ultimo - timedelta(days=7))
        maximo = int(config.get("GKG_MAX_FICHEROS", 200))
        dias, procesados, nuevas = set(), 0, 0
        while momento <= ultimo and procesados < maximo:
            try:
                noticias, est = gkg.procesar(momento)
            except gkg.FicheroNoDisponible:
                if datetime.now(timezone.utc) - momento < timedelta(hours=2):
                    break  # aún puede publicarse: se reintenta en la próxima ejecución
                guardar_fichero_gkg(con, momento, "falta")
            except Exception as e:
                log(f"GKG {gkg.ts(momento)}: error ({e}); se reintentará")
                break
            else:
                n = insertar_noticias(con, noticias)
                guardar_fichero_gkg(con, momento, "ok", est, n)
                nuevas += n
                dias.add(momento.date())
            procesados += 1
            momento += gkg.PASO
        recalcular_serie_gkg(con, dias)
        puntuadas = puntuacion.puntuar_pendientes(con, fuente="gkg", log=log) if nuevas else 0
        if nuevas:
            _agrupar_recientes(con, log)
        if procesados:
            guardar_meta(con, "ultima_gkg", _ahora())
            log(f"GKG: {procesados} ficheros, {nuevas} noticias nuevas, {puntuadas} puntuadas")
        _clasificar_casos(con, log)
        return procesados
    return _con_cerrojo(_cerrojo_gkg, LLAVE_GKG, tarea, log)


def _agrupar_recientes(con, log):
    """Une las noticias nuevas a casos parecidos de los últimos días (historias.py). Antes de
    clasificar los casos: así no se pregunta dos veces por el mismo"""
    try:
        historias.agrupar(con, desde=date.today() - timedelta(days=10), log=log)
    except Exception:
        log("Historias: error\n" + traceback.format_exc())


def _clasificar_casos(con, log):
    """La IA juzga los casos nuevos, y los recientes con noticias nuevas (clasificador.py): si
    son corrupción en España, el tipo de noticia, la fase y los partidos. De eso salen la
    gravedad del índice y el panel de partidos. Antes de los resúmenes: así no se redacta el
    titular de una opinión."""
    if not partidos.disponible():
        return
    try:
        clasificador.clasificar_pendientes(con, max_peticiones=int(config.get("CLASIFICADOR_PETICIONES", 4)), log=log)
    except Exception:
        log("Clasificador: error\n" + traceback.format_exc())
    # Quién acusa a quién: lo da ya el clasificador en la misma petición. Esto solo analiza las
    # acusaciones que se hayan quedado sin hacer (normalmente ninguna, así que no gasta nada)
    try:
        acusaciones.clasificar_pendientes(con, max_peticiones=int(config.get("ACUSACIONES_PETICIONES", 2)), log=log)
    except Exception:
        log("Acusaciones: error\n" + traceback.format_exc())
    # Resumen propio de los casos recientes (sección de últimas noticias), con el mismo modelo
    try:
        resumenes.resumir_pendientes(con, max_peticiones=int(config.get("RESUMENES_PETICIONES", 2)), log=log)
    except Exception:
        log("Resúmenes: error\n" + traceback.format_exc())


def actualizar_series_anuales(con, log=print):
    """CGPJ, IPC y Banco Mundial. Devuelve la lista de errores."""
    errores = []
    hoy = date.today()
    tareas = [
        ("cgpj", lambda: cgpj.descargar(range(cgpj.PRIMER_ANIO, hoy.year + 1), log=log)),
        ("ipc", indices.ipc),
        ("bancomundial", indices.wgi),
    ]
    for fuente, f in tareas:
        try:
            n = guardar_anuales(con, fuente, f())
            log(f"  Series anuales {fuente}: {n} valores")
        except Exception as e:
            errores.append(f"{fuente}: {e}")
    if not errores:
        guardar_meta(con, "ultimas_series_anuales", _ahora())
    return errores


def _gdelt_en_pausa(con) -> bool:
    hasta = leer_meta(con, "gdelt_pausa_hasta")
    return bool(hasta) and datetime.now(timezone.utc) < datetime.fromisoformat(hasta)


def _pausar_gdelt(con, resumen, log):
    """Tras un bloqueo (429), no volver a llamar a GDELT en unas horas: insistir lo alarga."""
    horas = float(config.get("GDELT_PAUSA_HORAS", 3))
    hasta = (datetime.now(timezone.utc) + timedelta(hours=horas)).replace(microsecond=0)
    guardar_meta(con, "gdelt_pausa_hasta", hasta.isoformat())
    resumen["errores"].append(f"GDELT bloqueado (429): en pausa hasta {hasta:%Y-%m-%d %H:%M} UTC")
    log(f"GDELT bloqueado: no se le vuelve a llamar hasta {hasta:%Y-%m-%d %H:%M} UTC")


def _actualizar(con, log):
    inicio = time.time()
    resumen = {"nuevas": 0, "puntuadas": 0, "errores": []}
    guardar_meta(con, "estado", "actualizando")
    guardar_meta(con, "inicio_ultima", _ahora())

    hoy = date.today()
    recientes_desde = hoy - timedelta(days=DIAS_RECIENTES)

    # 1. Noticias recientes
    log(f"Noticias recientes ({recientes_desde} → {hoy})")
    gdelt_activo = not _gdelt_en_pausa(con)
    if not gdelt_activo:
        log(f"GDELT en pausa hasta {leer_meta(con, 'gdelt_pausa_hasta')} (bloqueo anterior): se omite")
    gdelt_funciona = False  # True si GDELT ha devuelto algún artículo en esta ejecución
    if gdelt_activo:
        try:
            for lote in gdelt.descargar(recientes_desde, hoy, log=log):
                gdelt_funciona = gdelt_funciona or bool(lote)
                resumen["nuevas"] += insertar_noticias(con, lote)
        except gdelt.GdeltBloqueado:
            _pausar_gdelt(con, resumen, log)
            gdelt_activo = False
        except Exception as e:
            resumen["errores"].append(f"GDELT recientes: {e}")
    if config.get("GUARDIAN_API_KEY"):
        try:
            resumen["nuevas"] += _descargar(con, guardian, recientes_desde, hoy, log)
        except (Exception, SystemExit) as e:
            resumen["errores"].append(f"Guardian: {e}")
    try:
        resumen["nuevas"] += sum(insertar_noticias(con, lote) for lote in rss.descargar(log=log))
    except Exception as e:
        resumen["errores"].append(f"RSS: {e}")

    # 2. Relleno progresivo del histórico (hacia atrás)
    relleno = date.fromisoformat(leer_meta(con, "relleno_hasta", recientes_desde.isoformat()))
    dias = int(config.get("RELLENO_DIAS_POR_EJECUCION", 365))
    if gdelt_activo and relleno > gdelt.INICIO_ARCHIVO:
        desde = max(gdelt.INICIO_ARCHIVO, relleno - timedelta(days=dias))
        hasta = relleno - timedelta(days=1)
        log(f"Histórico ({desde} → {hasta})")
        # Semana a semana hacia atrás, guardando el avance para poder reanudar
        cursor = hasta
        try:
            while cursor >= desde:
                a = max(desde, cursor - timedelta(days=6))
                recibidas = 0
                for lote in gdelt.descargar(a, cursor, log=log):
                    recibidas += len(lote)
                    resumen["nuevas"] += insertar_noticias(con, lote)
                gdelt_funciona = gdelt_funciona or recibidas > 0
                if recibidas == 0 and not gdelt_funciona:
                    # GDELT no ha devuelto nada en toda la ejecución: fallo suyo, no semana vacía.
                    # No se avanza ni se cuenta el intento
                    resumen["errores"].append(f"GDELT histórico: sin artículos (semana {a} ni recientes); se reintentará")
                    break
                if recibidas == 0:
                    # GDELT funciona pero esta semana sale vacía: se reintenta; solo tras
                    # 3 intentos se acepta como semana sin datos (si no, se perdería para siempre)
                    clave = f"semana_vacia_{a.isoformat()}"
                    intentos = int(leer_meta(con, clave, 0)) + 1
                    guardar_meta(con, clave, intentos)
                    if intentos < 3:
                        resumen["errores"].append(
                            f"GDELT histórico: semana {a} sin artículos (intento {intentos}/3); se reintentará")
                        break
                guardar_meta(con, "relleno_hasta", a.isoformat())
                cursor = a - timedelta(days=1)
        except gdelt.GdeltBloqueado:
            _pausar_gdelt(con, resumen, log)
            gdelt_activo = False
        except Exception as e:
            resumen["errores"].append(f"GDELT histórico: {e}")

    # 4. Puntuación
    resumen["puntuadas"] = puntuacion.puntuar_pendientes(con, log=log)

    # 5. Series anuales de contraste (cambian como mucho unas pocas veces al año)
    ultimas = leer_meta(con, "ultimas_series_anuales")
    if not ultimas or datetime.now(timezone.utc) - datetime.fromisoformat(ultimas) > timedelta(days=7):
        log("Series anuales (CGPJ, IPC, Banco Mundial)")
        resumen["errores"] += actualizar_series_anuales(con, log)

    resumen["segundos"] = round(time.time() - inicio)
    guardar_meta(con, "estado", "error parcial" if resumen["errores"] else "ok")
    guardar_meta(con, "ultima_actualizacion", _ahora())
    guardar_meta(con, "ultimo_resumen",
                 f"{resumen['nuevas']} noticias nuevas, {resumen['puntuadas']} puntuadas"
                 + (f"; errores: {' | '.join(resumen['errores'])}" if resumen["errores"] else ""))
    log(f"Actualización terminada en {resumen['segundos']} s: {resumen}")
    return resumen


# ---------------- Programador diario dentro del servidor ----------------

def _segundos_hasta(hora_utc: int) -> float:
    ahora = datetime.now(timezone.utc)
    objetivo = ahora.replace(hour=hora_utc, minute=0, second=0, microsecond=0)
    if objetivo <= ahora:
        objetivo += timedelta(days=1)
    return (objetivo - ahora).total_seconds()


def _historico_pendiente(con) -> bool:
    relleno = leer_meta(con, "relleno_hasta")
    return relleno is None or date.fromisoformat(relleno) > gdelt.INICIO_ARCHIVO


def _necesita_actualizar() -> bool:
    with conexion() as con:
        ultima = leer_meta(con, "ultima_actualizacion")
        pendiente = _historico_pendiente(con)
    if not ultima:
        return True
    edad = datetime.now(timezone.utc) - datetime.fromisoformat(ultima)
    # Mientras falte histórico, se actualiza cada 2 h para completarlo antes
    return edad > timedelta(hours=2 if pendiente else 20)


def iniciar_programador(parar: threading.Event, log=print):
    hora = int(config.get("HORA_ACTUALIZACION_UTC", 5))

    def bucle():
        while not parar.is_set():
            try:
                if _necesita_actualizar():
                    actualizar(log=log)
                with conexion() as con:
                    pendiente = _historico_pendiente(con)
            except Exception:
                log("Error en el programador:\n" + traceback.format_exc())
                pendiente = True
            espera = _segundos_hasta(hora)
            if pendiente:
                espera = min(espera, 2 * 3600)
            parar.wait(espera)

    minutos_rss = int(config.get("RSS_CADA_MINUTOS", 60))

    def bucle_rss():
        parar.wait(30)  # deja arrancar primero la actualización diaria
        while not parar.is_set():
            try:
                actualizar_rss(log=log)
            except Exception:
                log("Error en el programador de RSS:\n" + traceback.format_exc())
            parar.wait(minutos_rss * 60)

    minutos_gkg = int(config.get("GKG_CADA_MINUTOS", 15))

    def bucle_gkg():
        parar.wait(60)
        while not parar.is_set():
            try:
                actualizar_gkg(log=log)
            except Exception:
                log("Error en el programador de GKG:\n" + traceback.format_exc())
            parar.wait(minutos_gkg * 60)

    hilos = [threading.Thread(target=bucle, name="actualizacion-diaria", daemon=True),
             threading.Thread(target=bucle_rss, name="actualizacion-rss", daemon=True),
             threading.Thread(target=bucle_gkg, name="actualizacion-gkg", daemon=True)]
    for h in hilos:
        h.start()
    log(f"Actualización automática activada (diaria a las {hora:02d}:00 UTC; "
        f"RSS cada {minutos_rss} min; GKG de GDELT cada {minutos_gkg} min)")
    return hilos
