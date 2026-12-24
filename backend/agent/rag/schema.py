import os
import sys
from pathlib import Path

from dotenv import load_dotenv

BACKEND_ROOT = Path(__file__).resolve().parents[2]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from agent.constants import DOMAIN_EVENTS_CURSOR, EMBEDDING_DIMENSIONS

CONNECTION_STRING_VARIABLE = "vectorDBConnectionString"

# Every statement is safe to run again: existing objects and rows are kept.
SCHEMA_STATEMENTS = (
    "CREATE EXTENSION IF NOT EXISTS vector",
    f"""
    CREATE TABLE IF NOT EXISTS volunteer_embeddings (
        id           TEXT PRIMARY KEY,
        volunteer_id INTEGER NOT NULL,
        type         TEXT NOT NULL CHECK (type IN ('about_me', 'completed_task')),
        category     TEXT,
        content      TEXT NOT NULL,
        embedding    VECTOR({EMBEDDING_DIMENSIONS}) NOT NULL
    )
    """,
    """
    CREATE INDEX IF NOT EXISTS volunteer_embeddings_volunteer_id_idx
        ON volunteer_embeddings (volunteer_id)
    """,
    """
    CREATE TABLE IF NOT EXISTS index_cursor (
        name          TEXT PRIMARY KEY,
        last_event_id INTEGER NOT NULL DEFAULT 0
    )
    """,
)

SEED_CURSOR = """
    INSERT INTO index_cursor (name, last_event_id)
    VALUES (%s, 0)
    ON CONFLICT (name) DO NOTHING
"""


class VectorDatabaseNotConfigured(Exception):
    """The vector database connection string is missing."""


def connection_string() -> str:
    load_dotenv(BACKEND_ROOT / ".env")
    value = os.environ.get(CONNECTION_STRING_VARIABLE, "").strip().strip('"')
    if not value:
        raise VectorDatabaseNotConfigured(f"{CONNECTION_STRING_VARIABLE} is not set.")
    return value


def connect():
    import psycopg

    return psycopg.connect(connection_string())


def ensure_vector_schema(connection) -> None:
    """Creates the vector tables when they are missing. Does not commit."""
    with connection.cursor() as cursor:
        for statement in SCHEMA_STATEMENTS:
            cursor.execute(statement)
        cursor.execute(SEED_CURSOR, (DOMAIN_EVENTS_CURSOR,))


def main() -> None:
    with connect() as connection:
        ensure_vector_schema(connection)
    print("Vector database is ready.")


if __name__ == "__main__":
    main()
