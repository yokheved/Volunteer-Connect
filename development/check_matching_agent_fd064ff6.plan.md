---
name: Check matching agent
overview: Manually check the running matching agent with three requests from the seed client. The first and third check semantic retrieval in agent.log. The second checks the LLM request. No code changes.
todos:
  - id: enable-agent-log
    content: Set AGENT_LOGGING=true and restart the worker
    status: pending
  - id: check-semantic-shopping
    content: Run set 1 and compare semantic scores in agent.log
    status: pending
  - id: check-llm-shopping
    content: Run set 2 and confirm the LLM returns six of seven
    status: pending
  - id: check-semantic-transport
    content: Run set 3 and confirm Ben Levi matches without the word dialysis
    status: pending
isProject: false
---

# Check the matching agent

This is a manual check. Do not change code. The search screen still calls `GET /api/volunteers` and has no description, so these checks use `POST /api/matching`.

## Before the three searches

1. In `backend/.env`, set `AGENT_LOGGING=true`. Restart the worker after that, or it keeps the old setting.
2. From `backend`, with Ollama running, start the worker and leave it open:

```text
.\.venv\Scripts\python.exe agent\worker.py
```

3. Log in as the seed client `client-rivka@seed.volunteerconnect.test` (password `SeedDemo2026`) and keep the access token. She is in Jerusalem.
4. Send each body to `POST /api/matching` with `Authorization: Bearer <token>`. The response is `{ "id": ..., "status": "QUEUED" }`.
5. Poll `GET /api/matching/{id}` until `status` is `DONE` or `FAILED`. A local model can take a few minutes.
6. Read the new block for that id in `backend/logs/agent.log`.

Leave date, start time, and duration out of every body, so the log says `schedule skipped` and Google Maps is not called.

A semantic check is the log lines `semantic entries` and `averages`, not the final screen order. The LLM may reorder the people it returns. An LLM check is the `llm input` and `llm output` lines, plus a `DONE` result whose ids all came from that input. Do not require an explanation to match a fixed sentence.

## Set 1 — Semantic search

```json
{
  "category": "Shopping",
  "description": "צריך עזרה סבלנית לאישה מבוגרת בקניות בסופר. היא הולכת לאט.",
  "radius_km": 10
}
```

The hard-filter line should list Jerusalem Shopping volunteers: מרים שטרן, דוד פרץ, תמר אלון, שירה דהן, Nathan Weiss, and איתי שלום. Tel Aviv volunteers stay out.

In the semantic lines, מרים שטרן should have close entries, including her About Me and her completed supermarket tasks. Nathan Weiss should also have a close shopping entry. דוד פרץ can pass the category filter, but his texts are about driving, so his average should be lower than Miriam's.

## Set 2 — LLM request

```json
{
  "category": "Shopping",
  "description": "צריך עזרה בקניות השבוע, בכל יום שנוח לכם.",
  "radius_km": 100
}
```

Radius 100 also lets in the Tel Aviv Shopping volunteers, so more than seven candidates can pass. The `llm input` line should name seven volunteer ids, each with up to three entry ids. The `llm output` line should name six of those ids, with no duplicate, and a short explanation for each. `GET /api/matching/{id}` should be `DONE` and return those six, best score first.

## Set 3 — Semantic search with different words

```json
{
  "category": "Transportation",
  "description": "צריך הסעה לטיפול בבית חולים, כולל מקום לכיסא גלגלים.",
  "radius_km": 10
}
```

The description does not say dialysis. In the semantic lines, Ben Levi should still have close entries, because his About Me and completed tasks are about hospital rides and a wheelchair. The explanation may mention driving to treatment. It must not quote another client's stored task text, a name, or an address.
