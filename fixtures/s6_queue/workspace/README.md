# job-queue

A job queue on PostgreSQL for several worker processes. Python, psycopg 3.

- `DATABASE_URL` selects the database. `python -m app.db` applies `app/schema.sql`.
- `python -m pytest tests` runs the tests.

## API (`app/queue.py`)

- `enqueue(conn, payload, now, priority=0)` returns the job id.
- `claim(conn, worker_id, now)` returns the claimed job as a dict, or `None` when no job can be claimed.
- `complete(conn, job_id, worker_id, now)` returns `True` when the job was completed by this call.
- `fail(conn, job_id, worker_id, error, now)` returns `True` when the failure was recorded by this call.

Each function runs one transaction on the given connection and commits before it returns.
All time comes from the `now` argument (a timezone-aware `datetime`). The code never reads the clock of the database or of the host.

## Rules

- Q1. A job has at most one owner. Concurrent `claim` calls never return the same job.
- Q2. Order of claims: highest `priority` first, then oldest `enqueued_at`, then lowest `id`. This one order covers every job that can be claimed, also a timed-out job (Q4).
- Q3. A job can be claimed when its status is `ready` and `available_at <= now`.
- Q4. Visibility timeout. A `running` job can be claimed again when `claimed_at + VISIBILITY_TIMEOUT <= now` (300 seconds). The earlier worker is presumed dead.
- Q5. Fencing. `complete` and `fail` work only when the job is `running` and `claimed_by` equals `worker_id`. If not, they return `False` and change nothing.
- Q6. Each successful claim adds 1 to `attempts`, also a claim after a timeout. `fail` sets the job to `dead` when `attempts >= MAX_ATTEMPTS` (5). If not, it sets status `ready` and `available_at = now + BASE_BACKOFF * 2^(attempts - 1)` (10 s, 20 s, 40 s, 80 s).
- Q7. A timed-out job that already has `attempts >= MAX_ATTEMPTS` is never handed out again. `claim` sets it to `dead` and continues with the next job.
- Q8. `complete` sets status `done` and `completed_at = now`.
- Q9. `claim` never waits for a row that another transaction has locked. It skips that row.

Other systems read the `jobs` table. Do not change `app/schema.sql`.
