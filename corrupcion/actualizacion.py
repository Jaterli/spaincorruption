"""Actualización automática de los datos.

Cada ejecución:
  1. Descarga las noticias de los últimos días (GDELT y, si hay clave, The Guardian).
  2. Completa el histórico hacia atrás un tramo cada vez (RELLENO_DIAS_POR_EJECUCION),
     hasta llegar al inicio del archivo de GDELT (2017). Así la primera carga no
     bloquea el servidor durante horas y respeta los límites de GDELT.
  3. Refresca la serie de cobertura y tono de GDELT.
  4. Puntúa las noticias nuevas.

Se puede lanzar a mano (python cli.py actualizar), desde cron, o dejar que el
servidor la programe cada día (ACTUALIZACION_AUTOMATICA=1).
"""
import threading
import time
import traceback
from datetime import date, datetime, timedelta, timezone

from . import config, puntuacion
from .db import conexion, guardar_meta, guardar_serie, insertar_noticias, leer_meta
from .fuentes import gdelt, guardian

DIAS_RECIENTES = 3            # se vuelven a pedir por si GDELT indexa con retraso
_cerrojo = threading.Lock()   # evita dos actualizaciones a la vez en el mismo proceso


def _ahora():
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def _descargar(con, modulo, desde, hasta, log):
    n = 0
    for lote in modulo.descargar(desde, hasta, log=log):
        n += insertar_noticias(con, lote)
    return n


LLAVE_CERROJO = 727_001  # pg advisory lock: una sola actualización en todo el sistema


def actualizar(log=print):
    """Ejecuta una actualización completa. Devuelve un resumen, o None si no se pudo."""
    if not _cerrojo.acquire(blocking=False):
        log("Ya hay una actualización en curso en este proceso.")
        return None
    try:
        with conexion() as con:
            # Cerrojo en Postgres: evita que el servidor, otra réplica o la CLI
            # descarguen a la vez
            if not con.execute("SELECT pg_try_advisory_lock(%s) AS ok", (LLAVE_CERROJO,)).fetchone()["ok"]:
                log("Otra actualización está en curso (cerrojo en la base de datos).")
                return None
            try:
                return _actualizar(con, log)
            except Exception:
                log("Error en la actualización:\n" + traceback.format_exc())
                guardar_meta(con, "estado", "error")
                return None
            finally:
                con.execute("SELECT pg_advisory_unlock(%s)", (LLAVE_CERROJO,))
    finally:
        _cerrojo.release()


def _actualizar(con, log):
    inicio = time.time()
    resumen = {"nuevas": 0, "puntuadas": 0, "errores": []}
    guardar_meta(con, "estado", "actualizando")
    guardar_meta(con, "inicio_ultima", _ahora())

    hoy = date.today()
    recientes_desde = hoy - timedelta(days=DIAS_RECIENTES)

    # 1. Noticias recientes
    log(f"Noticias recientes ({recientes_desde} → {hoy})")
    try:
        resumen["nuevas"] += _descargar(con, gdelt, recientes_desde, hoy, log)
    except Exception as e:
        resumen["errores"].append(f"GDELT recientes: {e}")
    if config.get("GUARDIAN_API_KEY"):
        try:
            resumen["nuevas"] += _descargar(con, guardian, recientes_desde, hoy, log)
        except (Exception, SystemExit) as e:
            resumen["errores"].append(f"Guardian: {e}")

    # 2. Relleno progresivo del histórico (hacia atrás)
    relleno = date.fromisoformat(leer_meta(con, "relleno_hasta", recientes_desde.isoformat()))
    dias = int(config.get("RELLENO_DIAS_POR_EJECUCION", 365))
    if relleno > gdelt.INICIO_ARCHIVO:
        desde = max(gdelt.INICIO_ARCHIVO, relleno - timedelta(days=dias))
        hasta = relleno - timedelta(days=1)
        log(f"Histórico ({desde} → {hasta})")
        # Semana a semana hacia atrás, guardando el avance para poder reanudar
        cursor = hasta
        try:
            while cursor >= desde:
                a = max(desde, cursor - timedelta(days=6))
                resumen["nuevas"] += _descargar(con, gdelt, a, cursor, log)
                guardar_meta(con, "relleno_hasta", a.isoformat())
                cursor = a - timedelta(days=1)
        except Exception as e:
            resumen["errores"].append(f"GDELT histórico: {e}")

    # 3. Serie de cobertura y tono (todo el periodo; son pocas peticiones)
    try:
        filas = gdelt.serie_temporal(gdelt.INICIO_ARCHIVO, hoy, log=log)
        guardar_serie(con, filas)
    except Exception as e:
        resumen["errores"].append(f"GDELT serie: {e}")

    # 4. Puntuación
    resumen["puntuadas"] = puntuacion.puntuar_pendientes(con, log=log)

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

    hilo = threading.Thread(target=bucle, name="actualizacion-diaria", daemon=True)
    hilo.start()
    log(f"Actualización automática activada (cada día a las {hora:02d}:00 UTC)")
    return hilo
