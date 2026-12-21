EMBEDDING_MODEL = "bge-m3"
EMBEDDING_DIMENSIONS = 1024

# Row in index_cursor that remembers the last indexed domain event.
DOMAIN_EVENTS_CURSOR = "domain_events"

# Domain events embedded and written to the vector database per round.
INDEX_BATCH_SIZE = 50

DEFAULT_OLLAMA_URL = "http://localhost:11434"
OLLAMA_TIMEOUT_SECONDS = 120

# Demo users created by agent/scripts/seed_demo.py.
SEED_EMAIL_DOMAIN = "seed.volunteerconnect.test"
