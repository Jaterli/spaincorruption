FROM python:3.11-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PORT=8000 \
    ACTUALIZACION_AUTOMATICA=1

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY corrupcion ./corrupcion
COPY web ./web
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
