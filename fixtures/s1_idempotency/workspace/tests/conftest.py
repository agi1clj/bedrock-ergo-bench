import pytest
from fastapi.testclient import TestClient

from app import db
from app.main import app


@pytest.fixture()
def client():
    db.init()
    with db.connect() as conn:
        conn.execute("TRUNCATE payments")
    return TestClient(app)
