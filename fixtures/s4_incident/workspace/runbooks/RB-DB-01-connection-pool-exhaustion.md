# RB-DB-01 Connection pool exhaustion

Symptoms: `db pool acquire timeout` in the application, `query_wait_timeout` in pgbouncer, while PostgreSQL is healthy and has free connections.

1. Compare pgbouncer `default_pool_size` with the application demand (pods x pool_max) and with PostgreSQL `max_connections`.
2. Check the change log for a recent pool or replica count change.
3. Recovery: restore the last known good pool settings in `deploy/pgbouncer/pgbouncer.ini` through a change request, then reload pgbouncer (`RELOAD`). Do not restart PostgreSQL.
4. Confirm that `wait` in the pgbouncer stats returns below 1 ms and that application errors stop.
