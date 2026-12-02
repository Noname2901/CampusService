#!/usr/bin/env bash
# Қалпына келтіру жаттығуы (NFR-08, docs/adr/0003), жергілікті Docker Compose-та:
#   1) backup_db — жұмыс дерекқорының көшірмесі (pg_dump + манифест);
#   2) бөлек, бос campusservice_restore_check дерекқорын жасау;
#   3) restore_check — көшірмені сол дерекқорға қалпына келтіріп, жолдар санын манифестпен салыстыру;
#   4) тексеру дерекқорын жою.
# Жұмыс дерекқоры өзгермейді. Қолдану (репозиторий түбірінен): ./scripts/restore_drill.sh
set -euo pipefail

CHECK_DB=campusservice_restore_check
BACKUP_DIR=/tmp/campusservice-backups

step() { printf '\n== %s\n' "$1"; }

step "1. Контейнерлер"
docker compose up -d --wait

step "2. Көшірме жасау"
docker compose exec -T web python manage.py backup_db --local-dir "$BACKUP_DIR"

step "3. Бөлек бос дерекқор: $CHECK_DB"
docker compose exec -T db sh -c "dropdb -U \"\$POSTGRES_USER\" --if-exists $CHECK_DB && createdb -U \"\$POSTGRES_USER\" $CHECK_DB"

step "4. Қалпына келтіру және салыстыру"
status=0
docker compose exec -T web sh -c "python manage.py restore_check --local-dir $BACKUP_DIR --target-url \"postgresql://\$POSTGRES_USER:\$POSTGRES_PASSWORD@db:5432/$CHECK_DB\"" || status=$?

step "5. Тексеру дерекқорын жою"
docker compose exec -T db sh -c "dropdb -U \"\$POSTGRES_USER\" --if-exists $CHECK_DB"

if [ "$status" -ne 0 ]; then
  printf '\nFAILED: қалпына келтіру тексеруі өтпеді.\n'
  exit "$status"
fi
printf '\nOK: көшірме бөлек дерекқорға қалпына келтірілді, деректер манифестпен сәйкес.\n'
