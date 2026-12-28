#!/bin/bash
set -e
echo "[entrypoint] running migrations"
./scripts/migrate.sh
echo "[entrypoint] migrations finished"
