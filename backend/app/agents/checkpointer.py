"""Where paused graphs are kept: PostgreSQL, in their own schema, so a pause survives a restart.

The tables are created once at startup, never while a request is running: PostgreSQL builds their
indexes only after every open transaction has finished, so a request would wait for itself.
"""

from collections.abc import Iterator
from contextlib import contextmanager

import psycopg
from langgraph.checkpoint.postgres import PostgresSaver
from sqlalchemy import make_url

from app.core.config import get_settings

SCHEMA = "langgraph"


def _url(**query) -> str:
    url = make_url(get_settings().database_url).set(drivername="postgresql")
    return url.update_query_dict(query).render_as_string(hide_password=False)


def setup_checkpointer() -> None:
    """Creates the schema and tables if they are missing."""
    with psycopg.connect(_url(), autocommit=True) as connection:
        connection.execute(f"CREATE SCHEMA IF NOT EXISTS {SCHEMA}")
    with open_checkpointer() as saver:
        saver.setup()


@contextmanager
def open_checkpointer() -> Iterator[PostgresSaver]:
    with PostgresSaver.from_conn_string(_url(options=f"-csearch_path={SCHEMA}")) as saver:
        yield saver
