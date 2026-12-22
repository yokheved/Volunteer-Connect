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


ENTRY_COLUMNS = "id, volunteer_id, type, category, content"


def vector_literal(vector: list[float]) -> str:
    return "[" + ",".join(repr(float(value)) for value in vector) + "]"


def _entry_row(row) -> dict:
    entry_id, volunteer_id, entry_type, category, content, score = row
    return {
        "id": entry_id,
        "volunteer_id": volunteer_id,
        "type": entry_type,
        "category": category,
        "content": content,
        "score": float(score),
    }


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

    def search(
        self,
        query_vector: list[float],
        volunteer_ids: list[int],
        exclude_ids: list[str],
        limit: int,
    ) -> list[dict]:
        """The entries of these volunteers closest to the query, best first."""
        if not volunteer_ids:
            return []
        with self.connection.cursor() as cursor:
            cursor.execute(
                f"""
                SELECT {ENTRY_COLUMNS}, 1 - (embedding <=> %s::vector) AS score
                FROM volunteer_embeddings
                WHERE volunteer_id = ANY(%s) AND NOT (id = ANY(%s))
                ORDER BY embedding <=> %s::vector
                LIMIT %s
                """,
                (
                    vector_literal(query_vector),
                    list(volunteer_ids),
                    list(exclude_ids),
                    vector_literal(query_vector),
                    limit,
                ),
            )
            return [_entry_row(row) for row in cursor.fetchall()]

    def scores_for(self, query_vector: list[float], volunteer_ids: list[int]) -> list[dict]:
        """Every entry of these volunteers with its similarity to the query."""
        if not volunteer_ids:
            return []
        with self.connection.cursor() as cursor:
            cursor.execute(
                f"""
                SELECT {ENTRY_COLUMNS}, 1 - (embedding <=> %s::vector) AS score
                FROM volunteer_embeddings
                WHERE volunteer_id = ANY(%s)
                ORDER BY volunteer_id, score DESC
                """,
                (vector_literal(query_vector), list(volunteer_ids)),
            )
            return [_entry_row(row) for row in cursor.fetchall()]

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
