# System Architecture

## Overview

VolunteerConnect is a web-based volunteer coordination system that connects clients who need assistance with volunteers who are available and suitable for the requested task.

The application follows a client-server architecture:

- **Frontend:** React + Vite
- **Backend:** Python + Flask
- **Relational Database:** Microsoft SQL Server hosted on Somee.com
- **Vector Database:** PostgreSQL with pgvector on Supabase, for semantic search and RAG
- **AI Matching:** background Deep Agent in its own process (`backend/agent/`)
- **External Integrations:** Tavily MCP and Google Maps MCP

The system is designed to remain simple enough for a small academic project while demonstrating the architectural concepts required by the course.

---

## High-Level Architecture

```text
                    ┌───────────────────┐
                    │    React Client   │
                    │     Frontend      │
                    └─────────┬─────────┘
                              │
                              │ HTTP / REST
                              ▼
                    ┌───────────────────┐
                    │       Flask       │
                    │      Backend      │
                    └─────────┬─────────┘
                              │
              ┌───────────────┼────────────────┐
              │               │                │
              ▼               ▼                ▼
        Command Layer     Query Layer      AI / Agent Layer
              │               │                │
              └───────┬───────┘                │
                      │                        │
                      ▼                        ▼
              Relational Database       Vector Database
                  Somee.com                   RAG
                      │                        │
                      └───────────┬────────────┘
                                  │
                                  ▼
                              Deep Agent
                                  │
          ┌──────────────┬────────┴───────┬──────────────┐
          ▼              ▼                ▼              ▼
     search_      semantic search   check_volunteer_   Tavily
     volunteers   (vector DB)       schedule           MCP
                                         │
                                         ▼
                                   Google Maps MCP
```

`search_volunteers` and `check_volunteer_schedule` are the two custom MCP tools. Semantic search is a function of the agent process, not an MCP tool.

---

# Frontend

The frontend is implemented using React and Vite.

Its responsibilities include:

- User registration and login screens
- Client dashboard
- Volunteer dashboard
- Volunteer search
- Volunteer profile display
- Volunteering request creation
- Request approval and rejection
- Volunteer availability management
- Volunteer category management
- Displaying AI matching results

The frontend communicates with the Flask backend through REST API requests.

The frontend does not access the database directly.

---

# Backend

The backend is implemented using Flask.

Its responsibilities include:

- Authentication
- Authorization
- Business logic
- Validation
- REST endpoints
- Commands and queries
- Database access
- Event creation
- Starting or triggering matching processes

The backend acts as the central application layer between the frontend, databases, and AI components.

---

# MVC

The backend follows MVC principles.

## Model

The Model represents application data and database entities.

Examples:

- User
- VolunteerCategory
- Availability
- VolunteerRequest
- DomainEvent

## Controller

Flask routes act as controllers.

Controllers:

1. Receive HTTP requests.
2. Validate basic request data.
3. Invoke the appropriate command or query.
4. Return an HTTP response.

Business logic should not be implemented directly inside route functions.

## View

The React frontend acts as the presentation layer.

---

# CQRS

VolunteerConnect uses CQRS to separate operations that modify state from operations that retrieve data.

## Commands

Commands perform actions that change system state.

Examples:

```text
RegisterUser
UpdateUserProfile
UpdateVolunteerAvailability
UpdateVolunteerCategories
CreateVolunteerRequest
ApproveVolunteerRequest
RejectVolunteerRequest
CompleteVolunteerRequest
```

A typical command flow is:

```text
HTTP Request
     │
     ▼
Flask Route
     │
     ▼
Command
     │
     ▼
Command Handler
     │
     ▼
Database / Domain Event
```

## Queries

Queries retrieve information without modifying application state.

Examples:

```text
GetUserProfile
SearchVolunteers
GetVolunteerDetails
GetPendingRequests
GetVolunteerDashboard
GetClientDashboard
GetUpcomingVolunteering
```

A typical query flow is:

```text
HTTP Request
     │
     ▼
Flask Route
     │
     ▼
Query
     │
     ▼
Query Handler
     │
     ▼
Database
```

