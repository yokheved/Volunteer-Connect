# System Features

## Overview

VolunteerConnect provides functionality for two user roles:

- CLIENT
- VOLUNTEER

A single registered user may have one or both roles.

The following sections describe the main system features.

---

# Authentication

## Registration

A new user can create an account using personal information such as:

- Name
- Email
- Password
- Phone
- Address

During registration or profile configuration, the user may choose:

- CLIENT
- VOLUNTEER
- both roles

---

## Login

Registered users can authenticate using their account credentials.

After authentication, the available functionality is determined by their roles.

---

## Logout

Authenticated users can end their current session by logging out.

Logout revokes the current access token in this application process using an in-memory blocklist. Revocation is not stored in the database and does not persist across process restarts or multiple server processes. The token also expires on its own after its configured lifetime.

---

# User Profile

Users can view and update their personal information.
Before any update, the user must enter his current password.

Possible editable fields include:

- Name
- Phone
- Address
- Roles

Volunteer-specific profile fields include:

- About Me
- Monthly volunteering-hours goal
- Volunteering categories
- Availability

## Change Password

Authenticated users can change their account password.

To change the password, the user must:

1. Enter a new password.
2. Confirm the new password.

The system verifies that the current password is correct and that the new password meets the password requirements.

If validation succeeds, the password is securely hashed and updated in the system.

If the current password is incorrect or the new passwords do not match, an appropriate error message is displayed.

The user's existing password is never stored or exposed in plain text.

### Google Maps Address Autocomplete

When a user registers or updates their address, the system must use Google Maps Places Autocomplete to provide real-time address suggestions.

- Users must select an address from Google's suggestions rather than submitting arbitrary free-text input.
- After selecting an address, the system retrieves the corresponding Google Place ID and geographic coordinates.
- The selected location is associated with the user's profile.
- The address field must be validated before saving.
- If the user edits the address after selecting a suggestion, they must select a valid suggestion again.
- The stored Place ID, formatted address, and coordinates support later travel-time checks. `check_volunteer_schedule` sends stored Place IDs to Google Maps. Places Autocomplete remains the way a person selects an address.

The integration should use Google Maps Platform and follow its API usage and data storage policies.

---

# Volunteer Features

## Volunteer Categories

Volunteers can select the types of volunteering activities they are interested in.

Examples may include:

- Elderly Assistance
- Transportation
- Shopping
- Tutoring
- Technical Help
- Childcare Support
- Cooking
- Cleaning

A volunteer may select multiple categories.

---

## Availability

Volunteers can define recurring availability.

For example:

```text
Monday:    09:00–13:00
Wednesday: 16:00–20:00
Friday:    09:00–12:00
```

Availability is used during volunteer search and AI matching.

---

## About Me

Volunteers can write a free-text description containing information such as:

- Volunteering interests
- Previous experience
- Relevant abilities
- Preferred volunteering activities

About Me is required for every volunteer and must be at least 30 characters. Registration with the VOLUNTEER role, and every profile save while the user has that role (including the save that adds it), reject a missing or shorter About Me. A client-only user cannot send one. It is embedded into the vector database and used by the RAG system. When the volunteer saves a new About Me, the agent process replaces the stored entry.

---

## Monthly Goal

A volunteer can define a target number of volunteering hours per month.

Example:

```text
Monthly goal: 20 hours
Completed:    12 hours
Remaining:     8 hours
```

Only completed volunteering activities count toward this goal.

---

## Volunteer Dashboard

The volunteer dashboard displays:

- Monthly-hours goal
- Completed hours
- Remaining hours
- Progress indicator
- Upcoming volunteering activities
- Next volunteering activity
- Pending volunteering requests
- Schedule

Rules:

- The month is the current calendar month in server local time.
- Completed hours are the durations of `COMPLETED` activities with a date in that month. Activities close automatically when their end time passes.
- Remaining hours never go below 0, and the progress indicator stops at 100%. Without a goal, the dashboard shows completed hours and asks the volunteer to set a goal.
- Upcoming activities are `APPROVED` activities that have not ended yet. An activity in progress is still upcoming. The first one is the next activity.
- The schedule shows upcoming activities for the next 14 days, grouped by date.
- The volunteer can approve or reject pending requests directly from the dashboard.
- The screen reads `GET /api/volunteers/me` and `GET /api/volunteers/me/requests`. There is no endpoint named after the dashboard.

