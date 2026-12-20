---
name: Remaining system work
overview: "Work through the remaining Volunteer-Connect stages from the existing overview. Approving this plan starts only stage 0: drop the two unused MCP tools and record the RAG ranking rules in the docs. Each later stage gets its own branch and a detailed plan before coding."
todos:
  - id: stage-0-docs
    content: Drop the unused tools commit and document the two MCP tools plus the per-volunteer vector ranking
    status: pending
  - id: stage-1-infra
    content: Set up Supabase pgvector, Ollama, and the API key names
    status: pending
  - id: stage-2-rag
    content: Index one about vector and one vector per completed task, and score each volunteer separately
    status: pending
  - id: stage-3-agent
    content: Add the Deep Agent process that keeps the semantic order and returns at most six volunteers
    status: pending
  - id: stage-4-frontend
    content: Show the client three matches, then Show More, with score, explanation, and send request
    status: pending
  - id: stage-5-gaps
    content: Add the required table and check both dashboards against requirement 4.4
    status: pending
  - id: stage-6-design
    content: Apply one visual language, role-specific navigation, and empty, loading, and error states
    status: pending
  - id: stage-7-submit
    content: Add demo data, run the full stack, and update the README for the defense
    status: pending
isProject: false
---

# Remaining work

Source: [development/plans other/purrfect-painting-duckling.md](development/plans other/purrfect-painting-duckling.md).

A client (CLIENT) searches and supplies `client_id` and the request text. A volunteer (VOLUNTEER) owns the vectors; `volunteer_id` is that user's id. A user with both roles is a client while searching and a volunteer when a vector is stored for them.

Already built: registration, both roles, profile, categories, availability, structured search, volunteer profile page, request create/approve/reject/complete, both dashboards, CQRS, domain events, and two MCP tools (`search_volunteers`, `check_volunteer_schedule`). `get_volunteer_details` and `get_volunteer_history` will not be built. Profile text and completed-task history live in the vector store.

Approving this plan starts **stage 0 only**. Stages 1–7 stay in this order, and each of 2–7 gets a detailed plan and its own branch before implementation.

## Stage 0 — Close the `tools` branch

The branch is not on the remote. Remove the `get_volunteer_details` commit with `git reset --hard HEAD~1` only if `git log --oneline -3` still shows that commit as `8a57868` on top of `196363f` and nothing else needs to be kept from it.

Update [README.md](README.md), [docs/architecture.md](docs/architecture.md), [docs/features.md](docs/features.md), [docs/testing.md](docs/testing.md), [docs/requirements.md](docs/requirements.md), and [docs/data-model.md](docs/data-model.md):

- The custom MCP server has two tools.
- One About Me vector per volunteer, id `vol-{volunteer_id}-about`, replaced when that volunteer saves About Me.
- One vector per completed task, id `vol-{volunteer_id}-task-{task_id}`, added when that volunteer's task becomes `COMPLETED`. Tasks are not merged into one vector.
- Search scores each remaining candidate separately. The volunteer's score is the highest similarity among that volunteer's own items. One volunteer with many close vectors cannot take the whole list.
- Sort volunteers by that score, high to low. The agent keeps this order, returns at most six, and explains each one only from that volunteer's close texts.
- Explanations omit email, phone, street, Place ID, and coordinates.

One commit, no push. Done when the docs no longer name the two dropped tools, the vector rules above are written, and `pytest -q` in `backend` passes.

## Stage 1 — Accounts you create

Manual setup, before the RAG branch:

- Restore or create the Supabase project, enable `pgvector`, and create `volunteer_embeddings`. The current Supabase host does not resolve in DNS.
- Install Ollama. Recommended models: `bge-m3` for embeddings and Claude via API for the agent.
- Add `ANTHROPIC_API_KEY` and `TAVILY_API_KEY` to `.env.example` without real secrets.

## Stage 2 — RAG, branch `rag`

Add [backend/app/rag/embedder.py](backend/app/rag/embedder.py) and [backend/app/rag/vector_store.py](backend/app/rag/vector_store.py). Index after the profile or task commit; a failed index does not undo that save.

- About Me save replaces that volunteer's about item.
- A task moving to `COMPLETED` adds one task item. The text includes the category, as in `Shopping: ...`.
- `semantic_volunteer_search(request_text, candidate_ids)` embeds the client's text and scores each candidate id on its own. It returns, per volunteer, the max score and only that volunteer's close item texts.
- `reindex_all` rebuilds one about item per volunteer and one item per completed task from the operational database.
- Tests use a fake embedder. No Ollama and no Supabase. Cover about replacement, adding a task, the max score, and a volunteer who owns the closest vectors while another candidate still remains in the ranking.

## Stage 3 — Agent, branch `agent`

A separate process in [backend/agent/](backend/agent/) using `deepagents`. It connects to the `volunteer-connect` MCP server and to Tavily. It does not call Google itself and does not load volunteer profile or history tables.

Order inside the prompt:

1. `search_volunteers` for the authenticated client.
2. `check_volunteer_schedule` only when the client supplied a date and start time.
3. `semantic_volunteer_search` on the remaining volunteer ids.
4. Keep the semantic order. Return at most six volunteers and a short explanation from the close texts. Do not rank again.

Flask creates a matching-request row for the signed-in client. The agent reads that handoff row and writes the result. `client_id` is bound to the authenticated client before the tool runs; a CLIENT role check is not that binding. Endpoints create the matching request and read its result. Tests use a fake LLM.

## Stage 4 — Client search screen

On the client's search page: a loading state while the agent runs, then three volunteers and **Show More** for the rest, with the score and explanation on each. **Send request** creates the volunteering request only after the client chooses a result.

## Stage 5 — Requirement gaps

Add a real table for requirement 4.3, using `MyRequestsPage` or a dashboard list. Check the client dashboard and the volunteer dashboard separately against 4.4 (request status and counts).

## Stage 6 — Visual design

After stage 4, because the client search page changes there. One visual language for color, type, spacing, buttons, and cards. A stable header and navigation for the client, and a separate one for the volunteer. Loading, empty, and error states on every page. A mobile pass and basic accessibility.

## Stage 7 — Submission

Demo volunteers with About Me text and completed tasks, so each has a separate about item and separate task items. Run backend, frontend, Ollama, and the agent together. Document how to run every part in [README.md](README.md). Prepare the defense around CQRS, event sourcing, MCP, RAG, and the Deep Agent.
