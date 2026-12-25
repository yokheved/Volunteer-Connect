---
name: Agent log and checks
overview: Add optional agent logging to backend/logs/agent.log. The matching worker, pipeline, and ranker already exist, so this can be implemented now. Matching results, the database, and the search screen stay unchanged.
todos:
  - id: agent-log-module
    content: Add agent_log.py and the AGENT_LOGGING switch
    status: completed
  - id: agent-log-calls
    content: Log each matching step from the worker, pipeline, and ranker
    status: completed
  - id: agent-log-tests
    content: Test that logging on writes the steps and logging off writes nothing
    status: completed
  - id: agent-log-docs
    content: Document AGENT_LOGGING and agent.log
    status: completed
isProject: false
---

# Agent logger

This plan can be implemented now. [backend/agent/worker.py](backend/agent/worker.py) already claims a matching request, [backend/agent/matching/pipeline.py](backend/agent/matching/pipeline.py) runs the hard filter, the semantic rounds, and the schedule check, and [backend/agent/matching/ranker.py](backend/agent/matching/ranker.py) calls the LLM. The logger only records those steps. It does not need a change to the search screen.

This is not a command and not a query. It does not change matching results, the database schema, or domain events. A log write failure must not fail the matching request.

## What to log

Write to `backend/logs/agent.log`, one short block per matching request:

- Received: matching request id, client id, category, description, date, start time, duration, and radius.
- Claimed: the request id and status `PROCESSING`.
- Hard filter: candidate count and volunteer ids returned by `search_volunteers`.
- Semantic rounds: each found entry id, volunteer id, and score. Then each candidate id with the average score used for sorting.
- Schedule: `skipped` when the request has no date. Otherwise each checked volunteer id and whether that volunteer passed.
- LLM input: the volunteer ids sent, and for each one the best entry ids with their scores.
- LLM output: the returned volunteer ids, scores, and explanations.
- Finished: `DONE` with the returned ids, or `FAILED` with the error text after secrets are hidden.

Do not log embeddings, the full retrieved texts, passwords, tokens, connection strings, API keys, email, phone, street, Place ID, or coordinates.

The worker today writes only start, stop, indexing warnings, and failures, and only to the console. Those console lines can stay. The new file is the record of one matching request.

## Switch

Add `AGENT_LOGGING` to [backend/.env.example](backend/.env.example). Logging is on only when the value is `true`, `1`, or `yes`. Any other value, or a missing value, writes nothing. The real `.env` is edited only if you want logging on for a local run. It is not committed.

Read the switch in the agent process. Use the same rotating-file style as [backend/app/logging_config.py](backend/app/logging_config.py): `backend/logs/agent.log`, rotate at 1 MB, keep 5 backups. Flask request logs stay in `access.log`.

## Files

- Create [backend/agent/agent_log.py](backend/agent/agent_log.py) for the on/off check and the log lines.
- Call it from [backend/agent/worker.py](backend/agent/worker.py) when a request is claimed, finished, or failed.
- Call it from [backend/agent/matching/pipeline.py](backend/agent/matching/pipeline.py) after the hard filter, after the semantic rounds, and after the schedule step.
- Call it from [backend/agent/matching/ranker.py](backend/agent/matching/ranker.py) with the ids sent to the LLM and the checked answer.
- Update [backend/.env.example](backend/.env.example), [README.md](README.md), and the Logging section of [docs/architecture.md](docs/architecture.md).
- Add [backend/tests/test_agent_log.py](backend/tests/test_agent_log.py). Reuse the fakes in [backend/tests/test_agent_worker.py](backend/tests/test_agent_worker.py). With logging on, one matching run writes the received description, the candidate ids, the semantic scores, the LLM ids, and `DONE`. With logging off, `agent.log` is not written. A secret value from the environment does not appear in the file.

## Verify

Run the new tests and [backend/tests/test_agent_worker.py](backend/tests/test_agent_worker.py). Matching results stay the same. The three manual matching checks are a later step, after this logger exists.
