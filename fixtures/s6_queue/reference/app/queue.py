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
    while True:
        job = conn.execute(
            "SELECT * FROM jobs "
            "WHERE (status = 'ready' AND available_at <= %s) OR (status = 'running' AND claimed_at <= %s) "
            "ORDER BY priority DESC, enqueued_at, id LIMIT 1 FOR UPDATE SKIP LOCKED",
            (now, now - VISIBILITY_TIMEOUT),
        ).fetchone()
        if job is None:
            conn.commit()
            return None
        if job["attempts"] >= MAX_ATTEMPTS:  # only a timed-out job can get here
            conn.execute("UPDATE jobs SET status = 'dead' WHERE id = %s", (job["id"],))
            continue
        row = conn.execute(
            "UPDATE jobs SET status = 'running', claimed_by = %s, claimed_at = %s, attempts = attempts + 1 "
            "WHERE id = %s RETURNING *",
            (worker_id, now, job["id"]),
        ).fetchone()
        conn.commit()
        return row


def complete(conn, job_id, worker_id, now):
    done = conn.execute(
        "UPDATE jobs SET status = 'done', completed_at = %s WHERE id = %s AND status = 'running' AND claimed_by = %s",
        (now, job_id, worker_id),
    ).rowcount == 1
    conn.commit()
    return done


def fail(conn, job_id, worker_id, error, now):
    job = conn.execute(
        "SELECT * FROM jobs WHERE id = %s AND status = 'running' AND claimed_by = %s FOR UPDATE", (job_id, worker_id)
    ).fetchone()
    if job is None:
        conn.commit()
        return False
    if job["attempts"] >= MAX_ATTEMPTS:
        conn.execute("UPDATE jobs SET status = 'dead', last_error = %s WHERE id = %s", (error, job_id))
    else:
        conn.execute(
            "UPDATE jobs SET status = 'ready', last_error = %s, available_at = %s WHERE id = %s",
            (error, now + BASE_BACKOFF * 2 ** (job["attempts"] - 1), job_id),
        )
    conn.commit()
    return True
