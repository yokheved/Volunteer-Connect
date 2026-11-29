---
name: Client dashboard
overview: A client sees the next volunteering activity, pending, approved and completed requests, and a 14-day schedule. One resource endpoint, GET /api/clients/me/requests (the client's requests with filters), the mirror of GET /api/volunteers/me/requests. No new table.
todos:
  - id: repo
    content: RequestRepository.list_for_client (status, from, to)
    status: completed
  - id: query
    content: Shared filter parsing + ListClientRequests (runs CloseEndedRequests first)
    status: completed
  - id: route
    content: clients blueprint with GET /api/clients/me/requests
    status: completed
  - id: tests
    content: backend/tests/test_client_me.py
    status: completed
  - id: ui
    content: ClientDashboardPage, clientService.listMyClientRequests, dashboard buttons by role, clientDashboard view
    status: completed
  - id: docs
    content: api.md, features.md, testing.md
    status: completed
isProject: false
---

# Client Dashboard

## Context

The volunteer dashboard is done (commit `8a64c4d`, branch `dashboards`). This slice adds **Client Dashboard** from [docs/features.md](docs/features.md) on the same branch: upcoming activity, pending requests, approved requests, completed activities and a schedule. As before, "Dashboard" is only the screen name; the API is resource-based. Volunteer profile page and AI matching stay later.

When approved, this plan is also saved as `development/feature planes/client_dashboard_<id>.plan.md`, like the earlier plans.

## Data: no new table

Everything comes from `volunteer_requests` and the volunteer's name in `users`.

## API: `GET /api/clients/me/requests?status=&from=&to=`

The mirror of `GET /api/volunteers/me/requests`:

- The caller must have the CLIENT role, otherwise `403`. Unknown user `404`. No token `401`.
- Client id from the JWT (`/me`), so a client cannot read another client's requests.
- First runs `CloseEndedRequests(...).execute(user_id)` ([close_ended_requests.py](backend/app/commands/close_ended_requests.py)).
- Returns only requests where the caller is the **client**. A user with both roles does not get requests sent to them as a volunteer.
- Same filters and validation as the volunteer endpoint: `status` (any case), `from` / `to` (`YYYY-MM-DD`, inclusive, `from <= to`); bad values `400`.
- Sorted by `date`, `start_time`, `id`. Items are `public_request(...)` plus `volunteer_name`. No email or phone.

No separate client "data" endpoint is needed: the client has no goal or hours, and name / address are already in `GET /api/users/me`.

## Reuse instead of copy

- Move the filter parsing in [list_volunteer_requests.py](backend/app/queries/list_volunteer_requests.py) (`status`, `_parse_day`, `from > to`) into one function `parse_request_filters(filters) -> (status, from_day, to_day)` in a new module [backend/app/queries/request_filters.py](backend/app/queries/request_filters.py). `ListVolunteerRequests` and the new `ListClientRequests` both call it, so the rules stay identical.
- Name cache: the same small `name_of` pattern as `ListMyRequests`.

## Screen: "Client dashboard"

- **How to open it:** on the profile page,
  - a client-only user sees **Dashboard** (client dashboard),
  - a volunteer-only user sees **Dashboard** (volunteer dashboard, as today),
  - a user with both roles sees **Volunteer dashboard** and **Client dashboard**.
  New `view === "clientDashboard"` in [App.jsx](frontend/src/App.jsx), same pattern as `dashboard`.
- **Calls on load (in parallel):**
  - `?status=PENDING` - pending.
  - `?status=APPROVED&from=<today>` - approved and upcoming. The page drops items whose end time already passed today (in progress stays), takes the first as Next activity, and groups the next 14 days into the schedule.
  - `?status=COMPLETED` - completed, shown newest first, the 10 most recent with the total count in the heading.

```text
Client dashboard                              [Back to profile]

Next activity
Avi Levi · Shopping · 18/11/2026 10:00 · 2h · Herzl 5, Tel Aviv

Pending requests (1)
To: Dana Cohen · Tutoring · 20/11/2026 16:00 · 1h · Pending

Approved requests (2)
To: Avi Levi · Shopping · 18/11/2026 10:00 · 2h · Approved
...

Schedule – next 14 days
Wed 18/11   10:00–12:00  Shopping · Avi Levi

Completed activities (5)
To: Avi Levi · Shopping · 02/11/2026 10:00 · 2h · Completed
```

- No action buttons: the client only watches statuses (approval is the volunteer's). Status badges reuse the `.status-*` classes in [index.css](frontend/src/index.css).
- A `401` calls `onLoggedOut`.
- **Shared helpers:** the date helpers now in [VolunteerDashboardPage.jsx](frontend/src/pages/VolunteerDashboardPage.jsx) (`formatDate`, `toIsoDate`, `activityEnd`, `formatTime`, `dayTitle`, `groupByDate`) and the schedule markup move to [frontend/src/utils/requestTime.js](frontend/src/utils/requestTime.js) and a small `Schedule` component in [frontend/src/components/Schedule.jsx](frontend/src/components/Schedule.jsx). Both dashboards use them.

## Files

### Create

- [backend/app/queries/request_filters.py](backend/app/queries/request_filters.py): `parse_request_filters`.
- [backend/app/queries/list_client_requests.py](backend/app/queries/list_client_requests.py): `ListClientRequests`.
- [backend/app/routes/clients.py](backend/app/routes/clients.py): `clients_bp` (`/api/clients`), thin `GET /me/requests`.
- [backend/tests/test_client_me.py](backend/tests/test_client_me.py): reuses helpers from [test_request_status.py](backend/tests/test_request_status.py) the same way as `test_volunteer_me.py`.
- [frontend/src/pages/ClientDashboardPage.jsx](frontend/src/pages/ClientDashboardPage.jsx), [frontend/src/utils/requestTime.js](frontend/src/utils/requestTime.js), [frontend/src/components/Schedule.jsx](frontend/src/components/Schedule.jsx).

### Modify

- [backend/app/persistence/request_repository.py](backend/app/persistence/request_repository.py): `list_for_client(client_id, status=None, from_day=None, to_day=None)`, the mirror of `list_for_volunteer`.
- [backend/app/queries/list_volunteer_requests.py](backend/app/queries/list_volunteer_requests.py): use `parse_request_filters`.
- [backend/app/queries/__init__.py](backend/app/queries/__init__.py): export `ListClientRequests`.
- [backend/app/__init__.py](backend/app/__init__.py): register `clients_bp`.
- [frontend/src/services/clientService.js](frontend/src/services/clientService.js): add `listMyClientRequests(filters)`, next to `createVolunteerRequest` and `searchVolunteers`.
- [frontend/src/pages/VolunteerDashboardPage.jsx](frontend/src/pages/VolunteerDashboardPage.jsx): import the shared helpers and `Schedule`.
- [frontend/src/App.jsx](frontend/src/App.jsx) and [ProfilePage.jsx](frontend/src/pages/ProfilePage.jsx): `clientDashboard` view and the role-based buttons.
- Docs: [docs/api.md](docs/api.md) (replace `GET /api/dashboard/client` with the new endpoint, CQRS mapping), [docs/features.md](docs/features.md) (client dashboard rules), [docs/testing.md](docs/testing.md).

Not in scope: cancelling a request, volunteer profile page, AI matching.

## Verification

### Backend tests

Run `pytest` in `backend/` (all existing tests must still pass, including `test_volunteer_me.py` after the filter refactor). New cases:

- Permissions: volunteer-only `403`, no token `401`.
- Only requests where the caller is the client; a user with both roles does not see requests sent to them; another client's requests are not included.
- `volunteer_name` is set; no email or phone.
- `status`, `from`, `to` filter correctly; bad values `400`.
- An `APPROVED` request whose end passed is returned as `COMPLETED`; an expired `PENDING` as `REJECTED`.
- Sorted by date and start time.

### Frontend

- `npx oxlint src` and `npx vite build` in `frontend/`.
- Browser: as a client create a request → it is under Pending; the volunteer approves it → Next activity, Approved and Schedule show it; set it to a past date in the database and reload → it moves to Completed. A user with both roles sees both dashboard buttons.
