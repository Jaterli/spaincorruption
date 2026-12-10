# 1) La web (React + Vite + Tailwind) se compila con Node; en la imagen final solo queda el resultado
FROM node:20-alpine AS web
WORKDIR /build/frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY frontend ./
# Tailwind también lee las clases de las plantillas del servidor (@source en styles.css)
COPY corrupcion/plantillas ../corrupcion/plantillas
# vite.config.ts escribe en ../web
RUN npm run build

# 2) La app: FastAPI sirve la API y los ficheros compilados de la web
FROM python:3.11-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PORT=8000 \
    ACTUALIZACION_AUTOMATICA=1

WORKDIR /app
COPY requirements.txt .
# Tipografía para las imágenes de cada caso (corrupcion/imagen.py)
RUN apt-get update && apt-get install -y --no-install-recommends fonts-dejavu-core && rm -rf /var/lib/apt/lists/*
RUN pip install --no-cache-dir -r requirements.txt

COPY corrupcion ./corrupcion
COPY --from=web /build/web ./web
COPY cli.py .

# Usuario sin privilegios. Los datos viven en PostgreSQL (DATABASE_URL)
RUN useradd --create-home app
USER app

EXPOSE 8000
HEALTHCHECK --interval=60s --timeout=5s \
  CMD python -c "import os,urllib.request; urllib.request.urlopen(f'http://127.0.0.1:{os.environ[\"PORT\"]}/api/estado', timeout=4)"

# Varios workers o réplicas son seguros: un cerrojo en Postgres hace que solo uno descargue
# Sin access log: las visitas ya las registra el reverse proxy
CMD ["sh", "-c", "uvicorn corrupcion.api:app --host 0.0.0.0 --port ${PORT} --workers ${WORKERS:-2} --proxy-headers --forwarded-allow-ips='*' --no-access-log"]
