from datetime import datetime, timezone

import pytest

from app import db, queue

T0 = datetime(2031, 5, 1, 12, 0, tzinfo=timezone.utc)


@pytest.fixture()
def conn():
    db.init()
    with db.connect() as c:
        c.execute("TRUNCATE jobs RESTART IDENTITY")
        c.commit()
        yield c


def test_claim_and_complete(conn):
    job_id = queue.enqueue(conn, {"n": 1}, T0)
    job = queue.claim(conn, "w1", T0)
    assert job["id"] == job_id
    assert queue.complete(conn, job_id, "w1", T0)
    assert queue.claim(conn, "w1", T0) is None
