from agent.rag.schema import connect

UPSERT_ENTRY = """
    INSERT INTO volunteer_embeddings (id, volunteer_id, type, category, content, embedding)
    VALUES (%s, %s, %s, %s, %s, %s::vector)
    ON CONFLICT (id) DO UPDATE SET
        volunteer_id = EXCLUDED.volunteer_id,
        type = EXCLUDED.type,
        category = EXCLUDED.category,
        content = EXCLUDED.content,
        embedding = EXCLUDED.embedding
"""


def vector_literal(vector: list[float]) -> str:
    return "[" + ",".join(repr(float(value)) for value in vector) + "]"


class VectorStore:
    """The volunteer entries and the index cursor in the vector database.

    Nothing is saved until commit().
    """

    def __init__(self, connection):
        self.connection = connection

    def upsert(self, entries: list[dict]) -> None:
        if not entries:
            return
        with self.connection.cursor() as cursor:
            cursor.executemany(
                UPSERT_ENTRY,
                [
                    (
                        entry["id"],
                        entry["volunteer_id"],
                        entry["type"],
                        entry.get("category"),
                        entry["content"],
                        vector_literal(entry["embedding"]),
                    )
                    for entry in entries
                ],
            )

    def delete(self, entry_ids: list[str]) -> None:
        if not entry_ids:
            return
        with self.connection.cursor() as cursor:
            cursor.execute(
                "DELETE FROM volunteer_embeddings WHERE id = ANY(%s)", (list(entry_ids),)
            )

    def get_cursor(self, name: str) -> int:
        with self.connection.cursor() as cursor:
            cursor.execute("SELECT last_event_id FROM index_cursor WHERE name = %s", (name,))
            row = cursor.fetchone()
        return row[0] if row else 0

    def set_cursor(self, name: str, event_id: int) -> None:
        with self.connection.cursor() as cursor:
            cursor.execute(
                "UPDATE index_cursor SET last_event_id = %s WHERE name = %s",
                (event_id, name),
            )

    def commit(self) -> None:
        self.connection.commit()

    def rollback(self) -> None:
        self.connection.rollback()


def open_store() -> VectorStore:
    return VectorStore(connect())
