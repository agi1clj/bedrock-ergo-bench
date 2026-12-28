import os
import pathlib

import psycopg
from psycopg.rows import dict_row


def connect():
    return psycopg.connect(os.environ["DATABASE_URL"], row_factory=dict_row)


def init():
    with connect() as conn:
        conn.execute((pathlib.Path(__file__).parent / "schema.sql").read_text())


if __name__ == "__main__":
    init()
