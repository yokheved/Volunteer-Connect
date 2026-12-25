---
name: Search volunteers MCP
overview: Add search_volunteers to the existing MCP server by calling the current SearchVolunteers query. No new search rules, no database writes, and no Google call.
todos:
  - id: register-search-tool
    content: Register search_volunteers on the existing MCP server and call SearchVolunteers
    status: pending
  - id: search-mcp-tests
    content: Test unfiltered search, client exclusion, missing client, non-client rejection, empty results, sensitive fields, category pass-through, stored-coordinate radius, missing coordinates, invalid radius, and validation errors
    status: pending
  - id: search-mcp-docs
    content: Document the search_volunteers arguments and that the MCP server stays closed until authenticated-client binding
    status: pending
isProject: false
---

# search_volunteers MCP tool

This is a **query**. It reads volunteers. It does not create a request, write a domain event, or change the database.

The rules already exist in [backend/app/queries/search_volunteers.py](backend/app/queries/search_volunteers.py) and are exposed by `GET /api/volunteers`. The MCP tool calls `SearchVolunteers.execute` and does not copy that logic. The HTTP route stays as it is.

## Tool arguments

`client_id` is a normal argument, like the schedule tool. There is no shared client-id setting.

Checking that the user exists and has the CLIENT role is not enough to prove the caller is that client. When the Deep Agent is implemented, the backend must bind the tool call to the authenticated client and pass that client's id. This tool does not add that binding yet. Until then, the MCP server must not be exposed to unauthorized callers.

Optional filters, omitted when empty, combined with AND:

- `category`: one of the eight saved category names
- `date` (`YYYY-MM-DD`) and `start_time` (`HH:MM`), sent together or not at all. This only checks the volunteer's declared weekly window. Approved tasks, the timeslot length, and travel time stay in `check_volunteer_schedule`. This tool does not repeat that logic.
- `radius_km`: optional, allowed 1–100. When it is omitted, there is no geographic filter. When it is present, the tool loads the client's stored latitude and longitude and passes those coordinates with `radius_km` into `SearchVolunteers.execute`. The agent does not send coordinates. If the client has no stored coordinates, the tool returns an error and does not search. The tool does not call Google.

`GET /api/volunteers` still receives coordinates from the HTTP request. `SearchVolunteers` is not changed, so its current rules stay in place, including the default radius of 10 when that HTTP call sends coordinates without `radius_km`.

An empty search returns every volunteer except the client, even if that person is also a volunteer. Results stay ordered by name, then id. Each row is the public profile already returned by search: id, name, city and country, categories, about me, and availability. No email, phone, street, Place ID, or coordinates.

A missing user is not found. A user who is not a client is rejected. An unknown category, or a date without a start time, is a validation error from the existing query and is returned as a tool error. An empty list is a successful result.

## Files

Modify [backend/agent/mcp_server.py](backend/agent/mcp_server.py): register `search_volunteers` on the same server as `check_volunteer_schedule`. Open the existing app context, call the query, and turn an application error into a tool error. The wrapper reads the client's saved coordinates only when `radius_km` is sent.

Add [backend/tests/test_search_volunteers_mcp.py](backend/tests/test_search_volunteers_mcp.py). Existing search tests keep the category, time, and distance rules. These tests cover the MCP wrapper:

- The registered arguments are `client_id`, optional `category`, `date`, `start_time`, and `radius_km`. There is no request id and no latitude or longitude argument.
- A search with no filters returns the volunteers.
- A client who is also a volunteer is not in the results.
- A missing client is not found.
- An existing user who does not have the CLIENT role is rejected.
- Filters that match nobody return an empty list.
- Results do not include email, phone, street, Place ID, or coordinates.
- A valid category is passed through to `SearchVolunteers.execute`.
- `radius_km` uses the client's stored coordinates.
- `radius_km` with no stored client coordinates returns an error.
- `radius_km` outside 1–100 is rejected.
- A validation error from the query, such as a date without a start time, is propagated.
- The call does not add a domain event.

Update the `search_volunteers` paragraphs in [README.md](README.md), [docs/features.md](docs/features.md), [docs/architecture.md](docs/architecture.md), and [docs/testing.md](docs/testing.md) so they name these arguments, the stored-coordinate radius, the preliminary availability check, and the later authenticated-client binding.

Do not add `get_volunteer_details`, `get_volunteer_history`, the agent, or RAG.
