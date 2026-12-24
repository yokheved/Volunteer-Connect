---
name: Matching agent (stage 4)
overview: Matching requests with their own id (POST/GET /api/matching, CQRS and domain events) and the agent process in backend/agent - the hard rules through the search_volunteers MCP tool, three semantic rounds over the vector database sorted by average score, the Google Maps check through check_volunteer_schedule down the list until seven pass, and a Deep Agent (Ollama by default) that ranks them and returns six with explanations, checked by code before it is stored.
todos:
  - id: app
    content: MatchingRequest model, repository, CreateMatchingRequest, Claim/Complete/Fail commands with events, GetMatchingRequest, /api/matching routes
    status: completed
  - id: vector-search
    content: VectorStore.search and VectorStore.scores_for
    status: completed
  - id: mcp-client
    content: agent/mcp_client.py - the two tools called through the MCP server over stdio
    status: completed
  - id: pipeline
    content: agent/matching/pipeline.py - steps 1-5
    status: completed
  - id: ranker
    content: agent/matching/ranker.py - Deep Agent, prompt, Tavily tools, answer validation
    status: completed
  - id: worker
    content: agent/worker.py - indexing and matching loop, errors without secrets
    status: completed
  - id: tests
    content: tests for the API, pipeline, ranker and worker with fakes
    status: completed
  - id: live
    content: End-to-end run on Somee and Supabase after the Somee database is restored
    status: pending
isProject: false
---

# Matching agent (stage 4)

## Context
Stage 4 of `matching_agent_roadmap_c4e81a5f.plan.md`. Stage 3 (RAG and demo data) is done. Stage 2 (`timeslot` and About Me required) is not done yet; until it is, the agent sends `start_time` to `search_volunteers`, and `check_volunteer_schedule` rejects a partial window or an overlapping task before it calls Google, so results are still correct.

## App side (CQRS + Event Sourcing)
- `app/models/matching_request.py`: `MatchingRequest`, statuses `QUEUED`, `PROCESSING`, `DONE`, `FAILED`.
- `app/persistence/matching_repository.py`: `add`, `get_by_id`, `oldest_with_status`, conditional `transition_status`.
- `app/commands/create_matching_request.py` → `POST /api/matching` (CLIENT, client id from the JWT) → `MatchingRequested`.
- `app/commands/matching_status.py`: `ClaimNextMatchingRequest` (`MatchingStarted`), `CompleteMatchingRequest` (`MatchingCompleted`), `FailMatchingRequest` (`MatchingFailed`).
- `app/queries/get_matching_request.py` → `GET /api/matching/{id}`, owner only.
- The client id the agent sends to the MCP tools is the one stored by the authenticated POST.

## Agent (`backend/agent/`)
- `constants.py`: all limits as named constants (`SEMANTIC_ROUNDS`, `VECTORS_PER_ROUND`, `LLM_CANDIDATES`, `MAX_RESULTS`, `MAX_LLM_EXCLUSIONS`, `EVIDENCE_PER_VOLUNTEER`, `NO_VECTORS_AVERAGE`, `WORKER_POLL_SECONDS`, `DEFAULT_AGENT_LLM_MODEL`).
- `rag/vector_store.py`: `search` and `scores_for` with cosine similarity.
- `mcp_client.py`: starts `mcp_server.py` over stdio and calls the two tools.
- `matching/pipeline.py`: search → 3 semantic rounds with exclusion → sort by average → Google check down the list until 7 pass (volunteers with no found entry only when needed) → evidence per volunteer.
- `matching/ranker.py`: `create_deep_agent` with `init_chat_model(AGENT_LLM_MODEL)`, Tavily MCP tools when `TAVILY_API_KEY` is set, `response_format=RankingAnswer`; `validate_ranking` enforces ids, no duplicates, 6 of 7 or all of fewer.
- `worker.py`: every round indexes new events, claims a request, runs pipeline and ranker, stores the result or a failure with secrets hidden.

## Verification
- Tests with fakes: `test_matching_api.py`, `test_matching_pipeline.py`, `test_matching_ranker.py`, `test_agent_worker.py`.
- Live LLM check: the ranker with `qwen2.5:7b` on Ollama ranked two sample volunteers correctly, with Hebrew explanations, in about 4.5 minutes on CPU.
- Pending: after Somee is restored, `seed_demo.py`, then `worker.py`, then `POST /api/matching` as a seed client and `GET` until `DONE`.
