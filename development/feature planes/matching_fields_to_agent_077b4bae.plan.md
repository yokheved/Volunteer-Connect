---
name: Matching fields to agent
overview: Keep radius and the current Search page behavior. Add description and duration so every documented matching field can be sent to the agent, then poll and show the documented matching results.
todos:
  - id: search-fields
    content: Add always-required description and duration to SearchPage and import createSearchRequest
    status: completed
  - id: matching-api-helpers
    content: Fix the Vite flag and add POST/GET matching helpers
    status: completed
  - id: matching-results-ui
    content: Poll matching results and show three plus Show More
    status: completed
  - id: docs-env-example
    content: Document VITE_AGENT_SEARCH and the Search page matching fields
    status: completed
  - id: verify-search-flows
    content: Verify structured search and agent search in the browser
    status: completed
isProject: false
---

# Send every matching field to the agent

Keep the radius filter. Keep the current Search page fields and the structured `GET /api/volunteers` search. Add the missing matching fields so the agent can receive everything the matching docs already define.

## What already matches the docs

`POST /api/matching` already stores and the agent already uses:

- `category`
- `description`
- `date`, `start_time`, `duration` together
- `radius_km`

No schema change. No radius removal. `GET /api/volunteers`, `search_volunteers`, and `check_volunteer_schedule` stay as they are.

## Search page

Update [`frontend/src/pages/SearchPage.jsx`](frontend/src/pages/SearchPage.jsx):

- Import `createSearchRequest`. The page already calls it, and that missing import currently breaks Search.
- Keep category, date, start time, location, and radius.
- Add description and duration on the Search page. Both are required whether `VITE_AGENT_SEARCH` is on or off.
- Duration is in hours. Date, start time, and duration are sent together, matching `POST /api/matching`.
- Keep sending `latitude` and `longitude` only on the structured search. Matching uses the client's saved coordinates and rejects those extra fields.

## API helpers

Update [`frontend/src/services/clientService.js`](frontend/src/services/clientService.js):

- Read the Vite flag with `import.meta.env.VITE_AGENT_SEARCH`, not `process.env.AGENT_SEARCH`. [`frontend/.env`](frontend/.env) already has `VITE_AGENT_SEARCH=true`.
- Keep `searchVolunteers` for the structured search.
- Keep `POST /api/matching` for the agent search.
- Add a frontend helper for the existing backend route `GET /api/matching/{id}`. `POST /api/matching` only returns `{ id, status: "QUEUED" }`. The agent works afterward. The page then repeatedly calls `GET /api/matching/{id}` until `status` is `DONE` or `FAILED`, and reads `result` from that response. This does not add a new backend endpoint.

When the flag is off, Search stays the current structured search. Description and duration are still required on the form.

When the flag is on, Search posts the documented matching body: `category`, `description`, `date`, `start_time`, `duration`, and optional `radius_km`. Then it polls until `DONE` or `FAILED`.

## Results

Matching `DONE` returns at most six items with `volunteer_id`, `score`, and `explanation`. The page will load each public profile with the existing `getVolunteer` helper, show the first three, and show **Show More** only when more than three were returned. Request and View profile stay available after a volunteer is selected.

## Docs and env example

Add `VITE_AGENT_SEARCH` to [`frontend/.env.example`](frontend/.env.example). Update the matching UI notes only where the Search page behavior changes. Do not rewrite unrelated docs.

## Check

- Structured search still works with `VITE_AGENT_SEARCH` off. Description and duration are required on that form too.
- With the flag on, a client can send category, description, date, start time, duration, and radius, and the matching request stores those fields.
- The page waits for the agent and shows score and explanation.
- Radius remains on the form and in the matching request.
