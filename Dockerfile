FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PROTUNE_DATA_DIR=/data \
    PROTUNE_BIND=0.0.0.0 \
    PROTUNE_DESKTOP=0 \
    PORT=5055

WORKDIR /app
COPY . /app

RUN useradd --system --uid 10001 --create-home protune \
    && mkdir -p /data /app/static/img/logos \
    && chown -R protune:protune /data /app/static/img/logos

USER protune
EXPOSE 5055

HEALTHCHECK --interval=30s --timeout=3s --start-period=5s --retries=3 \
    CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:5055/healthz', timeout=2)"]

CMD ["python", "app.py"]
