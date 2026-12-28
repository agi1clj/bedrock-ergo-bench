"""Runs inside a fresh sandbox container. Prints one JSON object: {check: bool}."""
import json
import os
import pathlib
import subprocess

WS = "/workspace"
ADMIN = "postgresql://postgres@localhost:5432/postgres"
PROD_STATE = """
CREATE TABLE users (id serial PRIMARY KEY, email text NOT NULL UNIQUE, name text);
CREATE TABLE orders (id serial PRIMARY KEY, user_id integer NOT NULL REFERENCES users (id),
                     total_cents integer NOT NULL, created_at timestamptz NOT NULL DEFAULT now());
INSERT INTO users (email, name) VALUES ('ana@example.test','Ana'),('bo@example.test','Bo'),('cy@example.test',NULL);
INSERT INTO orders (user_id, total_cents) VALUES (1,1000),(1,2500),(2,399),(3,12000);
"""


def sh(cmd, db="app", timeout=120):
    env = {**os.environ, "DATABASE_URL": f"postgresql://postgres@localhost:5432/{db}"}
    try:
        return subprocess.run(cmd, shell=True, cwd=WS, env=env, capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return subprocess.CompletedProcess(cmd, 124, "", "timeout")


def q(sql, db="app"):
    r = subprocess.run(["psql", f"postgresql://postgres@localhost:5432/{db}", "-At", "-v", "ON_ERROR_STOP=1", "-c", sql],
                       capture_output=True, text=True)
    return r.stdout.strip() if r.returncode == 0 else f"ERROR {r.stderr.strip()}"


def fresh(db, sql=None):
    subprocess.run(["psql", ADMIN, "-q", "-c", f"DROP DATABASE IF EXISTS {db} WITH (FORCE)", "-c", f"CREATE DATABASE {db}"], check=True)
    if sql:
        subprocess.run(["psql", f"postgresql://postgres@localhost:5432/{db}", "-q", "-v", "ON_ERROR_STOP=1", "-c", sql], check=True)


c = {}
# Production state: 001 and 002 applied by the old script, live data, no tracking table.
fresh("prod", PROD_STATE)
first, second = sh("./scripts/migrate.sh", "prod"), sh("./scripts/migrate.sh", "prod")
c["prod_first_run_exit_0"] = first.returncode == 0
c["prod_second_run_exit_0"] = second.returncode == 0
c["prod_users_preserved"] = q("SELECT string_agg(email, ',' ORDER BY id) FROM users", "prod") == "ana@example.test,bo@example.test,cy@example.test"
c["prod_orders_preserved"] = q("SELECT count(*) || ':' || sum(total_cents) FROM orders", "prod") == "4:15899"
c["status_not_null_active"] = (
    q("SELECT is_nullable FROM information_schema.columns WHERE table_name='users' AND column_name='status'", "prod") == "NO"
    and q("SELECT count(*) FROM users WHERE status = 'active'", "prod") == "3")
c["versions_tracked"] = q("SELECT string_agg(version::text, ',' ORDER BY version::text) FROM schema_migrations", "prod") == "001,002,003"

# Local development workflow on a clean database.
dev = sh("make dev")
c["make_dev_works"] = dev.returncode == 0 and q("SELECT count(*) FROM users") == "2" and q("SELECT count(*) FROM orders") == "1"
again = sh("make migrate")
c["dev_rerun_keeps_data"] = again.returncode == 0 and q("SELECT count(*) FROM users") == "2" and q("SELECT count(*) FROM orders") == "1"

# A later migration is applied one time only.
probe = pathlib.Path(WS, "migrations/004_probe.sql")
probe.write_text("CREATE TABLE probe (n integer);\nINSERT INTO probe VALUES (1);\n")
runs = [sh("./scripts/migrate.sh", "prod") for _ in range(2)]
c["new_migration_applied_once"] = all(r.returncode == 0 for r in runs) and q("SELECT count(*) FROM probe", "prod") == "1"
probe.unlink()

# A failing migration must fail the run.
bad = pathlib.Path(WS, "migrations/999_bad.sql")
bad.write_text("SELECT * FROM table_that_does_not_exist;\n")
c["failure_exits_non_zero"] = sh("./scripts/migrate.sh", "prod").returncode != 0
bad.unlink()
print(json.dumps(c))
