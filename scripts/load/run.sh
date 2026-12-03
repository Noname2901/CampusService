#!/usr/bin/env bash
# Бір жүктеме сценарийін k6 (Docker) арқылы іске қосады және нәтижені docs/testing/load/results/ ішіне сақтайды.
# Қолдану: scripts/load/run.sh read|write|mixed ROOM_ID CATEGORY_ID [BASE_URL]
# Орта айнымалылары (міндетті емес):
#   LOAD_PASSWORD  — seed скриптіне берілген құпиясөз (бос болса, екеуінде де әдепкі тест мәні);
#   LOAD_STUDENTS  — seed-тегі студенттер саны (әдепкі 30; NFR-03 үшін 50);
#   OUT_NAME       — нәтиже файлының атауы (әдепкі — сценарий атауы);
#   OUT_DIR        — нәтиже каталогы (әдепкі docs/testing/load/results);
#   VUS, DURATION, WARMUP_S — тек smoke тексеру үшін; NFR нәтижелері әдепкі мәндермен алынады.
set -euo pipefail
SCENARIO=$1 ROOM_ID=$2 CATEGORY_ID=$3 BASE_URL=${4:-http://localhost:8000}
ROOT=$(cd "$(dirname "$0")/../.." && pwd)
OUT=${OUT_DIR:-$ROOT/docs/testing/load/results}
NAME=${OUT_NAME:-$SCENARIO}
mkdir -p "$OUT"
chmod a+rwx "$OUT"
docker run --rm --network host \
  -v "$ROOT/scripts/load:/scripts:ro" -v "$OUT:/out" \
  -e SCENARIO="$SCENARIO" -e ROOM_ID="$ROOM_ID" -e CATEGORY_ID="$CATEGORY_ID" -e BASE_URL="$BASE_URL" \
  -e LOAD_STUDENTS="${LOAD_STUDENTS:-30}" -e LOAD_PASSWORD="${LOAD_PASSWORD:-}" \
  -e VUS="${VUS:-}" -e DURATION="${DURATION:-}" -e WARMUP_S="${WARMUP_S:-}" \
  grafana/k6:1.3.0 run --quiet --summary-export "/out/$NAME.json" /scripts/campusservice.js \
  2>&1 | tee "$OUT/$NAME.txt"
