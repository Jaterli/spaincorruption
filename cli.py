"""Línea de comandos.

  python cli.py descargar --fuente gdelt --desde 2023-01-01 --hasta 2023-12-31
  python cli.py descargar --fuente guardian --desde 2010-01-01
  python cli.py gkg                               # ficheros GKG de GDELT pendientes (cada 15 min)
  python cli.py sql-bigquery                      # consulta del histórico GKG para BigQuery
  python cli.py importar-gkg 2017.csv 2018.csv …  # carga el CSV exportado de BigQuery
  python cli.py rss                               # titulares de hoy de los medios españoles
  python cli.py anuales                           # CGPJ, IPC y Banco Mundial
  python cli.py puntuar [--puntuador gemini] [--limite 500] [--repuntuar]
  python cli.py agrupar [--desde 2026-01-01]      # une los titulares parecidos en un caso
  python cli.py ocultar /caso/...-3f9a1c2b7e/      # retira un caso (rectificación); --mostrar lo deshace
  python cli.py resumir [--dias 7] [--revisar-publicados]  # titulares propios de los casos recientes (IA)
  python cli.py clasificar [--paralelo 6]         # IA: si es corrupción, tipo, fase y partidos de cada caso
  python cli.py acusaciones [--paralelo 6]        # IA: quién acusa a quién en las acusaciones políticas
  python cli.py oficiales                         # noticias judiciales del CGPJ: descarga, clasifica y enlaza
  python cli.py partidos [--paralelo 6]           # partido implicado en cada caso (IA)
  python cli.py indice [--granularidad anio]
  python cli.py actualizar                         # lo mismo que hace el servidor cada día
  python cli.py probar-gdelt                       # ¿responde GDELT desde esta IP?
  python cli.py servir [--puerto 8000] [--host 0.0.0.0]
"""
import argparse
import sys
from datetime import date

from corrupcion import acusaciones, actualizacion, clasificador, oficiales, historias, indice, partidos, puntuacion, resumenes
from corrupcion.db import conexion, insertar_noticias
from corrupcion.fuentes import gdelt, gkg_historico, guardian


def _fecha(s):
    return date.fromisoformat(s)


def cmd_descargar(a):
    modulo = {"gdelt": gdelt, "guardian": guardian}[a.fuente]
    total = 0
    with conexion() as con:
        for lote in modulo.descargar(a.desde, a.hasta):
            total += insertar_noticias(con, lote)
    print(f"Añadidas {total} noticias nuevas. Ahora ejecuta: python cli.py puntuar")


def cmd_gkg(a):
    actualizacion.actualizar_gkg()


def cmd_sql_bigquery(a):
    print(gkg_historico.sql())


def cmd_importar_gkg(a):
    with conexion() as con:
        gkg_historico.importar(con, a.ficheros)


def cmd_partidos(a):
    with conexion() as con:
        partidos.clasificar_pendientes(con, max_peticiones=a.max_peticiones, paralelo=a.paralelo,
                                       log=lambda m: print(m, flush=True))


def cmd_agrupar(a):
    with conexion() as con:
        historias.agrupar(con, desde=a.desde)


def cmd_resumir(a):
    with conexion() as con:
        if a.revisar_publicados:
            resumenes.revisar_publicados(con, dias=a.dias, log=lambda m: print(m, flush=True))
        resumenes.resumir_pendientes(con, dias=a.dias)


def cmd_ocultar(a):
    """Retira un caso (petición de rectificación): su página responde 410 y sale de las listas"""
    id_ = a.caso.rstrip("/").rsplit("-", 1)[-1]
    with conexion() as con:
        fila = con.execute("SELECT historia FROM casos_pagina WHERE id = %s", [id_]).fetchone()
        if not fila:
            sys.exit(f"No hay ningún caso con el id {id_}")
        n = con.execute("UPDATE casos_pagina SET oculto = %s WHERE historia = %s", [not a.mostrar, fila["historia"]]).rowcount
    print(f"Caso {id_} {'visible de nuevo' if a.mostrar else 'retirado'} ({n} dirección/es).")


def cmd_clasificar(a):
    with conexion() as con:
        clasificador.clasificar_pendientes(con, max_peticiones=a.max_peticiones, paralelo=a.paralelo,
                                           log=lambda m: print(m, flush=True))


def cmd_acusaciones(a):
    with conexion() as con:
        acusaciones.clasificar_pendientes(con, max_peticiones=a.max_peticiones, paralelo=a.paralelo,
                                          log=lambda m: print(m, flush=True))


