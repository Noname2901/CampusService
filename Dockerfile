FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    WEB_CONCURRENCY=3

WORKDIR /app

RUN useradd --create-home --uid 1000 app

# pg_dump / pg_restore — күнделікті резервтік көшірме және қалпына келтіру тексеруі (docs/adr/0003).
RUN apt-get update \
    && apt-get install -y --no-install-recommends postgresql-client \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install -r requirements.txt

# gunicorn.conf.py — email outbox өңдеушісін әр жұмыс процесінде іске қосады (docs/adr/0004).
COPY manage.py render.yaml gunicorn.conf.py ./
COPY docker/entrypoint.sh docker/predeploy.sh ./docker/
COPY src ./src
COPY tests ./tests

# Статикалық файлдар образ жиналғанда дайындалады. Мұндағы мәндер құпия емес,
# олар тек collectstatic командасы үшін қажет.
RUN DJANGO_SECRET_KEY=build-only POSTGRES_PASSWORD=build-only \
    python manage.py collectstatic --noinput \
    && chmod +x docker/entrypoint.sh docker/predeploy.sh \
    && mkdir -p /app/media/avatars && chown -R app:app /app/media

USER app

EXPOSE 8000

ENTRYPOINT ["docker/entrypoint.sh"]
# Gunicorn жұмыс процестерінің санын WEB_CONCURRENCY айнымалысынан алады.
CMD ["gunicorn", "--pythonpath", "src", "config.wsgi:application", \
     "--bind", "0.0.0.0:8000", "--access-logfile", "-"]
