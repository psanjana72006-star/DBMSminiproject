from contextlib import contextmanager
from typing import Iterator

import psycopg2
from flask import current_app
from psycopg2.extras import RealDictCursor


@contextmanager
def get_db() -> Iterator[psycopg2.extensions.connection]:
    """Open one database transaction and always commit or roll it back."""
    database_url = current_app.config["DATABASE_URL"]
    if not database_url or database_url.startswith("postgresql://USER"):
        raise RuntimeError("Set DATABASE_URL in your .env file before using the database.")

    connection = psycopg2.connect(database_url, sslmode="require")
    try:
        yield connection
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def dict_cursor(connection: psycopg2.extensions.connection) -> RealDictCursor:
    return connection.cursor(cursor_factory=RealDictCursor)
