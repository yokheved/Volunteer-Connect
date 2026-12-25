---
name: Agent start script
overview: Add one Windows CMD script that starts Ollama and the matching worker, so those two steps do not have to be run separately. Flask and the frontend stay out.
todos:
  - id: write-run-agent-cmd
    content: Add run-agent.cmd that starts Ollama, ensures the two models, and runs the worker
    status: pending
  - id: document-run-agent
    content: Document the CMD start in the README agent section
    status: pending
  - id: verify-run-agent
    content: Run the script from CMD and confirm Ollama and the worker start
    status: pending
isProject: false
---

# Start the agent from CMD

Add a script that can be run from Command Prompt and that starts only Ollama and the agent worker. Do not start Flask or the React frontend. Do not run `seed_demo.py`; that stays a one-time step.

## Script

Create [`run-agent.cmd`](run-agent.cmd) in the project root so it can be started from the project folder:

```text
run-agent.cmd
```

The script should:

1. Resolve the project root from its own location, so Hebrew path segments and the current folder do not matter.
2. Fail with a short message if `backend\.venv\Scripts\python.exe` is missing.
3. From `backend\agent`, run `docker compose up -d` to start the `volunteer-connect-ollama` container.
4. Wait until `http://127.0.0.1:11434` answers, then make sure the two models are present: `bge-m3` and `qwen2.5:7b`. Pull a model only if `ollama list` inside the container does not already show it.
5. From `backend`, start the worker with the venv Python and keep that window open:

```text
.venv\Scripts\python.exe agent\worker.py
```

6. On Ctrl+C, stop the worker. Leave the Ollama container running, matching the current README (`docker compose up -d` once per session).

The worker already starts the MCP server itself. The script should not start `mcp_server.py` separately, and it should not read or print `.env` values.

## Docs

In the README section **Running the agent**, add the one-command start and keep the existing separate commands as the manual alternative. Note that the Flask backend must already be running if a matching request is going to be created.

## Check

Run `run-agent.cmd` from CMD. Confirm Ollama is up, the worker prints that it started, and no Flask or frontend process was launched by the script.
