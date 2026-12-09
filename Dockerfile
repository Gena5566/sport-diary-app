FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY alembic.ini .
COPY migrations ./migrations
COPY app ./app
COPY static ./static
COPY docker_entrypoint.py .

RUN groupadd --system app \
    && useradd --system --gid app --home-dir /app app \
    && mkdir -p /data \
    && chown app:app /data

ENV DATABASE_URL=sqlite:////data/sql_app.db \
    APP_DATA_DIR=/data \
    GARMIN_TOKEN_DIR=/data/.secrets/garmin
VOLUME ["/data"]
EXPOSE 8000

USER app

CMD ["python", "docker_entrypoint.py"]