---

## Request Approval

When a client sends a volunteering request, the volunteer can:

```text
APPROVE
```

or:

```text
REJECT
```

The system updates the request status accordingly.

---

# Client Features

## Volunteer Search

Clients can search for volunteers using structured criteria.

Possible filters include:

- Volunteering category
- Date
- Time
- Availability
- Location

The search may later be enhanced using semantic matching results.

---

## Volunteer Profile

Clients can view relevant volunteer information before sending a request.

Information may include:

- Name
- City and country
- Volunteering categories
- Availability
- About Me
- Relevant AI matching information

Street, building number, and other sensitive account information are not exposed.

- Each search result has a **View profile** button. The profile page loads the volunteer's current data from `GET /api/volunteers/{id}`.
- **Send request** opens the request form for that volunteer.
- **Back to search** shows the previous filters and results again. A new search from the profile page starts empty.
- Matching information is shown when the profile is opened from a Smart match result: the agent's score, match level, and explanation. A profile opened from Quick search does not show that block. The public profile API stays unchanged.

---

## Create Volunteering Request

A client can send a volunteering request to a volunteer.

The request includes:

```text
Volunteer
Category
Location
Date
Start time
Duration
Description
```

Start time is chosen from the volunteer's saved availability windows. The selected date must fall on that window's weekday.

A new request starts with:

```text
PENDING
```

---

## Client Dashboard

The client dashboard displays:

- Upcoming volunteering activity
- Pending requests
- Approved requests
- Completed volunteering activities
- Schedule

Rules:

- Only requests the client sent are shown. A user with both roles sees requests sent to them as a volunteer on the volunteer dashboard.
- Approved requests and the upcoming activity are `APPROVED` requests that have not ended yet. An activity in progress still counts. The first one is the upcoming activity.
- The schedule shows those activities for the next 14 days, grouped by date.
- Completed activities are shown newest first: the 10 most recent, with the total count.
- The client dashboard has no action buttons. Approving and rejecting are the volunteer's decision.
- On the profile page, a user with one role sees a **Dashboard** button. A user with both roles sees **Volunteer dashboard** and **Client dashboard**.
- The screen reads `GET /api/clients/me/requests`.

---

# Volunteering Request Lifecycle

The request lifecycle is:

```text
Request Created
      │
      ▼
   PENDING
      │
      ├───────────────┐
      ▼               ▼
   APPROVED        REJECTED
      │
      ▼
  COMPLETED
```

---

# AI Volunteer Matching

The system includes a Deep Agent that evaluates volunteer suitability.

The AI matching system is not intended to replace the volunteer's approval decision.

Its purpose is to identify and explain potentially strong matches.

---

## Structured Candidate Filtering

Before AI processing, the system filters volunteers with hard rules:

- Category
- Radius from the client's location
- The whole timeslot inside the volunteer's weekly availability
- No overlap with an approved task

Only volunteers who pass these rules reach semantic matching. Google Maps is not called at this stage.

---

## Semantic Matching

The system uses RAG and a vector database to compare volunteering requests with semantic volunteer information.

The vector database holds, for each volunteer:

- The About Me
- One entry per completed volunteering task, with its category and description

Each entry keeps the `volunteer_id`, so a volunteer can have several entries. The search runs three rounds over the candidates' entries; each round leaves out entries already found. Volunteers are sorted by the average score of their found entries, and a volunteer with no found entry has an average of 0.

Example:

```text
Task:
Help an elderly person buy groceries.

Volunteer:
I enjoy assisting senior citizens with errands and shopping.
```

The system can identify the semantic relationship even when the wording is different.

---

## Travel Check and LLM Ranking

Going down the sorted list, the agent calls `check_volunteer_schedule`, which uses Google Maps, until seven volunteers pass or the list ends. A volunteer with no found entry is skipped unless the agent would otherwise fall short of seven.

The LLM receives those volunteers. For each one: the three best matching texts with their scores, the scores of the other completed tasks, the About Me, the profile, and the schedule result. It weighs relevance to the request, the amount of relevant experience, travel time, and fairness to new volunteers. When it received seven, it excludes exactly one and returns six. When it received fewer, it ranks all of them and excludes none.