CQRS in this project does not require separate physical databases for commands and queries.

The separation is mainly implemented at the application architecture level.

---

# Event Sourcing

Important state-changing operations are represented as domain events.

Possible events include:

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

Events are stored so that the system keeps a historical record of important state changes.

For example:

```text
VolunteerRequestCreated
        │
        ▼
VolunteerRequestApproved
        │
        ▼
VolunteerRequestCompleted
```

The current application state can therefore be associated with the sequence of events that produced it.

For the scope of this project, Event Sourcing is implemented in a simplified form and is focused on important domain actions rather than every database operation.

---

# Relational Database

The main application data is stored in a Microsoft SQL Server relational database hosted on Somee.com.

It stores information such as:

- Users
- Roles
- Volunteer categories
- Volunteer availability
- Volunteering requests
- Request status
- Event history
- AI matching results

The backend accesses this database through the application data-access layer.

---

# Vector Database

Semantic information used by the AI matching process is stored separately in a vector database: PostgreSQL with the pgvector extension, hosted on Supabase.

Each entry has:

```text
id         'vol-7-about' or 'vol-7-task-31'
embedding  vector(1024) from the bge-m3 model
content    the original text
metadata   volunteer_id, type (about_me | completed_task), category
```

Embedded content:

- **About Me.** Required for every volunteer. One entry per volunteer, replaced when the profile is saved.
- **Completed tasks.** One entry per task that became `COMPLETED`, with its category and description.

A volunteer can therefore have many entries. Volunteering request descriptions are not stored; a request description is embedded only at search time, as the query.

## Indexing from domain events

The agent process keeps the vector database up to date by reading new domain events, so the Flask commands never call the vector database:

- `UserRegistered` and `UserProfileUpdated` with About Me → replace `vol-{id}-about`.
- `VolunteerRequestCompleted` → read the request and add `vol-{id}-task-{request_id}`.

The agent stores the id of the last event it indexed. If Ollama or the vector database is unavailable, that position does not move and the events are indexed on the next round. Completion is set lazily by `CloseEndedRequests` when requests are read, so a task enters the index after that.

Embeddings are produced by `bge-m3`, a multilingual model run locally with Ollama. The model is not trained by this project; the same model embeds the stored texts and the search query.

---

# RAG

Retrieval-Augmented Generation is used to supply the AI agent with semantically relevant volunteer information.

The matching process is divided into two stages.

## Structured Filtering

The system first filters candidates using hard rules:

- Volunteering category
- Radius from the client's stored location
- The whole timeslot inside the volunteer's weekly availability
- No overlap with an approved task

These checks read only the relational database. Google Maps is not called at this stage.

## Semantic Retrieval

RAG then searches only the entries of those candidates (filtered by `volunteer_id`) for texts close in meaning to the request description:

1. Three rounds of search. Each round returns up to twenty entries and leaves out entries already found.
2. Each entry is attached to its volunteer.
3. Volunteers are sorted by the average score of their found entries. A volunteer with no found entry has an average of 0.

Comparing vectors is cheap: the expensive step, turning text into a vector, is done once when the text is saved. At search time only the request description is embedded.

Example:

```text
Request:
Help an elderly person with grocery shopping.

Volunteer profile:
I regularly assist senior citizens with errands and transportation.
```

These texts may be considered similar even when they do not contain identical keywords.

---

# Deep Agent

The AI Volunteer Matching Agent runs as a separate background process. It orchestrates matching. It does not approve or reject requests, and it does not send email.

The process is:

