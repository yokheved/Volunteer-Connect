# System Architecture

## Overview

VolunteerConnect is a web-based volunteer coordination system that connects clients who need assistance with volunteers who are available and suitable for the requested task.

The application follows a client-server architecture:

- **Frontend:** React + Vite
- **Backend:** Python + Flask
- **Relational Database:** Microsoft SQL Server hosted on Somee.com
- **Vector Database:** separate vector storage for semantic search and RAG
- **AI Matching:** background Deep Agent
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
          ┌──────────┬────────────┼────────────┬──────────────┐
          ▼          ▼            ▼            ▼              ▼
     search_    get_volunteer_ check_volunteer_ get_volunteer_ Tavily
     volunteers    details        schedule         history      MCP
                                     │
                                     ▼
                               Google Maps MCP
```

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

Semantic information used by the AI matching process is stored separately in a vector database.

Possible embedded content includes:

- Volunteer About Me text
- Volunteer experience
- Previous volunteering descriptions
- Volunteering request descriptions

The vector database is used for semantic similarity search.

The final vector database technology depends on compatibility with the selected hosting environment.

---

# RAG

Retrieval-Augmented Generation is used to supply the AI agent with semantically relevant volunteer information.

The matching process is divided into two stages.

## Structured Filtering

The system first filters candidates using structured information such as:

- Volunteering category
- Availability
- Location

This prevents unnecessary semantic processing of clearly unsuitable candidates.

## Semantic Retrieval

RAG then searches embedded volunteer information to find candidates whose background, interests, or experience are semantically related to the volunteering request.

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

1. A client searches for volunteers and may include a date and start time.
2. The backend validates the search and gives the agent the authenticated client id.
3. The agent calls `search_volunteers`.
4. When the search includes a date and start time, the agent calls `check_volunteer_schedule`.
5. That tool calls Google Maps MCP for the travel times it needs.
6. The agent combines the structured search with the schedule result.
7. The agent uses semantic search, `get_volunteer_history`, `get_volunteer_details`, and Tavily when relevant.
8. The agent returns at most six volunteers and a short explanation for each.
9. The frontend shows three volunteers, then **Show More** for the rest.
10. A `PENDING` volunteering request is created only after the client selects a volunteer and submits.
11. The selected volunteer approves or rejects the request.

The agent does not read the database except through these tools, and it does not send email.

---

# MCP

The project develops four custom MCP tools on one server. Two external MCP services are used as well. Google Places Autocomplete in the React app is separate: it selects and stores a Place ID for a user. It is not one of these tools. `semantic_volunteer_search` is a function of the agent, not an MCP tool.

## `search_volunteers`

This tool runs the existing structured volunteer search. Arguments are `client_id` and optional `category`, `date` (`YYYY-MM-DD`), `start_time` (`HH:MM`), and `radius_km` (1–100). There is no shared client id, no request id, and no latitude or longitude argument. It does not call Google and does not create a request.

`date` and `start_time` are sent together or not at all. That pair only checks the volunteer's declared weekly window. Approved tasks, the timeslot length, and travel time stay in `check_volunteer_schedule`.

When `radius_km` is omitted, there is no geographic filter. When it is present, the tool loads the client's stored latitude and longitude and passes those coordinates with the radius into the existing search. If the client has no stored coordinates, the tool returns an error and does not search.

Checking that the user exists and has the CLIENT role does not prove the caller is that client. When the Deep Agent is implemented, the backend must bind the tool call to the authenticated client and pass that client's id. This tool does not add that binding yet. Until then, the MCP server must not be exposed to unauthorized callers.

## `get_volunteer_details`

This tool returns the public profile for one or more volunteer ids. Arguments are `client_id` and `volunteer_ids`. The ids are ones the agent already holds, mainly from semantic search. It reuses the existing details query behind `GET /api/volunteers/{volunteer_id}`, once per id.

Each profile has the id, name, city and country, categories, About Me, and weekly availability. It has no email, phone, street, Place ID, or coordinates. Profiles follow the order of `volunteer_ids`, and a repeated id is returned once. An empty list, or an id that is missing or not a volunteer, fails the whole call. The tool does not call Google and does not create or change a request.

The same client binding applies as for `search_volunteers`: `client_id` is not proof of the caller, and the MCP server stays closed until the backend binds the call to the authenticated client.

## `check_volunteer_schedule`

This tool runs during search, before a volunteering request exists.

It receives `date`, `timeslot`, `client_id`, and `volunteer_id`. It does not read a shared client id, and it does not accept a request id or travel minutes. The task place is the client's saved Place ID.

It reads weekly availability and `APPROVED` requests through the existing query and repository layers. A timeslot outside the weekly window, or already overlapping an approved task, is rejected before any Google call. When a neighboring approved task exists, the tool calls Google Maps for the drive from the earlier task to the client and from the client to the later task. The timeslot is rejected when a drive runs into that task's finish or start. A missing travel time is not treated as zero minutes.

The tool does not create or change a request. There is no domain event.

## `get_volunteer_history`

This custom tool reads a volunteer's history from existing records:

- Completed tasks
- Categories from that history
- Relevant experience
- Participation statistics derived from those records

The agent combines that structured history with RAG. The tool does not perform semantic search itself.

## Google Maps MCP

This is Google's official MCP service, not a tool written for this project.

- Endpoint: `https://mapstools.googleapis.com/mcp`
- `check_volunteer_schedule` calls `compute_routes`. The agent does not call it for this check.
- `compute_routes` accepts an origin and a destination. Each waypoint may be an address, latitude and longitude, or a Place ID. This tool sends the stored Place IDs and uses the default travel mode, driving.
- `compute_routes` returns route distance and duration. Google's documentation states that this service does not provide real-time traffic, turn-by-turn directions, or navigation. Do not treat the duration as a live-traffic or future-departure prediction.
- The API key is `GOOGLE_MAPS_MCP_API_KEY`. The key is not a Cursor MCP connection. The Maps API must be enabled on that Google Cloud project.
- Google's current Essentials price list gives this service (SKU `8CD0-1602-5324`) 10,000 free requests per month, then usage-based billing. The first paid band is $7 per 10,000 requests. Pricing and terms can change; confirm them on Google's pricing page before relying on a bill.

## Tavily MCP

Tavily is an external web-search MCP service. The agent may call it when matching needs additional up-to-date information. It is not one of the four custom tools.

---

# Matching responsibilities

- **Google Maps MCP** supplies distance and travel time when `check_volunteer_schedule` calls it.
- **Deep Agent** runs the workflow above, calls the custom tools, ranks candidates, and returns at most six volunteers with explanations.
- **`check_volunteer_schedule`** judges who can reach the client at the searched time. It calls Google Maps. It does not take a request id.
- **`search_volunteers`** runs the structured search, including the weekly availability check and an optional radius from the client's stored coordinates. It does not call Google.
- **`get_volunteer_details`** returns the public profile for volunteer ids the agent already holds. It does not call Google.
- **`get_volunteer_history`** is the remaining custom tool. It is not implemented yet.
- **Flask** validates the signed-in client, stores requests, and enforces status changes. The agent does not run SQL itself.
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
```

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
- Use the four custom MCP tools and the two external MCP services for matching. The schedule tool is the one that calls Google Maps.
- Keep the project architecture understandable and suitable for the limited project scope.