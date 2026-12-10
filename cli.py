"""Línea de comandos.

  python cli.py descargar --fuente gdelt --desde 2023-01-01 --hasta 2023-12-31
  python cli.py descargar --fuente guardian --desde 2010-01-01
  python cli.py serie --desde 2017-01-01          # % de cobertura y tono (GDELT)
  python cli.py rss                               # titulares de hoy de los medios españoles
  python cli.py anuales                           # CGPJ, IPC y Banco Mundial
  python cli.py puntuar [--puntuador gemini] [--limite 500] [--repuntuar]
  python cli.py indice [--granularidad anio]
  python cli.py actualizar                         # lo mismo que hace el servidor cada día
  python cli.py probar-gdelt                       # ¿responde GDELT desde esta IP?
  python cli.py servir [--puerto 8000] [--host 0.0.0.0]
"""
import argparse
import sys
from datetime import date

from corrupcion import actualizacion, indice, puntuacion
from corrupcion.db import conexion, guardar_serie, insertar_noticias
from corrupcion.fuentes import gdelt, guardian


def _fecha(s):
    return date.fromisoformat(s)


def cmd_descargar(a):
    modulo = {"gdelt": gdelt, "guardian": guardian}[a.fuente]
    total = 0
    with conexion() as con:
        for lote in modulo.descargar(a.desde, a.hasta):
            total += insertar_noticias(con, lote)
    print(f"Añadidas {total} noticias nuevas. Ahora ejecuta: python cli.py puntuar")


def cmd_serie(a):
    filas = gdelt.serie_temporal(a.desde, a.hasta)
    with conexion() as con:
        guardar_serie(con, filas)
    print(f"Guardados {len(filas)} puntos de la serie GDELT.")


def cmd_puntuar(a):
    with conexion() as con:
        n = puntuacion.puntuar_pendientes(con, a.puntuador, a.limite, a.repuntuar)
    print(f"Puntuadas {n} noticias.")


def cmd_indice(a):
    with conexion() as con:
        datos = indice.serie(con, a.granularidad)
    if not datos:
        print("No hay noticias puntuadas todavía.")
        return
    print(f"{'periodo':<9}{'índice':>8}{'casos':>7}{'grav.':>7}{'graves':>8}")
    for d in datos:
        print(f"{d['periodo']:<9}{d['indice']:>8}{d['historias']:>7}{d['gravedad']:>7}{d['graves']:>8}")


def cmd_rss(a):
    actualizacion.actualizar_rss()


def cmd_anuales(a):
    with conexion() as con:
        errores = actualizacion.actualizar_series_anuales(con)
    print("Hecho." if not errores else "Errores: " + " | ".join(errores))


def cmd_probar_gdelt(a):
    # Con el cerrojo de la actualización tomado, la app no hace peticiones a GDELT a la vez
    # (dos peticiones en menos de 5 s dan 429 y falsearían el diagnóstico)
    with conexion() as con:
        libre = con.execute("SELECT pg_try_advisory_lock(%s) AS ok",
                            (actualizacion.LLAVE_CERROJO,)).fetchone()["ok"]
        if not libre:
            print("Hay una actualización en curso que está llamando a GDELT; el diagnóstico daría 429 "
                  "por coincidir con ella. Espera a que termine (docker compose logs -f web) y repite.")
            sys.exit(2)
        try:
            print("Diagnóstico de GDELT (semana del 1 al 7 de octubre de 2024; una petición cada 7 s):")
            ok = gdelt.probar()
        finally:
            con.execute("SELECT pg_advisory_unlock(%s)", (actualizacion.LLAVE_CERROJO,))
    sys.exit(0 if ok else 1)


def cmd_actualizar(a):
    actualizacion.actualizar()


def cmd_servir(a):
    import uvicorn
    print(f"Abre http://127.0.0.1:{a.puerto}")
    uvicorn.run("corrupcion.api:app", host=a.host, port=a.puerto, proxy_headers=True)


def main():
    for flujo in (sys.stdout, sys.stderr):
        flujo.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(description="Índice de corrupción en España a partir de noticias")
    sub = p.add_subparsers(required=True)

    d = sub.add_parser("descargar", help="descarga noticias de una fuente")
    d.add_argument("--fuente", choices=["gdelt", "guardian"], default="gdelt")
    d.add_argument("--desde", type=_fecha, required=True)
    d.add_argument("--hasta", type=_fecha, default=date.today())
    d.set_defaults(f=cmd_descargar)

    s = sub.add_parser("serie", help="descarga la serie de volumen y tono de GDELT")
    s.add_argument("--desde", type=_fecha, default=gdelt.INICIO_ARCHIVO)
    s.add_argument("--hasta", type=_fecha, default=date.today())
    s.set_defaults(f=cmd_serie)

    pu = sub.add_parser("puntuar", help="calcula la gravedad de las noticias pendientes")
    pu.add_argument("--puntuador", choices=list(puntuacion.PUNTUADORES))
    pu.add_argument("--limite", type=int)
    pu.add_argument("--repuntuar", action="store_true")
    pu.set_defaults(f=cmd_puntuar)

    i = sub.add_parser("indice", help="muestra el índice en la terminal")
    i.add_argument("--granularidad", choices=["mes", "anio"], default="mes")
    i.set_defaults(f=cmd_indice)

    sub.add_parser("rss", help="lee los RSS de los medios españoles y puntúa").set_defaults(f=cmd_rss)
    sub.add_parser("anuales", help="descarga CGPJ, IPC y Banco Mundial").set_defaults(f=cmd_anuales)

    sub.add_parser("probar-gdelt", help="una petición de prueba a GDELT").set_defaults(f=cmd_probar_gdelt)

    ac = sub.add_parser("actualizar", help="descarga lo nuevo, completa histórico y puntúa")
    ac.set_defaults(f=cmd_actualizar)

    sv = sub.add_parser("servir", help="arranca el dashboard web")
    sv.add_argument("--puerto", type=int, default=8000)
    sv.add_argument("--host", default="127.0.0.1")
    sv.set_defaults(f=cmd_servir)

    a = p.parse_args()
    a.f(a)


if __name__ == "__main__":
    main()