1. A client searches with a category, a request description, and optionally a date, a timeslot, and a radius.
2. The backend stores a matching request with its own id, the authenticated client id, and status `QUEUED`, and returns the id.
3. The agent process claims a `QUEUED` matching request with a conditional update to `PROCESSING`, so two workers never take the same one.
4. The agent calls `search_volunteers` for the hard rules. No candidates → the result is "no matches".
5. The agent runs the semantic retrieval described above and sorts the candidates.
6. Going down the sorted list, the agent calls `check_volunteer_schedule`, which uses Google Maps, until seven volunteers pass or the list ends. A volunteer with no found entry is skipped unless the agent would otherwise fall short of seven. Without a date and timeslot there is no Google call.
7. For each selected volunteer the agent collects the three best entries with their scores, the scores of the other completed tasks, the About Me, the profile, and the schedule result.
8. The LLM ranks them and explains each choice. It may use Tavily. When it received seven, it excludes exactly one and returns six. When it received fewer, it returns all of them.
9. The code checks the LLM answer: only ids that were sent, no duplicates, and the expected count. The result is stored on the matching request with status `DONE`, or `FAILED` with an error.
10. The frontend polls the matching request by id and shows three volunteers, then **Show More** for the rest.
11. A `PENDING` volunteering request is created only after the client selects a volunteer and submits.
12. The selected volunteer approves or rejects the request.

Steps 4–7 are deterministic code. The LLM is used only in step 8. It reads data only through what it is given and the MCP tools, and it does not send email.

The explanation describes the kind of experience. It never quotes names, addresses, or other details from earlier requests, because the stored task descriptions were written by other clients.

All limits (three rounds, twenty entries per round, seven candidates, six results, one exclusion, three entries per volunteer) are named constants in `backend/agent/constants.py`.

---

# MCP

The project develops two custom MCP tools on one server. Two external MCP services are used as well. Google Places Autocomplete in the React app is separate: it selects and stores a Place ID for a user. It is not one of these tools. `semantic_volunteer_search` is a function of the agent, not an MCP tool.

## `search_volunteers`

This tool runs the existing structured volunteer search. Arguments are `client_id` and optional `category`, `date` (`YYYY-MM-DD`), `start_time` (`HH:MM`), and `radius_km` (1–100). There is no shared client id, no request id, and no latitude or longitude argument. It does not call Google and does not create a request.

`date` and `start_time` are sent together or not at all. That pair only checks the volunteer's declared weekly window. Approved tasks, the timeslot length, and travel time stay in `check_volunteer_schedule`.

When `radius_km` is omitted, there is no geographic filter. When it is present, the tool loads the client's stored latitude and longitude and passes those coordinates with the radius into the existing search. If the client has no stored coordinates, the tool returns an error and does not search.

Checking that the user exists and has the CLIENT role does not prove the caller is that client. When the Deep Agent is implemented, the backend must bind the tool call to the authenticated client and pass that client's id. This tool does not add that binding yet. Until then, the MCP server must not be exposed to unauthorized callers.

**Planned change:** `start_time` is replaced by `timeslot` (`HH:MM-HH:MM`). The search then keeps only volunteers whose weekly availability covers the whole timeslot and who have no approved task overlapping it. This makes the schedule rule a hard rule before semantic search, without Google. The REST search endpoint keeps its current behavior. Until this change, the agent sends `start_time`, and `check_volunteer_schedule` rejects a partial window or an overlapping task before it calls Google.

## `check_volunteer_schedule`

This tool runs during search, before a volunteering request exists.

It receives `date`, `timeslot`, `client_id`, and `volunteer_id`. It does not read a shared client id, and it does not accept a request id or travel minutes. The task place is the client's saved Place ID.

It reads weekly availability and `APPROVED` requests through the existing query and repository layers. A timeslot outside the weekly window, or already overlapping an approved task, is rejected before any Google call. When a neighboring approved task exists, the tool calls Google Maps for the drive from the earlier task to the client and from the client to the later task. The timeslot is rejected when a drive runs into that task's finish or start. A missing travel time is not treated as zero minutes.

The tool does not create or change a request. There is no domain event.

In matching, the agent calls it after semantic ranking and only down the sorted list until seven volunteers pass, so Google is called for as few volunteers as possible.

## No profile or history tool

A separate profile tool and a history tool were considered and dropped. `search_volunteers` already returns each candidate's public profile. The volunteer's About Me and completed tasks are in the vector database, where semantic search uses them.

## Google Maps MCP

