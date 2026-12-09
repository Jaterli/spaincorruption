FROM python:3.11-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PORT=8000 \
    DB_PATH=data/corrupcion.db \
    ACTUALIZACION_AUTOMATICA=1

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY corrupcion ./corrupcion
COPY web ./web
COPY cli.py .

# Usuario sin privilegios; la base de datos vive en un volumen persistente
RUN useradd --create-home app && mkdir -p /app/data && chown -R app /app/data
USER app
VOLUME ["/app/data"]

EXPOSE 8000
HEALTHCHECK --interval=60s --timeout=5s \
  CMD python -c "import os,urllib.request; urllib.request.urlopen(f'http://127.0.0.1:{os.environ[\"PORT\"]}/api/estado', timeout=4)"

# Un único worker: es el que programa la actualización diaria
CMD ["sh", "-c", "uvicorn corrupcion.api:app --host 0.0.0.0 --port ${PORT} --workers 1 --proxy-headers --forwarded-allow-ips='*'"]
