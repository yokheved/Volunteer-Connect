import pytest

from agent.constants import DOMAIN_EVENTS_CURSOR, EMBEDDING_DIMENSIONS
from agent.rag import schema


class FakeCursor:
    def __init__(self, executed):
        self.executed = executed

    def execute(self, statement, params=None):
        self.executed.append((" ".join(statement.split()), params))

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


class FakeConnection:
    def __init__(self):
        self.executed = []

    def cursor(self):
        return FakeCursor(self.executed)


def test_every_statement_keeps_existing_objects():
    connection = FakeConnection()
    schema.ensure_vector_schema(connection)

    statements = [statement.upper() for statement, _ in connection.executed]
    creates = [statement for statement in statements if statement.startswith("CREATE")]
    inserts = [statement for statement in statements if statement.startswith("INSERT")]
    assert len(creates) == len(schema.SCHEMA_STATEMENTS)
    assert all("IF NOT EXISTS" in statement for statement in creates)
    assert inserts and all("ON CONFLICT (NAME) DO NOTHING" in statement for statement in inserts)


def test_extension_is_created_before_the_tables():
    connection = FakeConnection()
    schema.ensure_vector_schema(connection)

    first, _ = connection.executed[0]
    assert first == "CREATE EXTENSION IF NOT EXISTS vector"


def test_embedding_column_uses_the_model_dimensions():
    connection = FakeConnection()
    schema.ensure_vector_schema(connection)

    table = next(
        statement
        for statement, _ in connection.executed
        if "TABLE IF NOT EXISTS volunteer_embeddings" in statement
    )
    assert f"VECTOR({EMBEDDING_DIMENSIONS})" in table


def test_cursor_row_is_seeded_with_its_name():
    connection = FakeConnection()
    schema.ensure_vector_schema(connection)

    _, params = connection.executed[-1]
    assert params == (DOMAIN_EVENTS_CURSOR,)


def test_missing_connection_string_is_reported(monkeypatch):
    monkeypatch.setattr(schema, "load_dotenv", lambda *args, **kwargs: None)
    monkeypatch.delenv(schema.CONNECTION_STRING_VARIABLE, raising=False)

    with pytest.raises(schema.VectorDatabaseNotConfigured):
        schema.connection_string()
