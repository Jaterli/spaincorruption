# Índice de corrupción en España

Calcula un índice histórico de corrupción **a partir de noticias**: descarga titulares, descarta el ruido, puntúa la gravedad de cada caso del 1 al 10 y lo agrega por meses o años. Incluye un dashboard web.

> Mide la corrupción **que aparece en los medios**, no la corrupción real. Influyen la agenda informativa, los ciclos electorales, lo que tardan los juicios y cuántos medios monitoriza cada fuente en cada año.

## Puesta en marcha

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env      # opcional: claves de Gemini, Groq o The Guardian
```

## Uso

```powershell
# 1. Descargar noticias (GDELT: prensa española en español, desde 2017, sin clave)
python cli.py descargar --fuente gdelt --desde 2023-01-01 --hasta 2023-12-31

#    The Guardian (en inglés, desde 1999; necesita GUARDIAN_API_KEY gratuita)
python cli.py descargar --fuente guardian --desde 2010-01-01

# 2. Serie de GDELT: % de la prensa que habla de corrupción y su tono (opcional)
python cli.py serie --desde 2017-01-01

# 3. Puntuar la gravedad (por defecto con reglas locales, sin límites)
python cli.py puntuar
python cli.py puntuar --puntuador gemini --limite 300     # o groq
python cli.py puntuar --puntuador gemini --repuntuar      # repuntuar las ya relevantes con IA

# Todo lo anterior de una vez (lo mismo que hace el servidor cada día)
python cli.py actualizar

# 4. Ver resultados
python cli.py indice --granularidad anio
python cli.py servir            # http://127.0.0.1:8000
```

Las descargas se pueden repetir: las URLs ya guardadas se ignoran.

## Publicarla en internet (actualización diaria automática)

La imagen Docker arranca la web con `ACTUALIZACION_AUTOMATICA=1`. Ese proceso:

- **Al arrancar** descarga las noticias de los últimos días y empieza a completar el histórico.
- **Mientras falte histórico** repite cada 2 horas. Cada vez completa 365 días hacia atrás (`RELLENO_DIAS_POR_EJECUCION`), hasta llegar a 2017. El avance se guarda, así que un corte o un bloqueo de GDELT no pierde trabajo.
- **Cuando el histórico está completo** se ejecuta una vez al día, a la hora `HORA_ACTUALIZACION_UTC`. Descarga lo nuevo, refresca la serie de cobertura y puntúa.

La web muestra la fecha de la última actualización y avisa mientras el histórico se está completando.

```bash
docker compose up -d --build       # http://localhost:8000
docker compose logs -f             # ver el progreso de las descargas
```

Requisitos del alojamiento:

- **Disco persistente** montado en `/app/data`, donde vive la base de datos SQLite. Sin él, cada redespliegue empieza de cero.
- **Que no se duerma.** Los planes gratuitos que apagan la app sin tráfico (p. ej. Render free) paran también la actualización diaria. Sirve un VPS pequeño (Hetzner, DigitalOcean, Oracle Cloud Free) o un PaaS de pago con disco (Fly.io, Railway, Render).
- **Un único worker.** La imagen ya arranca así; con varios, cada uno lanzaría su propia descarga.
- **HTTPS:** pon delante un proxy inverso (Caddy, Nginx o el del propio PaaS).

Si prefieres no usar el programador interno, deja `ACTUALIZACION_AUTOMATICA=0` y programa `python cli.py actualizar` con cron. Por ejemplo, `0 5 * * * cd /ruta && .venv/bin/python cli.py actualizar`.

Las claves (Gemini, Groq, Guardian) van en `.env` o en las variables de entorno del alojamiento. Nunca en la imagen.

## Cómo se calcula

| Paso | Detalle |
|---|---|
| Filtro | El titular debe contener términos de corrupción (malversación, cohecho, soborno, prevaricación…). Se descarta ruido como «corrupción de menores». |
| Gravedad | 1–2 sospecha · 3–4 denuncia o investigación · 5 imputación o detención · 6–7 procesamiento o juicio · 8 condena · 9 sentencia firme. +1 si hay un alto cargo o partido, +1 si hay millones de euros (máx. 10). |
| Casos | Los titulares casi idénticos en varios medios se agrupan en un caso, con la gravedad más alta. |
| Índice | Suma de gravedad de los casos del periodo ÷ media de todos los periodos × 100. |
| Cobertura | Serie aparte de GDELT: % de todos los artículos monitorizados que tratan de corrupción. Ya está dividida entre el total, así que es la mejor medida para comparar años. |

Los puntuadores con IA (Gemini y Groq) usan la misma escala. Solo reciben las noticias que pasan el filtro local, para ahorrar peticiones. Si una llamada falla, se usa la puntuación local.

## Estructura

```
cli.py                    línea de comandos
corrupcion/
  fuentes/gdelt.py        GDELT DOC 2.0 API (artículos + series de volumen y tono)
  fuentes/guardian.py     The Guardian Open Platform
  puntuacion.py           reglas por palabras clave + Gemini / Groq
  indice.py               agregación por mes/año
  actualizacion.py        actualización diaria + relleno progresivo del histórico
  api.py                  API FastAPI + servidor del dashboard
  db.py                   SQLite (data/corrupcion.db)
web/                      dashboard (HTML + SVG, sin dependencias)
```

## Limitaciones conocidas

- **GDELT** limita a una petición cada 5 s y a veces bloquea la IP durante un rato (error 429). Pasa más en IPs de proveedores cloud compartidos. La descarga reintenta con esperas crecientes y, si aun así falla, lo deja para la siguiente ejecución. Completar el histórico desde 2017 lleva varias horas repartidas en varias ejecuciones. GDELT solo da el titular, no el texto.
- La cobertura de GDELT crece con los años: el número de casos por año no es del todo comparable. Para comparar años, usa la serie de **cobertura**.
- Las reglas por palabras clave son aproximadas. Para más precisión, repuntúa con Gemini o Groq.
- La agrupación en casos usa solo la similitud del titular. Un mismo caso con titulares distintos cuenta varias veces.

## Ideas para ampliar

- Datos del CGPJ (repositorio de datos sobre procesos por corrupción) y del BOE, como serie judicial de referencia.
- Etiquetar el caso (Gürtel, ERE, Koldo…) y el partido o institución con el LLM.
- Pasar a PostgreSQL/Supabase si se despliega en un servidor.
