---
name: Seed demo data into the DB and the RAG
overview: A script that adds demo clients, volunteers (About Me, categories, availability) and completed tasks to the Somee DB through the existing commands, so every change records its domain event, and then indexes the new events into the Supabase vector database with bge-m3. Builds the stage 3 RAG pieces it needs - the Ollama client, the vector store and the event-driven indexer. Add only; a second run skips existing seed users.
todos:
  - id: event-repo
    content: EventRepository.list_after(event_id, limit)
    status: completed
  - id: rag
    content: agent/ollama_client.py, agent/rag/vector_store.py, agent/rag/indexer.py
    status: completed
  - id: seed
    content: agent/scripts/seed_data.py and agent/scripts/seed_demo.py
    status: completed
  - id: tests
    content: tests/test_rag_indexer.py and tests/test_seed_demo.py (fake embedder and store, SQLite)
    status: completed
  - id: env
    content: OLLAMA_URL and AGENT_LLM_MODEL in backend/.env.example
    status: completed
isProject: false
---

# Seed demo data into the DB and the RAG

## Context
To start checking the agent, demo data is needed: volunteers with About Me, categories, availability and completed tasks, plus clients. The data must also reach the vector database. This is part of stage 3 (RAG) of `matching_agent_roadmap_c4e81a5f.plan.md`, on branch `agent-rag`.

Decisions:
- Data goes into the Somee DB the site uses. **Add only**, no delete option. Seed users have emails ending in `@seed.volunteerconnect.test`; a second run skips users that already exist.
- Texts are mostly Hebrew with some English, to check that bge-m3 matches across languages.
- The RAG gets the data the same way the worker will: indexing from domain events (requirement 8, Event Sourcing).

## What the seed writes
`backend/agent/scripts/seed_data.py` (data only):
- 5 clients, 30 volunteers, with categories from `ALLOWED_CATEGORIES`, weekly availability and a distinct About Me. Several volunteers overlap in topic so ranking is meaningful.
- Completed tasks spread over the volunteers: some have many relevant tasks, some are new with none.
- Locations: the two real Google Place IDs also used in `tests/place_data.py` (Jerusalem, Tel Aviv), with coordinates spread a few km around each city. Users in a city share its Place ID, so Google travel checks still work.
- One shared demo password, printed at the end.

## How it is written
`backend/agent/scripts/seed_demo.py`:
1. `create_app()` app context.
2. Users through the existing commands, so every change records its event: `RegisterUser`, `UpdateUserProfile` (About Me), `UpdateVolunteerCategories`, `UpdateVolunteerAvailability`.
3. Completed tasks: the app cannot create and approve a past request, so the seed inserts each historical `VolunteerRequest` with status `COMPLETED` and records the events the app would have recorded: `VolunteerRequestCreated`, `VolunteerRequestApproved` (by the volunteer) and `VolunteerRequestCompleted` (`SYSTEM`), using `status_event` from `app/commands/close_ended_requests.py`.
4. `ensure_vector_schema()`, then `index_new_events()`, then the counts are printed.

## RAG pieces
- `agent/ollama_client.py`: `embed(texts)` → `{OLLAMA_URL}/api/embed` with `EMBEDDING_MODEL`, batch input, stdlib `urllib`. Checks the vector length is `EMBEDDING_DIMENSIONS`.
- `agent/rag/vector_store.py`: `VectorStore` over a psycopg connection - `upsert`, `delete`, `get_cursor`, `set_cursor`, `commit`, `rollback`.
- `agent/rag/indexer.py`: `index_new_events(store, embed)` reads events after the cursor in batches (`EventRepository.list_after`):
  - `UserRegistered` / `UserProfileUpdated` → the user's current state: a volunteer with About Me → upsert `vol-{id}-about`; otherwise delete it.
  - `VolunteerRequestCompleted` → upsert `vol-{volunteer_id}-task-{request_id}` with `"{category}: {description}"`.
  - Each batch: embed, write, move the cursor, commit. On error: rollback, the cursor stays, the next run retries.
- The indexer starts from event 0, so it also indexes the real volunteers already in Somee.

## Verification
1. `pytest -q` in `backend`.
2. Docker Ollama up with `bge-m3`; Supabase password with letters and digits only, `.env` updated.
3. `.\.venv\Scripts\python.exe agent\scripts\seed_demo.py` prints the counts.
4. Supabase: one `about_me` row per volunteer and one `completed_task` row per completed task; `index_cursor.last_event_id` is the last event id.
5. A second run: 0 users created, 0 entries indexed.
