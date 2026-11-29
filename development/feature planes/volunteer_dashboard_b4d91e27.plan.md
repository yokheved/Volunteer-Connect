---
name: Volunteer dashboard
overview: A volunteer sees this month's goal, completed and remaining hours, a progress bar, the next activity, upcoming approved activities, pending requests (with Approve / Reject), and a 14-day schedule. Two resource endpoints, no screen-named API - GET /api/volunteers/me (volunteer data incl. monthly hours) and GET /api/volunteers/me/requests (the volunteer's requests with filters). No new table.
todos:
  - id: repo
    content: RequestRepository.list_for_volunteer (status, from, to) and completed_hours_between
    status: completed
  - id: queries
    content: GetVolunteer and ListVolunteerRequests queries (both run CloseEndedRequests first)
    status: completed
  - id: routes
    content: GET /api/volunteers/me and GET /api/volunteers/me/requests
    status: completed
  - id: tests
    content: backend/tests/test_volunteer_me.py
    status: completed
  - id: ui
    content: VolunteerDashboardPage, volunteerService.getMyVolunteer / listMyVolunteerRequests, Dashboard button and view
    status: completed
  - id: docs
    content: api.md, features.md, testing.md
    status: completed
isProject: false
---

# Volunteer Dashboard

## Context

Request approval and automatic close are done (commit `2e0bc2e`): requests now reach `APPROVED` and `COMPLETED`, and the volunteer already stores `monthly_hours_goal`. Nothing yet shows the volunteer how they are doing against that goal or what is coming up. This slice implements **Volunteer Dashboard** from [docs/features.md](docs/features.md). The client dashboard and AI matching stay later.

