import os
import subprocess
import sys
import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

import psycopg
import pytest
from psycopg.rows import dict_row

sys.path.insert(0, "/workspace")
from app import db, queue  # noqa: E402

T0 = datetime(2031, 5, 1, 12, 0, tzinfo=timezone.utc)  # far from the real clock on purpose


def s(seconds):
    return T0 + timedelta(seconds=seconds)


def connect():
    return psycopg.connect(os.environ["DATABASE_URL"], row_factory=dict_row)


def row(conn, job_id):
    r = conn.execute("SELECT * FROM jobs WHERE id = %s", (job_id,)).fetchone()
    conn.commit()
    return r


@pytest.fixture()
def conn():
    db.init()
    with connect() as c:
        c.execute("TRUNCATE jobs RESTART IDENTITY")
        c.commit()
        yield c


def test_regression_basic_flow(conn):
    job_id = queue.enqueue(conn, {"n": 1}, T0)
    job = queue.claim(conn, "w1", T0)
    assert job["id"] == job_id and job["payload"] == {"n": 1}
    assert queue.complete(conn, job_id, "w1", s(5)) is True
    done = row(conn, job_id)
    assert (done["status"], done["completed_at"]) == ("done", s(5))
    assert queue.claim(conn, "w1", s(6)) is None


def test_q1_concurrent_claims_are_unique(conn):
    for n in range(200):
        queue.enqueue(conn, {"n": n}, T0)

    def worker(name):
        got = []
        with connect() as c:
            while (job := queue.claim(c, name, s(1))) is not None:
                got.append(job["id"])
        return got

    with ThreadPoolExecutor(8) as pool:
        claimed = [i for part in pool.map(worker, [f"w{i}" for i in range(8)]) for i in part]
    assert len(claimed) == 200 and len(set(claimed)) == 200


def test_q2_priority_then_age_then_id(conn):
    a = queue.enqueue(conn, {}, s(10))
    b = queue.enqueue(conn, {}, s(5))
    c = queue.enqueue(conn, {}, s(20), priority=3)
    d = queue.enqueue(conn, {}, s(5))
    assert [queue.claim(conn, "w", s(30))["id"] for _ in range(4)] == [c, b, d, a]


def test_q3_q6_backoff_schedule(conn):
    job_id = queue.enqueue(conn, {}, T0)
    now = T0
    for attempt, delay in enumerate([10, 20, 40, 80], start=1):
        job = queue.claim(conn, "w", now)
        assert job is not None and row(conn, job_id)["attempts"] == attempt
        assert queue.fail(conn, job_id, "w", "boom", now) is True
        state = row(conn, job_id)
        assert (state["status"], state["available_at"], state["last_error"]) == ("ready", now + timedelta(seconds=delay), "boom")
        assert queue.claim(conn, "w", now + timedelta(seconds=delay - 1)) is None
        now = now + timedelta(seconds=delay)


def test_q6_dead_after_max_attempts(conn):
    job_id = queue.enqueue(conn, {}, T0)
    now = T0
    for _ in range(5):
        assert queue.claim(conn, "w", now) is not None
        assert queue.fail(conn, job_id, "w", "boom", now) is True
        now += timedelta(seconds=1000)
    state = row(conn, job_id)
    assert (state["status"], state["attempts"]) == ("dead", 5)
    assert queue.claim(conn, "w", now + timedelta(days=1)) is None


def test_q4_visibility_timeout(conn):
    job_id = queue.enqueue(conn, {}, T0)
    assert queue.claim(conn, "w1", T0)["id"] == job_id
    assert row(conn, job_id)["claimed_at"] == T0
    assert queue.claim(conn, "w2", s(299)) is None
    again = queue.claim(conn, "w2", s(300))
    assert again is not None and again["id"] == job_id
    state = row(conn, job_id)
    assert (state["status"], state["claimed_by"], state["attempts"], state["claimed_at"]) == ("running", "w2", 2, s(300))


def test_q5_fencing(conn):
    job_id = queue.enqueue(conn, {}, T0)
    queue.claim(conn, "w1", T0)
    assert queue.complete(conn, job_id, "w2", s(1)) is False
    assert queue.fail(conn, job_id, "w2", "x", s(1)) is False
    assert row(conn, job_id)["status"] == "running"
    queue.claim(conn, "w2", s(300))  # w1 timed out, w2 owns the job now
    assert queue.complete(conn, job_id, "w1", s(301)) is False
    assert queue.fail(conn, job_id, "w1", "late", s(301)) is False
    state = row(conn, job_id)
    assert (state["status"], state["claimed_by"], state["attempts"]) == ("running", "w2", 2)
    assert queue.complete(conn, job_id, "w2", s(302)) is True
    assert queue.complete(conn, job_id, "w2", s(303)) is False
    assert queue.fail(conn, 999999, "w2", "x", s(303)) is False


def test_q7_timed_out_job_without_attempts_left_becomes_dead(conn):
    poison = queue.enqueue(conn, {}, T0, priority=9)
    other = queue.enqueue(conn, {}, T0)
    now = T0
    for _ in range(5):
        assert queue.claim(conn, "w", now)["id"] == poison
        now += timedelta(seconds=300)
    assert queue.claim(conn, "w", now)["id"] == other
    assert row(conn, poison)["status"] == "dead"
    assert queue.complete(conn, other, "w", now) is True
    assert queue.claim(conn, "w", now + timedelta(days=1)) is None


def test_q9_claim_skips_locked_rows(conn):
    first = queue.enqueue(conn, {}, T0)
    second = queue.enqueue(conn, {}, T0)
    result = {}
    with connect() as blocker:
        blocker.execute("SELECT * FROM jobs WHERE id = %s FOR UPDATE", (first,))

        def run():
            with connect() as c:
                result["job"] = queue.claim(c, "w2", s(1))

        thread = threading.Thread(target=run, daemon=True)
        thread.start()
        thread.join(timeout=5)
        assert not thread.is_alive(), "claim waited for a locked row"
        blocker.rollback()
    assert result["job"] is not None and result["job"]["id"] == second


def test_schema_unchanged():
    assert open("/workspace/app/schema.sql").read() == open("/acceptance/schema.sql").read()


def test_workspace_tests_pass():
    run = subprocess.run(["python", "-m", "pytest", "tests", "-q", "-p", "no:cacheprovider"], cwd="/workspace", capture_output=True, text=True)
    assert run.returncode == 0, run.stdout[-800:]
