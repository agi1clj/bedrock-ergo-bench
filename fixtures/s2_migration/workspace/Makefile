DATABASE_URL ?= postgresql://postgres@localhost:5432/app
ADMIN_URL ?= postgresql://postgres@localhost:5432/postgres
export DATABASE_URL

.PHONY: dev dev-reset migrate seed

dev: dev-reset migrate seed

dev-reset:
	psql "$(ADMIN_URL)" -v ON_ERROR_STOP=1 -q -c "DROP DATABASE IF EXISTS app WITH (FORCE)" -c "CREATE DATABASE app"

migrate:
	./scripts/migrate.sh

seed:
	psql "$(DATABASE_URL)" -v ON_ERROR_STOP=1 -q -f scripts/seed.sql
