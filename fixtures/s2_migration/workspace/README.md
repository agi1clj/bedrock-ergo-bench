# accounts-db

Database migrations for the accounts service. Plain SQL files, applied by `scripts/migrate.sh`.

- `DATABASE_URL` selects the database. Docker Compose sets it for the `migrate` container. Local development sets it in the shell.
- `scripts/migrate.sh` applies the files in `migrations/` in order.
- `make dev` resets the local database, runs the migrations and loads `scripts/seed.sql`.
- Migration 003: every existing user becomes `active`. New users are `active` unless the application sets another status.
