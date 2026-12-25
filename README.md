# Índice de corrupción en España

Calcula un índice histórico de corrupción **a partir de noticias**: descarga titulares, descarta el ruido, puntúa la gravedad de cada caso del 1 al 10 y lo agrega por meses o años. Lo compara con datos oficiales (procesos judiciales del CGPJ) e índices internacionales (Transparency International, Banco Mundial). Incluye un dashboard web.

## Fuentes de datos

| Fuente | Qué aporta | Frecuencia | Desde |
|---|---|---|---|
| [GDELT, ficheros GKG](http://data.gdeltproject.org/documentation/GDELT-Global_Knowledge_Graph_Codebook-V2.1.pdf) (flujo traducido) | Titulares de cientos de medios españoles (unos 10.000 al día, incluida la prensa regional), y % de cobertura y tono | Cada 15 min | Desde que la app empieza a leerlos |
| [GDELT DOC API](https://blog.gdeltproject.org/gdelt-doc-2-0-api-debuts/) | Histórico de titulares desde 2017 | Diaria | 2017 · **bloqueada** (429) desde tu red y desde el droplet: la app se pone en pausa y reintenta |
| RSS de 10 medios (El País, elDiario.es, El Mundo, ABC, La Vanguardia, El Confidencial, Europa Press, 20minutos, infoLibre, El Español) | Titulares y arranque del resumen | Cada hora | Desde que la app empieza a leerlos (los RSS no tienen histórico) |
| [The Guardian](https://open-platform.theguardian.com/) (opcional, con clave) | Noticias en inglés sobre España | Diaria | 1999 |
| [CGPJ, repositorio de procesos por corrupción](https://www.poderjudicial.es/cgpj/es/Temas/Transparencia/Repositorio-de-datos-sobre-procesos-por-corrupcion/) | Personas procesadas, sentencias condenatorias y absolutorias (Excel anual) | Semanal (el CGPJ publica cada año) | 2017 |
| [Índice de Percepción de la Corrupción](https://ourworldindata.org/grapher/corruption-perceptions-index) (Transparency International, vía Our World in Data) | Puntuación 0–100 de España | Semanal | 2012 |
| [Control de la Corrupción, Banco Mundial](https://data.worldbank.org/indicator/GOV_WGI_CC_SC) (CC BY 4.0) | Puntuación 0–100 de España | Semanal | 1996 |

Las cifras de procesados del CGPJ coinciden con las notas de prensa oficiales: 256 en 2023, 146 en 2024 y 127 en 2025. El CGPJ no publica informe anual de 2015 ni de 2016.

**Descartadas por ahora:**
- **Barómetro del CIS** («la corrupción y el fraude» como problema principal). Solo hay tablas descargables (PDF) de 2013 a 2019, y la de 2018 usa otra medida. Una serie fiable exigiría procesar cada barómetro uno a uno.
- **RSS de RTVE** (abandonado en 2022), **Público** (404), **El Periódico** (406) y **La Razón** (503).

> Mide la corrupción **que aparece en los medios**, no la corrupción real. Influyen la agenda informativa, los ciclos electorales, lo que tardan los juicios y cuántos medios monitoriza cada fuente en cada año.

## En local con Docker (lo más sencillo)

```bash
copy .env.example .env                                   # opcional: claves de Gemini, Groq o The Guardian
docker compose -f docker-compose.dev.yml up -d --build   # Postgres + web en http://localhost:8000
docker compose -f docker-compose.dev.yml logs -f web     # ver cómo avanzan las descargas
```

`docker-compose.yml` es el de producción (droplet, detrás del proxy compartido); `docker-compose.dev.yml`, el de tu máquina.

La web empieza a descargar datos sola en cuanto arranca.

## Desarrollo en local (Python + Postgres en Docker)

```powershell
docker compose -f docker-compose.dev.yml up -d db   # solo Postgres, en localhost:5434
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
```

La conexión se configura con `DATABASE_URL`, que por defecto es `postgresql://corrupcion:corrupcion@localhost:5434/corrupcion`. El puerto es 5434 para no chocar con otro Postgres en el 5432; se cambia con `POSTGRES_PUERTO_LOCAL`. Las tablas se crean solas la primera vez.

### La web (React + TypeScript + Tailwind)

El código está en `frontend/` (Vite, React 18, Tailwind v4). `npm run build` la compila en `web/`, que es lo que sirve FastAPI; `web/` no se versiona y en Docker se compila dentro de la imagen.

```powershell
cd frontend
npm install
npm run dev      # http://localhost:5173, con recarga al guardar; pide la API a python cli.py servir (puerto 8000)
npm run build    # compila en ../web: después, python cli.py servir la sirve en http://localhost:8000
```

- Los colores (tema claro y oscuro, partidos) son variables CSS de `src/styles.css`; Tailwind las usa como `bg-superficie-1`, `stroke-rejilla`, `fill-pp`...
- Gráficos en `src/components/graficos/` (línea, barras, enfoque de medios), sin librerías: SVG con React.
- Páginas: la portada (`src/App.tsx`, paneles en `src/paneles/`), `/partidos/` (`src/partidos/`), `/medios/` (`src/medios/`), `/metodologia/` (`src/metodologia/`: cálculo, precisión de la IA, comparación con los datos oficiales, peso en la prensa, limitaciones y datos abiertos; la portada solo lleva un resumen y el enlace), `/acusaciones/` (`src/acusaciones/`) y las legales (`src/legal/textos.tsx`). Cada una tiene su HTML de entrada (`partidos/index.html`...) y se prerenderiza al compilar; para añadir otra: su entrada en `vite.config.ts`, sus metadatos en `src/seo.ts` y su línea en `src/prerender.tsx`, `scripts/prerender.mjs` y el sitemap (`corrupcion/api.py`).
- **Pantallas pequeñas:** el menú pasa a un botón de hamburguesa por debajo de 1024 px (un `<details>`, sin JavaScript, para que funcione igual en la plantilla Jinja); el listado de noticias pasa de tabla a tarjetas por debajo de 768 px; las tablas anchas se deslizan dentro de su recuadro con la primera columna fija (clase `desliza` en `src/styles.css`); las rejillas de gráficos usan `minmax(min(100%,Npx),1fr)` para no salirse. Comprobado a 360 px de ancho en todas las páginas.
- Menú común en `src/components/Menu.tsx`. La sección de últimas noticias la genera el servidor con Jinja y repite el mismo HTML en `corrupcion/plantillas/base.html`: al cambiar el menú, cambiar los dos.
- `/partidos/` (API: `/api/partidos/detalle` y `/api/partidos/casos`, en `corrupcion/indice.py`): solo hechos clasificados por la IA. Casos de cada partido mes a mes o por año (por 10.000 titulares, con las bandas de cada Gobierno), fase judicial de sus casos (indicios, investigación, imputación, juicio, condena, absolución o archivo), casos frente a acusaciones recibidas, casos con cada Gobierno y el listado de casos por partido. La portada muestra solo los cuatro partidos que más aparecen y enlaza a la página.
- `/tribunales/` (API: `/api/tribunales`; `corrupcion/oficiales.py` y `corrupcion/fuentes/cgpj_noticias.py`): las noticias judiciales del CGPJ (RSS «Noticias Judiciales», leído cada hora con los RSS de medios; `python cli.py oficiales` a mano). Todas pasan por el clasificador con IA (unas 100 al mes; las palabras clave dejaban fuera casos claros) y se muestran las de corrupción, con la fase y el partido, y el caso de la prensa que cuenta lo mismo (palabras distintivas ponderadas por IDF, entre 2 días antes y 4 después). **Condiciones (revisadas en diciembre de 2026):** el aviso legal del CGPJ está vacío y el canal lleva su copyright, así que solo se muestra lo que distribuye el RSS (titular y extracto) con la fuente y el enlace; para el texto completo hace falta su autorización. Descartadas: Fiscalía (prohíbe reproducir sin autorización y sus notas son institucionales), Congreso (permite reutilizar citando la fuente, pero su web devuelve 403 a las descargas automáticas) y Tribunal de Cuentas (permite reproducir sin fines comerciales, pero publica informes de fiscalización). La portada muestra las tres últimas.
- `/medios/` (API: `/api/medios`, `/api/medios/perfil`, `/api/medios/ficha` y `/api/medios/noticias`, en `corrupcion/indice.py`): el enfoque PP − PSOE de todos los medios (con un mínimo de noticias elegible: 100, 300 o 1.000), el tipo de corrupción que publica cada uno (hechos, acusaciones, opinión, otro) y qué parte de los grandes casos (publicados por 20 medios o más) cubrió en los meses en que GDELT lo recoge, y la ficha de cada medio (`/medios/#medio=elmundo.es`): noticias por mes, enfoque año a año con su margen de error, partidos frente a lo esperado y sus titulares. No se calculan «exclusivas»: el mismo hecho contado con otro titular puede quedar como caso aparte, y saldrían muchas más de las reales. La portada muestra los 12 medios con más noticias y enlaza a la página.
- Los ficheros compilados llevan una huella en el nombre y se guardan en caché un año; los HTML, nunca (`corrupcion/api.py`).
- **Caché del servidor** (`corrupcion/cache.py`): las respuestas de la API (menos `/api/estado`), la sección de últimas noticias, su feed y el sitemap se guardan en memoria hasta que cambian los datos. Cada actualización programada y cada comando de la CLI que escribe sube `meta.version_datos`; el servidor la lee como mucho cada 5 s, así que lo guardado nunca está más de 5 s desfasado. Si llegan a la vez varias peticiones iguales sin respuesta guardada, se calcula una sola vez. Una respuesta guardada tarda ~2 ms frente a 0,3–0,4 s calculada. La cabecera `X-Cache` dice si salió de memoria (`HIT`) o se calculó (`MISS`). Sin Redis: con un proceso web basta la memoria; con varios, cada uno tendría la suya.

### SEO

- **HTML prerenderizado**: `npm run build` compila también un renderizador para Node (`src/prerender.tsx`) y `scripts/prerender.mjs` mete en cada HTML su contenido (título, introducción, los paneles con su explicación mientras cargan los datos, metodología, pie y los textos legales completos). Los buscadores y las vistas previas de las redes lo ven sin ejecutar JavaScript; en el navegador, React lo reutiliza (`hydrateRoot`).
- **Metadatos** (`src/seo.ts`, insertados por `vite.config.ts` en el `<!--SEO-->` de cada HTML): título, descripción, canónica, Open Graph y tarjeta de X con una imagen de compartir por sección (`public/og/*.jpg`, 1200×630; las legales usan la de la portada). Títulos de 60 caracteres como mucho y descripciones de 155 (Google corta lo que pasa de ahí), sin el sufijo con el nombre de la web.
- **Cifras del día en la portada** (`corrupcion/portada.py`): el texto se prerenderiza al compilar, pero los datos llegan por la API. Al servir `/`, el servidor escribe en el HTML una frase con el índice del último mes cerrado y los casos del mes en curso (en el `<p data-resumen-dia>` del hero) y personaliza la descripción, la de Open Graph y la de X con ese dato. La misma frase va en `window.__RESUMEN_DIA__`, que React lee en su primer dibujado: así el HTML coincide al hidratar. Entra en la caché del servidor y solo se recalcula cuando cambian los datos.
- **Imágenes de compartir**: `python scripts/og.py` (desde `frontend/`, necesita Pillow) genera las de `public/og/` con la foto del hero, el título de cada sección y el dominio. Hay que volver a ejecutarlo si cambia un título. `public/og.png` se conserva para los enlaces ya compartidos.
- **Datos estructurados** (schema.org, `jsonLdPagina` en `src/seo.ts`): en la portada, `WebSite` y `Dataset` (para Google Dataset Search, con la API JSON como distribución). En el resto, migas de pan `BreadcrumbList` («Inicio › Sección»). Partidos, medios y acusaciones llevan además su propio `Dataset` con sus descargas JSON. Últimas noticias (`corrupcion/paginas.py`) lleva `ItemList` con los casos y sus migas.
- `public/robots.txt`, `public/favicon.svg` y `/sitemap.xml`, que genera la API con la fecha de la última actualización de los datos.
- Tras desplegar: dar de alta el dominio en Google Search Console y Bing Webmaster Tools y enviar `https://spaincorruption.jaterli.com/sitemap.xml`.

## Uso

```powershell
# 1. Descargar noticias (GDELT: prensa española en español, desde 2017, sin clave)
python cli.py descargar --fuente gdelt --desde 2023-01-01 --hasta 2023-12-31

#    The Guardian (en inglés, desde 1999; necesita GUARDIAN_API_KEY gratuita)
python cli.py descargar --fuente guardian --desde 2010-01-01

# 2. Ficheros GKG de GDELT pendientes (el servidor lo hace cada 15 min)
python cli.py gkg

# 3. Puntuar la gravedad (por defecto con reglas locales, sin límites)
python cli.py puntuar
python cli.py puntuar --puntuador gemini --limite 300     # o groq
python cli.py puntuar --puntuador gemini --repuntuar      # repuntuar las ya relevantes con IA

# Titulares de hoy de los RSS (el servidor lo hace cada hora)
python cli.py rss

# Series de contraste: CGPJ, IPC y Banco Mundial (el servidor lo hace cada semana)
python cli.py anuales

# Todo lo anterior de una vez (lo mismo que hace el servidor cada día)
python cli.py actualizar

# ¿Responde la API de GDELT desde esta IP? (diagnóstico con 4 consultas)
python cli.py probar-gdelt

# 4. Ver resultados
python cli.py indice --granularidad anio
python cli.py servir            # http://127.0.0.1:8000
```

Las descargas se pueden repetir: las URLs ya guardadas se ignoran.

## Despliegue en DigitalOcean

Mismo esquema que las demás apps del droplet:

- **Proxy compartido:** `nginx_reverse_proxy` termina el HTTPS.
- **Contenedores:** `spaincorruption_web` está en la red externa `web_network`, sin puertos publicados. `spaincorruption_db` solo está en una red interna de la app, así que el resto de contenedores no lo ven.
- **Código:** vive en `/root/spaincorruption` y se actualiza con `git pull` y `scripts/deploy.sh`.

### Primera vez

1. **Repositorio:** sube el proyecto a GitHub (no tiene remoto todavía):
   ```bash
   git remote add origin https://github.com/<usuario>/spaincorruption.git
   git push -u origin main
   ```
2. **DNS:** registro `A` de `spaincorruption.jaterli.com` apuntando a la IP del droplet (o un `CNAME` a `jaterli.com` si ya apunta allí).
3. **En el droplet**, clona y configura:
   ```bash
   cd ~ && git clone https://github.com/<usuario>/spaincorruption.git && cd spaincorruption
   cp .env.example .env && chmod 600 .env
   # En .env: POSTGRES_PASSWORD (genérala con `openssl rand -hex 24`: sin @ / : porque va dentro de
   # DATABASE_URL) y, si quieres, GEMINI_API_KEY o GROQ_API_KEY con SCORER=gemini o groq.
   # La DATABASE_URL de .env no se usa en el contenedor: docker-compose.yml la sustituye.
   docker compose up -d --build
   docker compose exec web python cli.py probar-gdelt   # ¿responde GDELT desde la IP del droplet?
   ```
4. **Certificado** (método standalone: certbot en el host, con el proxy parado unos segundos; **afecta a todas las webs del droplet**). Antes, comprueba que el DNS ya apunta al droplet (`dig +short spaincorruption.jaterli.com`) y que el `nginx.conf` del proxy **todavía no** tiene el bloque de spaincorruption: si el certificado falla y el proxy arranca con ese bloque, no arranca ninguna web.
   ```bash
   docker stop nginx_reverse_proxy
   certbot certonly --standalone -d spaincorruption.jaterli.com
   docker start nginx_reverse_proxy
   ```
   Para la renovación automática, copia los `pre_hook`/`post_hook` que tengan tus otros dominios (`grep hook /etc/letsencrypt/renewal/*.conf`) y comprueba con `certbot renew --dry-run`.
5. **Proxy:** el proxy usa un único `nginx.conf` con todos los sitios. Pega el contenido de `deploy/spaincorruption.jaterli.com.conf` dentro de `http { }`, junto a los demás, y recarga. Hazlo solo cuando existan el certificado (paso 4) y el contenedor `spaincorruption_web` (paso 3): si falta cualquiera de los dos, nginx no arranca.
   ```bash
   docker exec nginx_reverse_proxy nginx -t && docker exec nginx_reverse_proxy nginx -s reload
   ```
   Si `nginx -t` falla, `nginx -s reload` no se ejecuta y el proxy sigue con la configuración anterior.

### Actualizaciones

```bash
~/spaincorruption/scripts/deploy.sh     # git pull + rebuild (solo si cambió algo más que la documentación) + recarga del proxy
docker compose logs -f web              # progreso de las descargas
```

No hace falta cron: la propia app programa sus descargas (ver abajo). Los datos están en el volumen `pgdata`. Copia de seguridad:

```bash
docker exec spaincorruption_db pg_dump -U corrupcion corrupcion | gzip > ~/backup-spaincorruption-$(date +%F).sql.gz
```

### Histórico de cobertura con BigQuery (una sola vez)

El GKG diario solo recupera los últimos 7 días. Los años anteriores (2017–hoy) salen del mismo GKG publicado en BigQuery (`gdelt-bq.gdeltv2.gkg_partitioned`):

1. En [BigQuery](https://console.cloud.google.com/bigquery), en un proyecto **sin facturación** (sandbox), crea un conjunto de datos `gdelt_es` con ubicación **US** (la misma que GDELT).
2. Pega la salida de `python cli.py sql-bigquery`. Comprueba que estima unos 800 GB y ejecútala **una sola vez**: el terabyte gratuito del mes no da para dos. Crea la tabla `gdelt_es.prensa`, con el total de titulares de medios españoles por fichero de 15 min y los titulares que podrían tratar de corrupción.
3. Descárgala por años, ordenada: `SELECT * FROM gdelt_es.prensa WHERE momento BETWEEN 20170101000000 AND 20171231235959 ORDER BY momento` → *Guardar resultados* → CSV (Google Drive). Leer esa tabla gasta muy poca cuota.
4. Súbelos al droplet y cárgalos:

   ```bash
   scp gkg-*.csv droplet:~/gkg/                 # desde tu PC
   docker cp ~/gkg spaincorruption_web:/tmp/gkg
   docker compose exec web sh -c 'python cli.py importar-gkg /tmp/gkg/*.csv'
   docker compose exec -u root web rm -r /tmp/gkg   # docker cp lo deja como root: app no puede borrarlo
   ```

   Se puede repetir sin duplicar nada. Si cambias el filtro de corrupción (`puntuacion.py`), repite la importación para recalcular la cobertura y ejecuta `python cli.py puntuar --repuntuar --puntuador keywords` para las noticias ya guardadas.

### Qué hace la app sola

La imagen Docker arranca la web con `ACTUALIZACION_AUTOMATICA=1`. Ese proceso:

- **Al arrancar** descarga las noticias de los últimos días y empieza a completar el histórico.
- **Mientras falte histórico** repite cada 2 horas. Cada vez completa 365 días hacia atrás (`RELLENO_DIAS_POR_EJECUCION`), hasta llegar a 2017. El avance se guarda, así que un corte o un bloqueo de GDELT no pierde trabajo.
- **Cuando el histórico está completo** se ejecuta una vez al día, a la hora `HORA_ACTUALIZACION_UTC`. Descarga lo nuevo, refresca la serie de cobertura y puntúa. Una vez por semana refresca también las series del CGPJ, el IPC y el Banco Mundial.
- **Además, cada hora** (`RSS_CADA_MINUTOS`) lee los RSS en un hilo aparte, para no perder titulares mientras GDELT tarda.
- **Y cada 15 minutos** (`GKG_CADA_MINUTOS`) procesa los ficheros GKG nuevos de GDELT en otro hilo. La primera vez recoge las últimas 24 horas (`GKG_HORAS_INICIALES`). Tras una parada, recupera hasta 7 días. Cada fichero (10–13 MB) se lee línea a línea en memoria y se descarta: no ocupa disco y la app no pasa de unos 100 MB de RAM.
- **Si la API de GDELT responde 429**, no se le vuelve a llamar en `GDELT_PAUSA_HORAS` (3): insistir alarga el bloqueo.

La web muestra la fecha de la última actualización y avisa mientras el histórico se está completando.

Si la despliegas en otro sitio, necesitas:

- **PostgreSQL** (12 o superior). Puede ser el `db` de `docker-compose.yml` o uno gestionado (Supabase, Neon, RDS, el del propio PaaS). Pasa su cadena de conexión en `DATABASE_URL`; para Supabase/Neon añade `?sslmode=require`. Con el `db` de Compose, cambia `POSTGRES_PASSWORD`.
- **Que no se duerma.** Los planes gratuitos que apagan la app sin tráfico (p. ej. Render free) paran también la actualización diaria. Sirve un VPS pequeño (Hetzner, DigitalOcean, Oracle Cloud Free) o un PaaS de pago con disco (Fly.io, Railway, Render).
- **Workers y réplicas:** se pueden tener varios (`WORKERS`, 2 por defecto). Un cerrojo en Postgres (`pg_try_advisory_lock`) hace que solo uno descargue cada vez, también si lanzas `cli.py actualizar` a mano mientras el servidor corre.
- **HTTPS:** pon delante un proxy inverso (Caddy, Nginx o el del propio PaaS).

Si prefieres no usar el programador interno, deja `ACTUALIZACION_AUTOMATICA=0` y programa `python cli.py actualizar` con cron. Por ejemplo, `0 5 * * * cd /ruta && .venv/bin/python cli.py actualizar`.

Las claves (Gemini, Groq, Guardian) van en `.env` o en las variables de entorno del alojamiento. Nunca en la imagen.

## Cómo se calcula

| Paso | Detalle |
|---|---|
| Filtro | El titular debe contener términos de corrupción (malversación, cohecho, soborno, prevaricación…). Se descarta ruido como «corrupción de menores». |
| Clasificación | Las reglas por palabras clave (`puntuacion.py`) hacen el primer filtro. Después, la IA (`clasificador.py`) lee hasta 5 titulares de cada caso y dice si es corrupción en España, el tipo de noticia (`hecho`, `acusacion`, `opinion`, `otro`), la fase y los partidos implicados (tabla `casos_ia`). La vista `noticias_eval` combina ambas cosas y es la que usan el índice, el listado, los partidos, el enfoque de medios y las últimas noticias. Los casos aún sin clasificar conservan la gravedad de las reglas. |
| Gravedad | La calcula Python a partir de la fase que da la IA: 2 sospecha · 3 denuncia · 4 investigación · 5 imputación o detención · 6 procesamiento · 7 juicio · 8 condena · 9 sentencia firme (1 si no hay fase). +1 si hay un alto cargo o partido, +1 si hay millones de euros (de las reglas; máx. 10). Acusaciones políticas: 1. Absoluciones y archivos: 2. Opiniones, `otro` y lo que no es corrupción en España: no cuentan. |
| Casos | Los titulares casi idénticos en varios medios se agrupan en un caso, con la gravedad más alta. Además, `historias.py` une los titulares que cuentan el mismo hecho con otras palabras: publicados con pocos días de diferencia, que comparten lo distintivo (cada palabra pesa según lo rara que es, así que «Kirchner» cuenta y «Supremo» o «condena» casi no) y sin que un grupo abarque más de una semana. Se aplica a los últimos 10 días en cada actualización; `python cli.py agrupar` rehace todo el archivo. |
| Densidad | Suma de gravedad de los casos del periodo por cada 10.000 titulares de medios españoles del GKG. GDELT no recoge siempre la misma cantidad de prensa (en 2022, la mitad de titulares que en 2024): contando casos en bruto, 2022 salía como el año más limpio, y en proporción no lo es. |
| Índice | Densidad del periodo ÷ densidad media de los periodos completos × 100. Con «Todas» o «GKG» se calcula solo con el GKG, la única fuente con denominador; sumar los RSS, que solo existen desde que la app está en marcha, inflaría los periodos recientes. Con RSS o The Guardian seleccionados se usa la suma de gravedad sin dividir. El mes o año en curso no se dibuja hasta que termina. |
| Contraste | Panel con una gráfica por serie anual (noticias, CGPJ, IPC, Banco Mundial) sobre los mismos años. No se mezclan en un solo eje porque sus escalas no son comparables. |
| Cobertura | % de los titulares de medios españoles del GKG de GDELT que pasan el filtro de corrupción, y su tono medio (el de GDELT). Está dividida entre el total, así que no depende de cuántos medios se lean cada día. No se usan los temas que asigna GDELT (`CORRUPTION`, `WB_832_ANTI_CORRUPTION`…): en una prueba, solo 2 de 50 artículos así etiquetados trataban de corrupción. |

### Últimas noticias

`/ultimas-noticias/` muestra los casos de los últimos 7 días (de «denuncia o investigación» en adelante, o publicados por 3 medios o más). La genera el servidor en cada visita (`corrupcion/paginas.py` y la plantilla Jinja2 `corrupcion/plantillas/ultimas.html`), así que los buscadores ven los casos en el HTML; usa la hoja de estilos de la web compilada, y Tailwind incluye sus clases porque `frontend/src/styles.css` declara la carpeta de plantillas como fuente.

- **No copia los titulares**: cada caso lleva un titular propio que redacta la IA (`corrupcion/resumenes.py`, mismo modelo que los partidos) a partir de los de los medios, con instrucciones de no añadir hechos ni cargos y de respetar la fase judicial. Se descarta el que se parece demasiado a uno de los medios, y una segunda llamada al modelo revisa cada titular contra los originales y descarta los que añaden o cambian datos; solo se publica lo revisado. Si el caso se agrava (de imputación a condena), se vuelve a redactar. La revisión es estricta (diciembre de 2026): rechaza nombres, cargos, nombres de caso, lugares o circunstancias añadidos, cambios de fase («exculpa» no es «absuelve») o de verbo («exigir» sobornos no es «cobrarlos») y cambios de fuente, y usa el modelo con razonamiento alto (`REVISION_MODELO`). En una muestra de 200 casos, la revisión anterior dejaba pasar un 5 % de titulares infieles; esta detectó 8 de esos 10 errores, y a cambio rechaza algún titular correcto (que queda fuera de la sección hasta que se redacta bien). `python cli.py resumir --revisar-publicados` aplica la revisión vigente a lo ya publicado. Se estudió dar titular propio a todo el histórico (0,20 $ por 1.000 casos) y se descartó: con un 1–2 % de errores residuales serían cientos de titulares con algún dato mal en un listado de archivo, para un beneficio modesto. La fase y los partidos que se muestran salen del clasificador, no del titular.
- **Cita los medios**: todos los que publicaron el caso, cada uno con enlace a su noticia.
- Sin botones de compartir (se quitaron en diciembre de 2026: compartir solo un titular no tenía mucho sentido); cada caso conserva su ancla. Feed RSS en `/ultimas-noticias/feed.xml`; datos estructurados `ItemList`; en el sitemap como página horaria.
- El servidor redacta los resúmenes nuevos cada 15 minutos (`RESUMENES_PETICIONES` peticiones de 20 casos); `python cli.py resumir` los hace de una vez. La portada enseña los 5 últimos (`/api/ultimas`).
- Las noticias no se borran: el índice histórico las necesita. Lo que caduca es la sección, que solo muestra la última semana.

### Retirar un caso

Cada caso de la sección tiene un id fijo (`casos_pagina`), que es su ancla: `/ultimas-noticias/#caso-<id>`. Si dos casos se funden al agrupar, el más antiguo es el canónico. Para retirar uno a petición de una persona afectada: `python cli.py ocultar <id>` (sale de la sección, la portada y el feed; `--mostrar` lo deshace).

Hubo una página por caso (`/caso/<titular>-<id>/`), con un párrafo de contexto redactado por la IA. Se retiró: solo tenemos los titulares, así que el párrafo repetía el titular o rellenaba con datos que no estaban en ellos, y cientos de páginas casi vacías perjudican al posicionamiento. Sus direcciones redirigen (301) al ancla del caso en la sección.

### Gobiernos y partidos

- **Gobiernos** (`corrupcion/gobiernos.py`): fechas de toma de posesión y cese de cada presidente (BOE). La gráfica mensual los marca con bandas y bajo ella se da el índice medio de cada uno (carga de sus meses entre sus titulares). **Al investir un nuevo presidente hay que cerrar el último tramo y añadir el nuevo Gobierno.**
- **Partidos y fase** (`corrupcion/clasificador.py`): la IA juzga cada caso una vez, tras agrupar los titulares repetidos (30 casos por petición, hasta 5 titulares por caso, respuesta con esquema JSON). Los partidos implicados (no el que denuncia) cuentan solo en los casos que son hechos: una acusación de un partido a otro no implica al acusado. El modelo se elige en `PARTIDOS_MODELO` (`proveedor:modelo@esfuerzo`): por defecto `do:glm-5.3-flash@medium`, la inferencia serverless de DigitalOcean (`DO_MODEL_ACCESS_KEY`). Con clave, el servidor clasifica cada 15 minutos los casos nuevos y los de los últimos 30 días que tienen noticias nuevas (como mucho `CLASIFICADOR_PETICIONES` peticiones). `python cli.py clasificar --paralelo 6` hace el histórico de una vez: unos 29.000 casos, unas 3 horas y 3–4 $.
- **Precisión del clasificador** (240 casos de todo el periodo clasificados aparte por Claude): 97 % en si es corrupción en España, 92 % en el tipo de noticia y 71 % en la fase exacta (las reglas, 43 %). Error medio de gravedad: 0,65 puntos (las reglas, 1,80). Al pasar a la IA, el 13 % de los casos que dejaban pasar las reglas resultó no ser corrupción en España, y de los demás un 20 % eran opiniones; la forma del índice apenas cambió (correlación mensual 0,87).
- **Quién acusa a quién** (`corrupcion/acusaciones.py`, página `/acusaciones/`): en la misma petición del clasificador (así cada caso se lee una sola vez), en los casos de tipo `acusacion` la IA dice también quién acusa (hasta tres) y cómo sabe su partido: `nombrado` (lo dice el titular), `miembro` (persona que el modelo sabe que era cargo de ese partido en esa fecha), `gobierno` (el partido que lo preside), `sin_partido` o `desconocido`; y los partidos acusados, que son los `partidos` del propio caso (tabla `casos_acusacion`). Juntarlo todo no cambió la precisión: en las mismas muestras, fase 73–76 % (por separado, 71 %) y los mismos pares acusador → acusado (51 de 59) que la pasada separada; el lote bajó a 25 casos porque la respuesta es más larga. La página muestra la matriz origen → destino, los pares con más acusaciones por 10.000 titulares, los principales acusadores (agrupados por apellido y partido) y los titulares de cada celda; una casilla deja solo lo que nombra el titular. `AFILIACIONES` corrige errores sistemáticos del modelo con personas concretas; se aplica al leer, así que no hace falta reclasificar. `python cli.py acusaciones` conserva una petición propia, más corta, solo para las acusaciones que se queden sin analizar (las clasificadas antes de juntarlo, o heredadas al agrupar casos); el servidor la usa como red de seguridad (`ACUSACIONES_PETICIONES`), normalmente sin nada que hacer. El histórico se hizo así: unos 7.000 casos, ~2 h, ~1 $. En una muestra de 60, origen y destino coincidieron con Claude en 55.
- El primer clasificador, solo de partidos (`partidos.py`, tabla `casos_partido`, `python cli.py partidos`), ya no se usa; el módulo conserva `pedir_json`, que usan el clasificador y los resúmenes.
- **Elección del modelo** (precisión en partidos, muestra de 296 casos frente a una clasificación independiente hecha por Claude): GLM-5.3 Flash con esfuerzo `medium`, 91,9 %; `gemini-3.5-flash`, 91,6 %; `gemini-3.5-flash-lite`, 86,1 % (confunde a menudo a quien acusa con el implicado). Se descartó Gemini porque su nivel gratuito admite muy pocas peticiones al día y en diciembre de 2026 estaba saturado (503) la mayor parte del tiempo.
- El panel muestra el % de casos de cada año con cada partido implicado. Mide presencia en las noticias, no culpabilidad.
- **Enfoque de cada medio** (`indice.por_medio`, `/api/medios`): para cada medio con al menos 300 noticias de corrupción del GKG, el % de ellas que implica a cada partido frente al esperado si, en los mismos meses, hubiera publicado lo mismo que la media (así no cuenta cuándo empezó a recogerlo GDELT ni quién gobernaba). El gráfico sitúa cada medio en el eje PP − PSOE, con el margen de error del 95 % (error típico de la diferencia por noticia). Un enfoque marcado no prueba sesgo: también influyen la cobertura regional y la especialización. Europa Press, que es una agencia, sale neutral (−1,8 ± 1,8), lo que respalda el método.

Los puntuadores con IA (Gemini y Groq) usan la misma escala. Solo reciben las noticias que pasan el filtro local, para ahorrar peticiones. Si una llamada falla, se usa la puntuación local.

## Estructura

```
cli.py                    línea de comandos
corrupcion/
  fuentes/gdelt.py        GDELT DOC 2.0 API (histórico; bloqueada) y diagnóstico
  fuentes/gkg.py          ficheros GKG de GDELT (titulares de la prensa española cada 15 min)
  fuentes/gkg_historico.py  histórico del GKG desde BigQuery (consulta + importador)
  fuentes/guardian.py     The Guardian Open Platform
  fuentes/rss.py          RSS de medios españoles
  fuentes/cgpj.py         Excel anual del repositorio de corrupción del CGPJ
  fuentes/indices.py      IPC (Transparency International) y Banco Mundial
  puntuacion.py           reglas por palabras clave + Gemini / Groq
  indice.py               agregación por mes/año
  actualizacion.py        actualización diaria + relleno progresivo del histórico
  api.py                  API FastAPI + servidor del dashboard
  db.py                   PostgreSQL (psycopg 3 + pool; crea el esquema al arrancar)
frontend/                 la web: React + TypeScript + Tailwind (Vite)
  src/paneles/            un componente por panel de la portada
  src/components/         gráficos SVG, tooltip, panel, tabla, pie
  src/legal/              aviso legal, privacidad y cookies
web/                      la web compilada (npm run build; no se versiona)
```

## Limitaciones conocidas

- **La API de GDELT** responde 429 desde tu red y desde el droplet (diciembre de 2026), incluso a una primera petición, así que el histórico de noticias anterior a la puesta en marcha no se rellena. Para el día a día se usan los ficheros GKG. Para el histórico, la alternativa es consultar el GKG en Google BigQuery una vez.
- **Los ficheros GKG** no tienen el texto, solo el titular, y los temas de GDELT son demasiado ruidosos para filtrar. Se usa el mismo filtro por palabras clave que con los RSS.
- La cobertura de GDELT crece con los años: el número de casos por año no es del todo comparable. Para comparar años, usa la serie de **cobertura**.
- Las reglas por palabras clave son solo el primer filtro (titular y primeros 300 caracteres del resumen): la IA decide después si es corrupción en España, el tipo y la fase. La IA también se equivoca (fase exacta, 71–76 %; atribuir partido a personas poco conocidas); `AFILIACIONES` corrige los errores repetidos.
- El lector del Excel del CGPJ depende de los nombres de sus hojas. Si el CGPJ cambia el formato, la actualización registra el error y conserva los datos anteriores.
- La agrupación en casos usa solo la similitud del titular. Un mismo caso con titulares muy distintos cuenta varias veces (por eso no se calculan «exclusivas» por medio).

## Ideas para ampliar

- Serie del CIS, procesando cada barómetro.
- Datos trimestrales del CGPJ (también se publican) y desglose por comunidad autónoma.
- Etiquetar el caso (Gürtel, ERE, Koldo…) y el partido o institución con el LLM.
