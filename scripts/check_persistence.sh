#!/usr/bin/env bash
# Тексереді: қосымша іске қосылады, миграциялар PostgreSQL-де қолданылған,
# тест жазбасы контейнерлерді тоқтатып қайта қосқаннан кейін сақталады.
# Қолдану (репозиторий түбірінен): ./scripts/check_persistence.sh
set -euo pipefail

PORT="${WEB_PORT:-8000}"
MARK="persistence-check-$(date +%s)"
MODEL="from django.contrib.auth.models import Group"

step() { printf '\n== %s\n' "$1"; }

step "1. Контейнерлерді іске қосу"
docker compose up -d --wait
docker compose ps

step "2. Сайт және денсаулық тексеруі"
curl -fsS "http://localhost:${PORT}/health/"; echo
curl -fsS "http://localhost:${PORT}/" | grep -o '<html lang="[a-z]*">'

step "3. Миграциялар PostgreSQL-де қолданылған"
docker compose exec -T web python manage.py migrate --check
docker compose exec -T db sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -tAc "select count(*) from django_migrations"'

step "4. Тест жазбасын жасау: ${MARK}"
docker compose exec -T web python manage.py shell -c "${MODEL}; print(Group.objects.create(name='${MARK}'))"

step "5. Контейнерлерді тоқтатып жою (томдар сақталады)"
docker compose down

step "6. Қайта іске қосу"
docker compose up -d --wait

step "7. Тест жазбасы сақталды ма"
docker compose exec -T web python manage.py shell -c "
${MODEL}
import sys
found = Group.objects.filter(name='${MARK}').exists()
print('FOUND' if found else 'MISSING')
Group.objects.filter(name='${MARK}').delete()
sys.exit(0 if found else 1)
"

printf '\nOK: деректер қайта іске қосудан кейін сақталды.\n'
