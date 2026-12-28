from datetime import timedelta

from psycopg.types.json import Jsonb

VISIBILITY_TIMEOUT = timedelta(seconds=300)
BASE_BACKOFF = timedelta(seconds=10)
MAX_ATTEMPTS = 5


def enqueue(conn, payload, now, priority=0):
    row = conn.execute(
        "INSERT INTO jobs (payload, priority, enqueued_at, available_at) VALUES (%s, %s, %s, %s) RETURNING id",
        (Jsonb(payload), priority, now, now),
    ).fetchone()
    conn.commit()
    return row["id"]


def claim(conn, worker_id, now):
    job = conn.execute("SELECT * FROM jobs WHERE status = 'ready' ORDER BY id LIMIT 1").fetchone()
    if job is None:
        conn.commit()
        return None
    conn.execute(
        "UPDATE jobs SET status = 'running', claimed_by = %s, claimed_at = now() WHERE id = %s",
        (worker_id, job["id"]),
    )
    conn.commit()
    return {**job, "status": "running", "claimed_by": worker_id}


def complete(conn, job_id, worker_id, now):
    conn.execute("UPDATE jobs SET status = 'done', completed_at = %s WHERE id = %s", (now, job_id))
    conn.commit()
    return True


def fail(conn, job_id, worker_id, error, now):
    job = conn.execute("SELECT * FROM jobs WHERE id = %s", (job_id,)).fetchone()
    attempts = job["attempts"] + 1
    if attempts > MAX_ATTEMPTS:
        conn.execute("UPDATE jobs SET status = 'dead', attempts = %s, last_error = %s WHERE id = %s", (attempts, error, job_id))
    else:
        conn.execute(
            "UPDATE jobs SET status = 'ready', attempts = %s, last_error = %s, available_at = %s WHERE id = %s",
            (attempts, error, now + BASE_BACKOFF, job_id),
        )
    conn.commit()
    return True
