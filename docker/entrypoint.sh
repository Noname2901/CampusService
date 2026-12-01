#!/bin/sh
# Контейнер іске қосылғанда миграцияларды қолданады, содан кейін негізгі команданы орындайды.
set -e

if [ "${DJANGO_MIGRATE_ON_START:-1}" = "1" ]; then
    python manage.py migrate --noinput
fi

exec "$@"
