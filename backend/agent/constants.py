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
# Ollama's context window for the ranking LLM. Its default (4096) is too small:
# seven candidates in Hebrew plus the Tavily results come close to it, and Ollama
# silently cuts the start of the prompt, where the rules are.
OLLAMA_CONTEXT_TOKENS = 8192
# Longest reply of the first ranking call, which may only ask for one web search
# (about 30 tokens). The local model otherwise repeats the same tool call until
# Ollama aborts with "token repeat limit reached".
SEARCH_CALL_MAX_TOKENS = 64
