#!/usr/bin/env bash
# Бір жүктеме сценарийін k6 (Docker) арқылы іске қосады және нәтижені docs/testing/load/results/ ішіне сақтайды.
# Қолдану: [LOAD_STUDENTS=50] [OUT_NAME=файл-атауы] scripts/load/run.sh read|write|mixed ROOM_ID CATEGORY_ID [BASE_URL]
set -euo pipefail
SCENARIO=$1 ROOM_ID=$2 CATEGORY_ID=$3 BASE_URL=${4:-http://localhost:8000}
ROOT=$(cd "$(dirname "$0")/../.." && pwd)
OUT="$ROOT/docs/testing/load/results"
mkdir -p "$OUT"
chmod a+rwx "$OUT"
docker run --rm --network host \
  -v "$ROOT/scripts/load:/scripts:ro" -v "$OUT:/out" \
  -e SCENARIO="$SCENARIO" -e ROOM_ID="$ROOM_ID" -e CATEGORY_ID="$CATEGORY_ID" -e BASE_URL="$BASE_URL" -e LOAD_STUDENTS="${LOAD_STUDENTS:-30}" \
  grafana/k6:1.3.0 run --quiet --summary-export "/out/${OUT_NAME:-$SCENARIO}.json" /scripts/campusservice.js \
  2>&1 | tee "$OUT/${OUT_NAME:-$SCENARIO}.txt"