def cmd_oficiales(a):
    with conexion() as con:
        oficiales.actualizar(con, log=lambda m: print(m, flush=True))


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
    print(f"Índice calculado por {datos[0]['base']}")
    print(f"{'periodo':<9}{'índice':>8}{'casos':>7}{'grav.':>7}{'graves':>8}{'titulares':>11}")
    for d in datos:
        print(f"{d['periodo']:<9}{d['indice'] if d['indice'] is not None else '–':>8}{d['historias']:>7}"
              f"{d['gravedad']:>7}{d['graves']:>8}{d.get('titulares') or '':>11}")


def cmd_rss(a):
    actualizacion.actualizar_rss(forzar=True)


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


# Comandos que no escriben datos (no invalidan la caché de la web)
SOLO_LECTURA = {"cmd_sql_bigquery", "cmd_indice", "cmd_probar_gdelt", "cmd_servir"}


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

    sub.add_parser("gkg", help="procesa los ficheros GKG de GDELT pendientes").set_defaults(f=cmd_gkg)

    sub.add_parser("sql-bigquery", help="imprime la consulta del histórico GKG para BigQuery"
                   ).set_defaults(f=cmd_sql_bigquery)
    ig = sub.add_parser("importar-gkg", help="carga el histórico GKG exportado de BigQuery (CSV)")
    ig.add_argument("ficheros", nargs="+", help="CSV ordenados por momento (p. ej. uno por año)")
    ig.set_defaults(f=cmd_importar_gkg)

    pu = sub.add_parser("puntuar", help="calcula la gravedad de las noticias pendientes")
    pu.add_argument("--puntuador", choices=list(puntuacion.PUNTUADORES))
    pu.add_argument("--limite", type=int)
    pu.add_argument("--repuntuar", action="store_true")
    pu.set_defaults(f=cmd_puntuar)

    ag = sub.add_parser("agrupar", help="une en un caso los titulares parecidos de la misma semana")
    ag.add_argument("--desde", type=_fecha, help="solo desde esta fecha (por defecto, todo el archivo)")
    ag.set_defaults(f=cmd_agrupar)

    rs = sub.add_parser("resumir", help="redacta con IA el resumen de los casos recientes (últimas noticias)")
    rs.add_argument("--dias", type=int, default=resumenes.DIAS)
    rs.add_argument("--revisar-publicados", action="store_true",
                    help="antes, pasa los titulares ya publicados por la revisión vigente y retira los que no la superen")
    rs.set_defaults(f=cmd_resumir)

    oc = sub.add_parser("ocultar", help="retira un caso de la web (petición de rectificación)")
    oc.add_argument("caso", help="id del caso o su dirección (/caso/...-3f9a1c2b7e/)")
    oc.add_argument("--mostrar", action="store_true", help="deshace la retirada")
    oc.set_defaults(f=cmd_ocultar)

    cl = sub.add_parser("clasificar", help="clasifica con IA cada caso: tipo, fase y partidos")
    cl.add_argument("--max-peticiones", type=int)
    cl.add_argument("--paralelo", type=int)
    cl.set_defaults(f=cmd_clasificar)

    ac = sub.add_parser("acusaciones", help="IA: quién acusa (y de qué partido es) en las acusaciones políticas")
    ac.add_argument("--max-peticiones", type=int)
    ac.add_argument("--paralelo", type=int)
    ac.set_defaults(f=cmd_acusaciones)

    sub.add_parser("oficiales", help="noticias judiciales del CGPJ: descarga, clasifica con IA y enlaza con la prensa"
                   ).set_defaults(f=cmd_oficiales)

    pa = sub.add_parser("partidos", help="clasifica con Gemini el partido implicado en cada caso")
    pa.add_argument("--max-peticiones", type=int, help="por defecto, hasta terminar o agotar la cuota")
    pa.add_argument("--paralelo", type=int, help="lotes a la vez (por defecto PARTIDOS_PARALELO, o 1)")
    pa.set_defaults(f=cmd_partidos)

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
    # Si el comando ha podido cambiar datos que se ven en la web, la caché del servidor (que
    # comparte la base de datos) deja de valer
    if a.f.__name__ not in SOLO_LECTURA:
        from corrupcion.cache import marcar_cambio
        with conexion() as con:
            marcar_cambio(con)


if __name__ == "__main__":
    main()
