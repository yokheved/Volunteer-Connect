---
name: Search MCP review
overview: Review of commit 196363f, which adds the search_volunteers MCP tool on the existing server. The wrapper calls SearchVolunteers, loads stored coordinates only when radius_km is sent, and matches the approved plan. No project files were changed by this review.
todos:
  - id: none-required
    content: No review fixes required unless you want the extra MCP pass-through tests
    status: pending
isProject: false
---

# search_volunteers MCP — Review

## Summary

- **Feature reviewed:** `search_volunteers` MCP tool ([search_volunteers_mcp_af43991c.plan.md](c:\Users\yokhe\.cursor\plans\search_volunteers_mcp_af43991c.plan.md)).
- **Scope:** There were no uncommitted changes. This review covers commit `196363f` (HEAD): [backend/agent/mcp_server.py](backend/agent/mcp_server.py), [backend/tests/test_search_volunteers_mcp.py](backend/tests/test_search_volunteers_mcp.py), [README.md](README.md), [docs/features.md](docs/features.md), [docs/architecture.md](docs/architecture.md), [docs/testing.md](docs/testing.md). Related existing code was read for context: [backend/app/queries/search_volunteers.py](backend/app/queries/search_volunteers.py), [backend/app/routes/volunteers.py](backend/app/routes/volunteers.py).
- **Overall assessment:** The tool is a thin wrapper around `SearchVolunteers.execute`. It does not copy search rules, does not write data or events, and does not call Google. Arguments, stored-coordinate radius, client exclusion, public result shape, and docs match the plan. `SearchVolunteers` and `GET /api/volunteers` were not changed in this commit.
- **Issues:** 0 critical, 0 high, 0 medium, 0 low.
- **Limitations:** Tests were not run in this review. The MCP Inspector was not used. The working tree is clean, so this is a commit review, not an uncommitted-diff review.

## Findings

No confirmed bugs, security holes, missing plan requirements, or architectural violations.

What matches the plan:

- Same MCP server as `check_volunteer_schedule`. Flask app context, `AppError` → `ToolError`, `db.session.remove()` in `finally`.
- Arguments are `client_id` plus optional `category`, `date`, `start_time`, and `radius_km`. No request id and no latitude/longitude argument.
- Empty filters are omitted. `date` and `start_time` are not re-validated in the wrapper; the existing query still requires them together and only checks the weekly window.
- When `radius_km` is omitted, no geographic filter is sent. When it is present, the wrapper loads the client’s stored coordinates and passes them with `radius_km` into `SearchVolunteers`. Missing coordinates return a tool error and do not call `execute`. Range `1`–`100` is enforced by the existing query.
- Results are the public volunteer profile (id, name, city and country, categories, about me, availability). Email, phone, street, Place ID, and coordinates are omitted.
- A client who is also a volunteer is excluded by the existing `candidate.id == user.id` skip in `SearchVolunteers`. A missing user is not found. A non-client is rejected. An empty list is success. No domain event is written.
- Docs name the arguments, stored-coordinate radius, weekly-window check, and the later authenticated-client binding. `get_volunteer_details`, `get_volunteer_history`, the agent, and RAG were not added.

```102:122:backend/agent/mcp_server.py
def search_volunteers(
    client_id: int,
    category: str | None = None,
    date: str | None = None,
    start_time: str | None = None,
    radius_km: float | None = None,
) -> VolunteerSearchResult:
    try:
        with _flask_app().app_context():
            try:
                result = SearchVolunteers().execute(
                    client_id,
                    _search_filters(
                        client_id, category, date, start_time, radius_km
                    ),
                )
            finally:
                db.session.remove()
    except AppError as error:
        raise ToolError(str(error)) from error
    return VolunteerSearchResult(**result)
```

## Missing Tests

The plan’s MCP wrapper cases are present in [backend/tests/test_search_volunteers_mcp.py](backend/tests/test_search_volunteers_mcp.py): registered arguments, unfiltered search, client-as-volunteer exclusion, missing client, non-client, empty results, sensitive fields, category pass-through, stored-coordinate radius, missing coordinates, radius outside 1–100, date without start time, and no domain event.

Useful extras, not required by the plan:

- Spy that `date` and `start_time` together are passed through to `SearchVolunteers.execute`.
- Unknown category returned as `ToolError`.
- `radius_km` of `1` and `100` accepted.

Existing [backend/tests/test_search_volunteers.py](backend/tests/test_search_volunteers.py) still covers category, time, and distance rules on the query.

## Final Recommendation

**Ready to commit.** The work is already on HEAD (`196363f`). No significant issues were found.

No project files were changed. Wait for approval before any follow-up edits.
