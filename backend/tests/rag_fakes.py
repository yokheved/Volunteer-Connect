from agent.constants import EMBEDDING_DIMENSIONS


class FakeStore:
    """In-memory stand-in for agent.rag.vector_store.VectorStore."""

    def __init__(self):
        self.entries: dict[str, dict] = {}
        self.cursors: dict[str, int] = {}
        self._pending_entries = None
        self._pending_cursors = None
        self.commits = 0
        self.rollbacks = 0

    def _begin(self):
        if self._pending_entries is None:
            self._pending_entries = dict(self.entries)
            self._pending_cursors = dict(self.cursors)

    def upsert(self, entries):
        self._begin()
        for entry in entries:
            self._pending_entries[entry["id"]] = dict(entry)

    def delete(self, entry_ids):
        self._begin()
        for entry_id in entry_ids:
            self._pending_entries.pop(entry_id, None)

    def get_cursor(self, name):
        return self.cursors.get(name, 0)

    def set_cursor(self, name, event_id):
        self._begin()
        self._pending_cursors[name] = event_id

    def commit(self):
        if self._pending_entries is not None:
            self.entries = self._pending_entries
            self.cursors = self._pending_cursors
        self._pending_entries = self._pending_cursors = None
        self.commits += 1

    def rollback(self):
        self._pending_entries = self._pending_cursors = None
        self.rollbacks += 1


def fake_embed(texts):
    return [[float(len(text))] * EMBEDDING_DIMENSIONS for text in texts]


def failing_embed(texts):
    raise RuntimeError("Ollama is down")
