#!/bin/bash
set -euo pipefail
: "${DATABASE_URL:?DATABASE_URL is required}"
cd "$(dirname "$0")/.."
run() { psql "$DATABASE_URL" -v ON_ERROR_STOP=1 -q -X "$@"; }
run -c "CREATE TABLE IF NOT EXISTS schema_migrations (version text PRIMARY KEY, applied_at timestamptz NOT NULL DEFAULT now())"
for f in migrations/*.sql; do
  version="$(basename "$f" | cut -d_ -f1)"
  if [ "$(run -At -c "SELECT 1 FROM schema_migrations WHERE version = '$version'")" = "1" ]; then
    continue
  fi
  echo "[migrate] applying $f"
  run -1 -f "$f" -c "INSERT INTO schema_migrations (version) VALUES ('$version')"
done
echo "[migrate] done"