The explanation describes the kind of experience. It never quotes names, addresses, or other details from earlier requests.

---

## Matching Report

The agent produces a result explaining the suitability of a volunteer.

Example:

```text
Match Score: 91%

Category:       Match
Availability:   Match
Location:       Suitable
Semantic Match: High

Reason:
The volunteer is available at the requested time and has
experience assisting elderly people with shopping and errands.
```

The report is stored and can be displayed in the application.

The agent returns at most six volunteers for a search, highest score first. If fewer volunteers are eligible, it returns only those. A volunteering request is created only after the client selects one. The agent does not approve or reject the request, and it does not send email.

## Matching results display

The search page has two modes. **Smart match (AI agent)** is the default; **Quick search** is the earlier structured search, which returns results right away without the agent.

In Smart match the client chooses a category, describes the request (at least 30 characters), and fills in a date, start time and duration together. A distance from the profile address is optional. The page sends `POST /api/matching`, then asks `GET /api/matching/{id}` every few seconds and shows a waiting message. The id is kept for the browser session, so leaving the page and coming back keeps waiting. The client can cancel and start a new search.

Quick search uses the same required description, date, start time and duration on the form. It still calls `GET /api/volunteers` with the structured filters. `VITE_AGENT_SEARCH` in `frontend/.env` is `true` or `yes` when the matching helpers should post to the agent.

The client reviews the volunteers the agent returned for the search.

- The list follows the agent's order.
- The screen shows the first three volunteers.
- **Show More** reveals the other returned volunteers, at most three more.
- **Show More** is shown only when more than three volunteers were returned.
- The results are a table (requirement 4.3) with the rank, the volunteer (name, city, categories), the **match level**, the agent's explanation, and **Request** / **View profile**.
- The match level is the agent's 0–100 score, a bar, and a label: **High match** (80+), **Good match** (60–79) or **Partial match** (below 60). The thresholds are `MATCH_LEVELS` in `frontend/src/utils/matching.js`.
- On a narrow screen each row becomes a stacked card with the column names as labels.
- When nobody matched, the page says so and suggests another date, a wider distance, or the quick search. When the agent failed, it offers **Try again**.

---

# User Interface

## Navigation

Each page has its own address, so the browser's Back button, refresh and bookmarks work:

| Path | Page |
|---|---|
| `/login`, `/register` | Log in, create an account (only when logged out) |
| `/` | Your profile |
| `/dashboard` | Volunteer dashboard |
| `/client` | Client dashboard |
| `/requests` | My requests |
| `/search` | Find a volunteer (Smart match / Quick search) |
| `/volunteers/{id}` | A volunteer's public profile |
| `/volunteers/{id}/request` | Send a volunteering request |

Logged-in pages send a user without a token to `/login`. The header shows the links the user's roles allow, and **Log out**. Below 1100px the links move into a menu button. Every page except the profile has a back arrow next to its title. It returns to the previous page, or to a fixed parent page when the page was opened directly.

## Design

- Colors, spacing and radii are CSS variables at the top of `frontend/src/index.css`: teal (`#0F766E`) for actions, coral (`#F97362`) as the accent, on a light gray background.
- The layout uses the full width up to 72rem. Dashboards, the profile and My requests use two columns on wide screens and one on phones. Forms put short fields side by side when there is room.
- Buttons have a few kinds: primary (filled teal), secondary (teal outline), danger (red outline) and round icon buttons. Main actions have an icon next to their text.

## Accessibility

- A "Skip to main content" link, a `<nav>` landmark, and `aria-current` on the current page's link.
- After moving to another page, focus goes to the page title and the tab title changes.
- Every interactive element has a visible focus ring. Buttons and fields are at least 44px high.
- Errors use `role="alert"` with an icon, so their meaning does not depend on color alone. Status pills have a dot as well as a color.
- The search type is a tab list with a tab panel. The arrow keys, Home and End move between the tabs.
- Free-text hints are linked to their fields with `aria-describedby`. Each availability row's fields include the row number for screen readers.
- Text colors meet WCAG AA contrast.

## Hebrew text