This is Google's official MCP service, not a tool written for this project.

- Endpoint: `https://mapstools.googleapis.com/mcp`
- `check_volunteer_schedule` calls `compute_routes`. The agent does not call it for this check.
- `compute_routes` accepts an origin and a destination. Each waypoint may be an address, latitude and longitude, or a Place ID. This tool sends the stored Place IDs and uses the default travel mode, driving.
- `compute_routes` returns route distance and duration. Google's documentation states that this service does not provide real-time traffic, turn-by-turn directions, or navigation. Do not treat the duration as a live-traffic or future-departure prediction.
- The API key is `GOOGLE_MAPS_MCP_API_KEY`. The key is not a Cursor MCP connection. The Maps API must be enabled on that Google Cloud project.
- Google's current Essentials price list gives this service (SKU `8CD0-1602-5324`) 10,000 free requests per month, then usage-based billing. The first paid band is $7 per 10,000 requests. Pricing and terms can change; confirm them on Google's pricing page before relying on a bill.

## Tavily MCP

Tavily is an external web-search MCP service. The agent may call it when matching needs additional up-to-date information. It is not one of the custom tools.

---

# Matching responsibilities

- **Google Maps MCP** supplies distance and travel time when `check_volunteer_schedule` calls it.
- **Agent process** (`backend/agent/`) indexes the vector database from domain events, claims matching requests, runs the hard rules, semantic retrieval and schedule checks, and stores the result.
- **LLM** ranks at most seven volunteers, returns at most six with explanations, and follows the privacy rule.
- **`search_volunteers`** runs the hard rules: category, radius, and (planned) the whole timeslot in availability with no overlapping approved task. It does not call Google.
- **`check_volunteer_schedule`** judges who can reach the client at the searched time. It calls Google Maps. It does not take a request id.
- **Vector database** stores About Me and completed-task entries with the `volunteer_id`.
- **Flask** validates the signed-in client, stores volunteering requests and matching requests, and enforces status changes. `backend/app` never imports from `backend/agent`; the agent uses the app's repositories and queries.
- **React** shows the top three returned volunteers first. **Show More** reveals the rest, and only when more than three were returned. A request is created only after the client selects a volunteer.

---

# Authentication and Authorization

Users authenticate through the Flask backend.

The system supports two roles:

```text
CLIENT
VOLUNTEER
```

A single user can have either role or both roles.

Example:

```text
User
├── CLIENT
└── VOLUNTEER
```

Authorization checks determine which operations the authenticated user may perform.

Examples:

- Only a client can create a volunteering request.
- Only the assigned volunteer can approve or reject the request.
- A volunteer can manage their own availability.
- Users may update only their own profiles.

---

# Logging

The backend writes operational logs to rotating files under `backend/logs/`. This is request and application monitoring. It is not Event Sourcing, and request log lines are not domain events.

The files are:

```text
access.log  — one line per HTTP request, including CORS preflight
app.log     — application messages at INFO and above
error.log   — ERROR and above, including unhandled exceptions
agent.log   — matching steps, written by the agent process when AGENT_LOGGING is on
```

`agent.log` records the matching request the agent received, the candidate ids, the semantic entry scores, the schedule checks, the volunteer ids sent to the LLM, and the result. It does not record embeddings, the retrieved texts, passwords, tokens, or API keys.

Each access line records timestamp, level, client IP, Origin (or `-`), method, URL path without the query string, and status code. Request bodies, the `Authorization` header, cookies, and JWTs are not logged.

Each file rotates at 1 MB and keeps 5 backups (about 6 MB per stream). Logging setup or write failures must not prevent the API from starting or returning a response.

---

# Main Architectural Principles

The project follows several principles:

- Keep Flask routes small.
- Keep business logic outside controllers.
- Separate commands from queries.
- Represent important state changes as events.
- Perform structured filtering before AI matching.
- Use RAG only where semantic matching is useful.
- Use the two custom MCP tools and the two external MCP services for matching. The schedule tool is the one that calls Google Maps.
- Keep the project architecture understandable and suitable for the limited project scope.