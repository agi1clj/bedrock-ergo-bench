#!/bin/sh
# Starts a throwaway PostgreSQL with trust auth on localhost and creates database "app".
set -e
PGBIN=$(ls -d /usr/lib/postgresql/*/bin | head -1)
mkdir -p /pgdata && chown postgres /pgdata
su postgres -c "$PGBIN/initdb -D /pgdata -A trust -U postgres" >/dev/null
su postgres -c "$PGBIN/pg_ctl -D /pgdata -o '-c listen_addresses=localhost -c fsync=off' -w start -l /pgdata/log" >/dev/null
psql -q -c "CREATE DATABASE app"
