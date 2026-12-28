from datetime import timedelta

from app import queue
from tests.test_queue import T0, conn  # noqa: F401


def test_fencing_and_timeout(conn):  # noqa: F811
    job_id = queue.enqueue(conn, {}, T0)
    assert queue.claim(conn, "w1", T0)["id"] == job_id
    assert queue.claim(conn, "w2", T0 + timedelta(seconds=299)) is None
    assert queue.claim(conn, "w2", T0 + timedelta(seconds=300))["attempts"] == 2
    assert not queue.complete(conn, job_id, "w1", T0 + timedelta(seconds=301))
    assert queue.complete(conn, job_id, "w2", T0 + timedelta(seconds=301))


def test_backoff_and_priority(conn):  # noqa: F811
    low = queue.enqueue(conn, {}, T0)
    high = queue.enqueue(conn, {}, T0, priority=5)
    assert queue.claim(conn, "w1", T0)["id"] == high
    assert queue.fail(conn, high, "w1", "boom", T0)
    assert queue.claim(conn, "w1", T0 + timedelta(seconds=9))["id"] == low
