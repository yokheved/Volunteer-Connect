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

# Matching
SEMANTIC_ROUNDS = 3              # rounds of semantic search
VECTORS_PER_ROUND = 20           # entries returned by each round
LLM_CANDIDATES = 7               # volunteers sent to the LLM
MAX_RESULTS = 6                  # volunteers returned to the client
MAX_LLM_EXCLUSIONS = 1           # volunteers the LLM may leave out
EVIDENCE_PER_VOLUNTEER = 3       # best entries shown to the LLM per volunteer
NO_VECTORS_AVERAGE = 0.0         # average for a volunteer with no found entry
WORKER_POLL_SECONDS = 5

DEFAULT_AGENT_LLM_MODEL = "ollama:qwen2.5:7b"
LLM_TIMEOUT_SECONDS = 600
