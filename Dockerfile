FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /srv

# Install dependencies first so this layer is cached until requirements change.
COPY requirements.txt .
RUN pip install -r requirements.txt

COPY wsgi.py .
COPY app ./app

# Run as an unprivileged user; /srv/instance holds stored contact messages.
RUN useradd --system --no-create-home appuser \
    && mkdir -p /srv/instance \
    && chown appuser /srv/instance
USER appuser

EXPOSE 8000
VOLUME ["/srv/instance"]

HEALTHCHECK --interval=30s --timeout=3s --start-period=5s \
    CMD python -c "import urllib.request as u; u.urlopen('http://127.0.0.1:8000/healthz', timeout=2)" || exit 1

# Cloud Run injects $PORT (8080); falls back to 8000 locally / docker-compose.
CMD exec gunicorn --bind 0.0.0.0:${PORT:-8000} --workers 2 --threads 4 --access-logfile - wsgi:app