"Dashboard" is only the name of the screen. The API stays resource-based, so the same endpoints can serve other screens (and later the AI agent's `get_volunteer_history`).

When approved, this plan is also saved as `development/feature planes/volunteer_dashboard_<id>.plan.md`, like the earlier plans.

## Data: no new table

Everything comes from `users`, `volunteer_categories`, availability and `volunteer_requests`.

## API

Both endpoints use `/me`, the same as the existing `/me/categories` and `/me/availability`: the volunteer id comes from the JWT, so one volunteer cannot read another's data by changing an id in the URL.

Common rules for both:

- The caller must have the VOLUNTEER role, otherwise `403`. Unknown user `404`. No token `401`.
- First run `CloseEndedRequests(...).execute(user_id)` ([close_ended_requests.py](backend/app/commands/close_ended_requests.py)), the same as `ListMyRequests`, so finished activities are already `COMPLETED`.
- Clock and month: `request_time.now()` ([request_time.py](backend/app/services/request_time.py)), server local time.

### 1. `GET /api/volunteers/me?month=YYYY-MM` - volunteer data

`month` is optional; default is the current month. A bad format returns `400`.

```json
{
  "id": 7,
  "name": "Avi Levi",
  "about_me": "...",
  "categories": ["Shopping", "Tutoring"],
  "availability": [ { "day_of_week": "MONDAY", "start_time": "09:00", "end_time": "13:00" } ],
  "monthly_hours": {
    "month": "2026-11",
    "goal": 20,
    "completed": 12,
    "remaining": 8,
    "progress_percent": 60
  }
}
```

- `categories` and `availability`: reuse `CategoryRepository` and `AvailabilityRepository.list_for_volunteer` (the same data as `/me/categories` and `/me/availability`).
- `completed`: sum of `duration` of the caller's `COMPLETED` requests (as volunteer) whose `date` is in that month.
- `goal`: `user.monthly_hours_goal` or `null`.
- `remaining`: `max(goal - completed, 0)`; `null` without a goal.
- `progress_percent`: `min(round(completed / goal * 100), 100)`; `null` without a goal or with goal 0.
- No email, phone or address (they are in `GET /api/users/me`).

### 2. `GET /api/volunteers/me/requests?status=&from=&to=` - the volunteer's requests

- All requests where the caller is the **volunteer** (requests the caller sent as a client are not included; those stay in `GET /api/requests`).
- Optional filters: `status` (one of the four), `from` and `to` (`YYYY-MM-DD`, inclusive, on `date`). Bad values return `400`.
- Sorted by `date`, `start_time`, `id`. Items are `public_request(...)` ([create_volunteer_request.py](backend/app/commands/create_volunteer_request.py)) plus `client_name`. No email or phone.

## Screen: "Dashboard"

- **How to open it:** a **Dashboard** button on the profile page, shown only to volunteers, next to Search and My requests. New `view === "dashboard"` in [App.jsx](frontend/src/App.jsx), the same pattern as `requests`.
- **Calls on load (in parallel):**
  - `GET /api/volunteers/me` - goal, completed, remaining, progress.
  - `GET /api/volunteers/me/requests?status=PENDING` - pending.
  - `GET /api/volunteers/me/requests?status=APPROVED&from=<today>` - upcoming. The page drops items whose end time already passed today (in progress stays), takes the first as Next activity, and groups the next 14 days into the schedule.

```text
Dashboard – November 2026                    [Back to profile]

Monthly goal
12 / 20 hours   ████████████░░░░░░░░  60%   8 hours left
(no goal → "Set a monthly goal in your profile")

Next activity
Dana Cohen · Shopping · 18/11/2026 10:00 · 2h · Herzl 5, Tel Aviv

Pending requests (2)
Avi Levi · Tutoring · 20/11/2026 16:00 · 1h     [Approve] [Reject]

Schedule – next 14 days
Wed 18/11   10:00–12:00  Shopping · Dana Cohen
Fri 20/11   16:00–17:00  Tutoring · Avi Levi
```

- Approve / Reject reuse `approveRequest` / `rejectRequest` from [requestService.js](frontend/src/services/requestService.js). After an action the page reloads its data; a `409` shows the backend message. A `401` calls `onLoggedOut`.
- Progress bar: a plain `<progress>` element styled in [index.css](frontend/src/index.css).
- Date and time formatting follows [MyRequestsPage.jsx](frontend/src/pages/MyRequestsPage.jsx).

## Files

### Create

- [backend/app/queries/get_volunteer.py](backend/app/queries/get_volunteer.py): `GetVolunteer` (profile fields, categories, availability, `monthly_hours`).
- [backend/app/queries/list_volunteer_requests.py](backend/app/queries/list_volunteer_requests.py): `ListVolunteerRequests`, built like `ListMyRequests` ([list_my_requests.py](backend/app/queries/list_my_requests.py)), including its name cache.
- [backend/tests/test_volunteer_me.py](backend/tests/test_volunteer_me.py): reuses the seeding helpers from [test_request_status.py](backend/tests/test_request_status.py).
- [frontend/src/pages/VolunteerDashboardPage.jsx](frontend/src/pages/VolunteerDashboardPage.jsx).

### Modify

- [backend/app/persistence/request_repository.py](backend/app/persistence/request_repository.py):
  - `list_for_volunteer(volunteer_id, status=None, from_day=None, to_day=None)`, sorted by date, start_time, id.
  - `completed_hours_between(volunteer_id, first_day, last_day) -> int` (`SUM(duration)` with `COALESCE` to 0).
- [backend/app/routes/volunteers.py](backend/app/routes/volunteers.py): thin `GET /me` and `GET /me/requests`.
- [backend/app/queries/__init__.py](backend/app/queries/__init__.py): export both queries.
- [frontend/src/services/volunteerService.js](frontend/src/services/volunteerService.js): `getMyVolunteer(month)` and `listMyVolunteerRequests(filters)` through `apiRequest`.
- [frontend/src/App.jsx](frontend/src/App.jsx) and [ProfilePage.jsx](frontend/src/pages/ProfilePage.jsx): `dashboard` view and button.
- Docs: [docs/api.md](docs/api.md) (two endpoints), [docs/features.md](docs/features.md) (month = calendar month, 14-day schedule), [docs/testing.md](docs/testing.md).

Not in scope: client dashboard, a month picker in the UI (the API already accepts `month`), editing the goal from the dashboard, AI matching.

## Verification

### Backend tests

Run `pytest` in `backend/`. Cases:

- Permissions on both endpoints: client-only `403`, no token `401`.
- `GET /me`:
  - `COMPLETED` this month counts; `COMPLETED` last month does not; `APPROVED` future does not; another volunteer's requests do not.
  - An `APPROVED` request whose end time passed becomes `COMPLETED` and is counted (auto-close runs).
  - `month=2026-10` counts October only. `month=bad` returns `400`.
  - Goal 20, completed 12 → remaining 8, progress 60. Completed above goal → remaining 0, progress 100.
  - No goal → `goal`, `remaining`, `progress_percent` are `null`.
  - Categories and availability match what was saved. No email, phone or address.
- `GET /me/requests`:
  - Only requests where the caller is the volunteer (a user with both roles does not see requests they sent).
  - `status`, `from`, `to` filter correctly; bad values return `400`.
  - Sorted by date and start time. No email or phone in items.

### Browser

- As a volunteer with a goal, approve a request and see it in Next activity and Schedule.
- Approve a pending request from the dashboard; it moves from Pending to Upcoming.
- Set a request in the database to a past date and reload; completed hours and the progress bar go up.
- A client-only user does not see the Dashboard button.
