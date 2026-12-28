#!/bin/bash
set -e
DB_URL="postgresql://postgres@db:5432/app"
cd "$(dirname "$0")/.."
for f in migrations/*.sql; do
  echo "[migrate] applying $f"
  psql "$DB_URL" -f "$f"
done
echo "[migrate] done"
