---
name: Volunteer profile for clients
overview: A client opens a volunteer's public profile from the search results (name, city and country, categories, availability, About Me) and sends a request from there. One endpoint, GET /api/volunteers/{volunteer_id}. Returning to the search keeps the previous results. No new table.
todos:
  - id: shared
    content: public_volunteer(...) builder shared by SearchVolunteers and the new query
    status: completed
  - id: query
    content: GetVolunteerDetails query
    status: completed
  - id: route
    content: GET /api/volunteers/<int:volunteer_id>
    status: completed
  - id: tests
    content: backend/tests/test_volunteer_details.py
    status: completed
  - id: ui
    content: VolunteerProfilePage, AvailabilityList component, getVolunteer service, View profile button, search results kept in App
    status: completed
  - id: docs
    content: api.md, features.md, testing.md
    status: completed
isProject: false
---

# Volunteer Profile for Clients

## Context

[docs/features.md](docs/features.md) (**Volunteer Profile**) says a client can view a volunteer's details before sending a request, and [docs/api.md](docs/api.md) already documents `GET /api/volunteers/{volunteer_id}`, but it is not implemented. Today the client goes from a search result straight to the request form. This is the last non-AI feature. It is built on the `dashboards` branch, as another commit.

When approved, this plan is also saved as `development/feature planes/volunteer_profile_<id>.plan.md`, like the earlier plans.

## API: `GET /api/volunteers/{volunteer_id}`

- The caller must have the CLIENT role, otherwise `403` (the same rule as search, since only clients send requests). No token `401`.
- `404` when the id does not exist or the user is not a volunteer. A client-only user's data is never returned.
- `/me` is not affected: the route uses `<int:volunteer_id>`, so `me` does not match it.
- Response `200`, exactly the shape of one search result:

```json
{
  "id": 12,
  "name": "Avi Levi",
  "address": "Tel Aviv, Israel",
  "categories": ["Elderly Assistance", "Shopping"],
  "about_me": "I enjoy assisting elderly people.",
  "availability": [
    { "day_of_week": "MONDAY", "start_time": "09:00", "end_time": "13:00" }
  ]
}
```

- `address` is city and country only, through the existing `public_address(...)` in [search_volunteers.py](backend/app/queries/search_volunteers.py). No street, email, phone, coordinates, Place ID or monthly goal.
- "Relevant AI matching information" from features.md comes with the AI work, not now.

## Reuse instead of copy

- **Backend:** add `public_volunteer(user, categories, availability) -> dict` next to `public_address` in [search_volunteers.py](backend/app/queries/search_volunteers.py). `SearchVolunteers` uses it for each result, and `GetVolunteerDetails` uses it for the single volunteer, so both return identical fields.
- **Frontend:** `DAY_LABELS` and the availability `<ul>` are now in [SearchPage.jsx](frontend/src/pages/SearchPage.jsx) (and `DAY_LABELS` again in [RequestPage.jsx](frontend/src/pages/RequestPage.jsx)). Move them to a small [frontend/src/components/AvailabilityList.jsx](frontend/src/components/AvailabilityList.jsx), with `DAY_LABELS` in [frontend/src/utils/days.js](frontend/src/utils/days.js) (a component file may only export components). SearchPage, RequestPage and the new page use it.

## Screen: "Volunteer profile"

```text
Avi Levi                                     
Tel Aviv, Israel

About me
I enjoy assisting elderly people.

Categories
Elderly Assistance, Shopping

Availability
Monday 09:00–13:00
Wednesday 16:00–20:00

[Send request]   [Back to search]
```

- **How to open it:** each search result gets a **View profile** button next to the existing **Request** button.
- **Data:** the page loads `GET /api/volunteers/{id}` itself, so it shows current data and the same page can later be opened from other places (for example the dashboards).
- **Send request** opens the existing request form with the loaded volunteer (same object shape as a search result, so [RequestPage.jsx](frontend/src/pages/RequestPage.jsx) needs no change in how it reads it).
- **Back to search** returns to the search with the **previous filters and results** still shown. Today SearchPage keeps them in its own state, so they are lost when it unmounts. App keeps the last search (`filters`, `place`, `volunteers`) and passes it back to SearchPage; SearchPage reports changes through an `onSearchChange` callback. This also fixes going back from the request form. A new search from the profile page still starts empty, the same as today.
- `404` shows "This volunteer is no longer available." with Back to search. `401` calls `onLoggedOut`.

## Files

### Create

- [backend/app/queries/get_volunteer_details.py](backend/app/queries/get_volunteer_details.py): `GetVolunteerDetails`, built like `GetVolunteerCategories` (users, categories, availability repositories).
- [backend/tests/test_volunteer_details.py](backend/tests/test_volunteer_details.py): reuses helpers from [test_request_status.py](backend/tests/test_request_status.py), the same way as `test_volunteer_me.py`.
- [frontend/src/pages/VolunteerProfilePage.jsx](frontend/src/pages/VolunteerProfilePage.jsx).
- [frontend/src/components/AvailabilityList.jsx](frontend/src/components/AvailabilityList.jsx).

### Modify

- [backend/app/queries/search_volunteers.py](backend/app/queries/search_volunteers.py): `public_volunteer` and use it.
- [backend/app/routes/volunteers.py](backend/app/routes/volunteers.py): thin `GET /<int:volunteer_id>`.
- [backend/app/queries/__init__.py](backend/app/queries/__init__.py): export `GetVolunteerDetails`.
- [frontend/src/services/clientService.js](frontend/src/services/clientService.js): `getVolunteer(volunteerId)`.
- [frontend/src/pages/SearchPage.jsx](frontend/src/pages/SearchPage.jsx): View profile button, `AvailabilityList`, saved search in and `onSearchChange` out.
- [frontend/src/pages/RequestPage.jsx](frontend/src/pages/RequestPage.jsx): import `DAY_LABELS` from the new component.
- [frontend/src/App.jsx](frontend/src/App.jsx): `volunteerProfile` view, selected volunteer id, saved search state.
- Docs: [docs/api.md](docs/api.md) (Volunteer Details: role, 404 rule, `address`), [docs/features.md](docs/features.md) (Volunteer Profile: how it opens, Back to search keeps results), [docs/testing.md](docs/testing.md).

Not in scope: opening the profile from the dashboards or My requests, ratings or reviews, AI matching information.

## Verification

### Backend tests

Run `pytest` in `backend/` (all existing tests must still pass, including `test_search_volunteers.py` after the `public_volunteer` refactor). New cases:

- A client gets `200` with `id`, `name`, city-and-country `address`, `categories`, `about_me`, `availability` matching what the volunteer saved.
- No `email`, `phone`, street, `latitude`, `longitude`, `google_place_id`, `monthly_hours_goal`.
- The response equals the same volunteer's item in `GET /api/volunteers` search results.
- Volunteer-only caller `403`; no token `401`.
- Unknown id `404`; the id of a client-only user `404`.
- A user with both roles can open another volunteer's profile.

### Frontend

- `npx oxlint src` and `npx vite build` in `frontend/`.
- Browser: as a client search → View profile → details shown → Back to search shows the same results → View profile → Send request → the request form opens for that volunteer.
