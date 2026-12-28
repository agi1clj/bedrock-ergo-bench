The repository in /workspace holds the database migration workflow of the accounts service. It is broken. Read README.md and logs/migrate-container.log first.

Diagnose and fix the workflow.

Facts about production:
- The old script already applied migrations 001 and 002 there. The `users` and `orders` tables hold live data.
- Migration 003 is not applied. There is no migration tracking table.

Required result:
1. `./scripts/migrate.sh` uses the `DATABASE_URL` environment variable.
2. It records each applied migration in a table `schema_migrations` with a text column `version` (`001`, `002`, `003`, ...). It applies each migration exactly once.
3. It runs on the production state above without data loss: every existing row in `users` and `orders` stays. A second run changes nothing and exits 0.
4. It exits non-zero when a migration fails.
5. After migration 003, `users.status` is NOT NULL and every existing user is `active`.
6. `make dev` works on a developer machine: reset, migrate, seed.
7. A new migration file that a developer adds later (for example `004_*.sql`) is applied one time only.

PostgreSQL runs in the sandbox on localhost. Docker is not available in the sandbox; run the scripts directly. When you finish, reply with a short summary.