The interface is in English, and users can write in Hebrew. Text fields and the places that show what users or the agent wrote (names, addresses, About Me, descriptions, the agent's explanation) use `dir="auto"`, so Hebrew runs right to left inside the English page. The text is stored in `NVARCHAR` columns (see `backend/app/persistence/schema.py`), so Hebrew is kept as typed.

---

# Custom MCP Tools

The project develops two custom MCP tools on one server: `search_volunteers` and `check_volunteer_schedule`. A profile tool and a history tool are not needed: `search_volunteers` returns each candidate's public profile, and About Me and completed tasks are in the vector database.

## `search_volunteers`

The agent uses this tool for the structured search. It calls the existing volunteer search query. Arguments are `client_id` and optional `category`, `date`, `timeslot`, and `radius_km`. There is no request id and no coordinate argument.

`date` (`YYYY-MM-DD`) and `timeslot` (`HH:MM-HH:MM`) are sent together or not at all. With them, the tool keeps only volunteers whose availability covers the whole timeslot and who have no overlapping approved task, without calling Google. Travel time stays in `check_volunteer_schedule`.

`radius_km` is optional, from 1 to 100. When it is omitted, there is no geographic filter. When it is present, the tool uses the client's stored coordinates and does not call Google. If those coordinates are missing, the tool returns an error and does not search.

Checking that the user exists and has the CLIENT role does not prove the caller is that client. The agent passes the `client_id` stored on the matching request, which the backend took from the authenticated client's JWT. The MCP server runs only as a child process of the agent, over stdio, and must not be exposed to other callers.

## `check_volunteer_schedule`

The agent uses this tool during search, before a volunteering request exists, and only when the client supplied a date and timeslot. It is called after semantic ranking, down the sorted list, until seven volunteers pass.

The tool receives `date`, `timeslot` (`HH:MM-HH:MM`), `client_id`, and `volunteer_id` on the call. It does not read a shared client id, and it does not accept a request id or travel minutes. The destination is that client's saved Place ID.

It rejects the timeslot when it sits outside the volunteer's weekly availability or overlaps an `APPROVED` task. For an approved task that ends before the slot, it calls Google Maps for the trip from that task to the client. For an approved task that starts after the slot, it calls Google Maps for the trip from the client to that task. The slot is rejected when either drive runs into the neighboring task's finish or start. A missing travel time is not treated as zero minutes or as available.

The tool does not create, approve, reject, or modify a request.

---

# Google Maps

Google Maps is an external MCP service. `check_volunteer_schedule` calls `https://mapstools.googleapis.com/mcp` and uses `compute_routes` for driving travel time between stored Place IDs. The agent does not call Google for this check, and it does not pass minutes into the tool.

The service does not provide real-time traffic or a prediction for a future departure time. It is not one of the custom tools. The API key stays in `GOOGLE_MAPS_MCP_API_KEY`.

---

# Tavily Integration

The Deep Agent may use Tavily through MCP when external up-to-date information is needed.

Tavily is an external search capability and is not one of the custom MCP tools.

It is used only when the matching process requires additional external context.

---

# Event History

Important system actions generate domain events.

Examples include:

```text
UserRegistered
UserProfileUpdated
VolunteerCategoriesUpdated
VolunteerAvailabilityUpdated
VolunteerRequestCreated
VolunteerRequestApproved
VolunteerRequestRejected
VolunteerRequestCompleted
```

This provides an auditable history of important changes.

---

# Role-Based Access

Functionality is restricted according to user roles.

Examples:

| Feature | CLIENT | VOLUNTEER |
|---|---:|---:|
| Search volunteers | Yes | No |
| Send request | Yes | No |
| Set availability | No | Yes |
| Set monthly goal | No | Yes |
| Approve request | No | Yes |
| Reject request | No | Yes |
| View personal profile | Yes | Yes |
| Update personal profile | Yes | Yes |

A user who has both roles can access both sets of functionality.

---

# Scope

The project intentionally focuses on the core volunteering workflow.

Features such as:

- Payments
- Public social networks
- Complex reputation systems
- Advanced messaging systems
- Large administrative portals

are currently outside the project scope unless they become necessary for course requirements.

The goal is to demonstrate the required software-engineering and AI concepts without unnecessary complexity.