# Data Model

## Overview

VolunteerConnect uses a relational database for structured application data.

The main entities are:

```text
User
VolunteerCategory
Availability
VolunteerRequest
DomainEvent
```

AI matching adds a `matching_requests` table here, and the vector entries live in a separate vector database (see below).

---

# User

The `User` entity represents every registered user in the system.

A single account may act as:

- CLIENT
- VOLUNTEER
- both CLIENT and VOLUNTEER

```text
users
------------------------
id
name
email
password_hash
phone
address
google_place_id
latitude
longitude
location_cached_at
is_client
is_volunteer
monthly_hours_goal
about_me
created_at
```

## Fields

| Field | Description |
|---|---|
| id | Unique user identifier |
| name | User's display name |
| email | Login email |
| password_hash | Secure password hash |
| phone | User phone number |
| address | String Human-readable address selected through Google Maps Places Autocomplete |
| google_place_id | String Google Maps Place ID identifying the selected location. Stored permanently. |
| latitude | Decimal Geographic latitude of the selected location |
| longitude | Decimal Geographic longitude of the selected location |
| location_cached_at | Timestamp when latitude and longitude were last stored |
| is_client | Indicates CLIENT role |
| is_volunteer | Indicates VOLUNTEER role |
| monthly_hours_goal | Monthly volunteering goal |
| about_me | Free-text volunteer description |
| created_at | Account creation timestamp |

`monthly_hours_goal` and `about_me` are mainly relevant when the user has the VOLUNTEER role. `about_me` is required for every volunteer, at least 30 characters, because it is the volunteer's main entry in the vector database. A volunteering request `description` is also at least 30 characters.

**Location rules:**

- Users select their address through Google Maps Places Autocomplete.
- The Google Place ID identifies the selected location.
- Latitude and longitude are used for geographic distance calculations.
- When a user changes their address, the associated location information must be updated consistently.
- The location information is shared across all roles of the same User.
- Location changes should be reflected in the system's Event Sourcing mechanism.

**Google Maps data policy:** Place IDs may be stored permanently. `address` is the formatted address the user confirmed for that account; it is not a shared geocoding cache. `latitude` and `longitude` are stored with `location_cached_at`. Google's current Places terms allow coordinates to be cached for 30 consecutive calendar days, after which they must be deleted. A later schedule check may send the stored Place ID to Google Maps. `check_volunteer_schedule` makes that call. This profile feature only records the timestamp; it does not refresh coordinates or call that MCP service. Do not draw these coordinates on a non-Google map. Showing the formatted address as text is allowed.

---

# VolunteerCategory

This table stores the volunteering categories selected by each volunteer.

```text
volunteer_categories
------------------------
volunteer_id
category
```

Examples of categories:

```text
Elderly Assistance
Transportation
Shopping
Tutoring
Technical Help
Childcare Support
Cooking
Cleaning
```

The allowed category list is those eight strings.

A volunteer may select multiple categories.

Example:

```text
Volunteer 14
├── Transportation
├── Shopping
└── Elderly Assistance
```

`volunteer_id` references:

```text
users.id
```

---

# Availability

The `Availability` entity represents the recurring times during which a volunteer is available.

```text
availability
------------------------
id
volunteer_id
day_of_week
start_time
end_time
```

## Fields

| Field | Description |
|---|---|
| id | Availability record identifier |
| volunteer_id | Volunteer user |
| day_of_week | Day of week |
| start_time | Start of available time |
| end_time | End of available time |

Example:

```text
volunteer_id: 14
day_of_week: MONDAY
start_time: 09:00
end_time: 13:00
```

A volunteer may have multiple availability records.

---

# VolunteerRequest

The `VolunteerRequest` entity represents a request sent by a client to a volunteer.

```text
volunteer_requests
------------------------
id
client_id
volunteer_id
category
date
start_time
duration
location
google_place_id
latitude
longitude
location_cached_at
description
status
created_at
```

## Fields

| Field | Description |
|---|---|
| id | Unique request identifier |
| client_id | User requesting assistance |
| volunteer_id | Requested volunteer |
| category | Volunteering category |
| date | Requested date |
| start_time | Starting time |
| duration | Expected duration |
| location | Task location (formatted address chosen by the client; defaults to their profile address) |
| google_place_id | Place id of the task location |
| latitude | Latitude of the task location |
| longitude | Longitude of the task location |
| location_cached_at | When the coordinates were stored; copied from the client when the profile place is used |
| description | Free-text task description |
| status | Current request state |
| created_at | Request creation timestamp |

`client_id` and `volunteer_id` both reference:

```text
users.id
```

The task location is a place the client picks through Google Places when creating the request. The form starts with the client's profile address, which the client can change. If the body omits the location, `location`, `google_place_id`, `latitude`, `longitude`, and `location_cached_at` are copied from the client's profile.

---

# Volunteer Request Status

A volunteering request has one of the following states:

```text
PENDING
APPROVED
REJECTED
COMPLETED
```

The normal lifecycle is:

```text
PENDING
   │
   ├───────────────┐
   ▼               ▼
APPROVED         REJECTED
   │
   ▼
COMPLETED
```

A newly created request starts as:

```text
PENDING
```

The assigned volunteer may change it to:

```text
APPROVED
```

or:

```text
REJECTED
```

An approved request becomes:

```text
COMPLETED
```

automatically once its end time (`date + start_time + duration`) has passed. A `PENDING` request whose start time has passed becomes `REJECTED` automatically, because the volunteer did not answer in time. The server makes these changes when requests are read, and writes the matching event with `acted_by: "SYSTEM"`. There is no manual complete action.

Completed duration contributes to the volunteer's monthly-hours progress.

---

# Domain Events

The project uses Event Sourcing for important state-changing actions.

A domain event record may contain:

```text
domain_events
------------------------
id
aggregate_type
aggregate_id
event_type
event_data
created_at
```

## Fields

| Field | Description |
|---|---|
| id | Event identifier |
| aggregate_type | Type of domain entity |
| aggregate_id | Entity affected by the event |
| event_type | Name of the event |
| event_data | Event-specific data |
| created_at | Event creation timestamp |

`event_data` may be stored as JSON.

Example:

```json
{
  "request_id": 27,
  "client_id": 4,
  "volunteer_id": 14,
  "status": "PENDING"
}
```

Possible event types include:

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

---

# AI Matching Results

Each search creates a **matching request**. The agent process reads it, works on it, and writes the result back to the same row. Matching happens before a volunteering request exists, so a matching request is not linked to one.

```text
matching_requests
------------------------
id
client_id
category
description
date
start_time
duration
radius_km
status
result
error
created_at
updated_at
```

## Fields

| Field | Description |
|---|---|
| id | Matching request identifier; the frontend polls by this id |
| client_id | The authenticated client who searched |
| category, description | What the client needs; the description is the semantic query |
| date, start_time, duration | Optional timeslot |
| radius_km | Optional radius |
| status | `QUEUED`, `PROCESSING`, `DONE`, or `FAILED` |
| result | JSON list of at most six volunteers, each with `volunteer_id`, `score`, and `explanation`, best first |
| error | Why the request failed, when `status` is `FAILED` |
| created_at, updated_at | Timestamps |

The status values are different from a volunteering request's `PENDING`, so the two are not confused. The agent claims a request with a conditional update from `QUEUED` to `PROCESSING`. The events are `MatchingRequested` (created), `MatchingStarted` (claimed), `MatchingCompleted` and `MatchingFailed`.

Travel times are obtained by `check_volunteer_schedule` from Google Maps when the tool runs. They are not stored as columns. The explanation can mention the travel result.

---

# Vector Data

Semantic text is stored in the vector database rather than directly replacing relational data.

The vector database (PostgreSQL with pgvector on Supabase) holds two kinds of entries for each volunteer: the About Me, and one entry per completed task.

```text
volunteer_embeddings
------------------------
id             text   'vol-14-about' or 'vol-14-task-31'
volunteer_id   int    reference to users.id
type           text   'about_me' or 'completed_task'
category       text   task category; empty for about_me
content        text   the original text
embedding      vector(1024)
```

```text
index_cursor
------------------------
name           text   'domain_events'
last_event_id  int    the last domain event that was indexed
```

The agent process fills these tables from domain events (`UserRegistered`, `UserProfileUpdated`, `VolunteerRequestCompleted`). The About Me entry is replaced on each save; task entries are added. Volunteering request descriptions are not stored; a new request description is embedded only as the search query.

The relational database remains the source of structured application information.

The vector database is used only for semantic retrieval.

---

# Relationships

```text
                    User
                ┌────┴────┐
                │         │
             Client    Volunteer
                │         │
                │         ├──────── VolunteerCategory
                │         │
                │         └──────── Availability
                │
                ├──────── VolunteerRequest ─────── Volunteer
                │
                └──────── MatchingRequest
```

More explicitly:

```text
User 1 ─── N VolunteerCategory

User 1 ─── N Availability

User(client) 1 ─── N VolunteerRequest

User(volunteer) 1 ─── N VolunteerRequest

User(client) 1 ─── N MatchingRequest
```

---

# Data Separation

VolunteerConnect uses two types of storage.

## Relational Database

Used for:

- Users
- Authentication-related data
- Roles
- Availability
- Categories
- Requests
- Status
- Event history
- Matching requests and their results

## Vector Database

Used for:

- Embeddings
- Semantic similarity
- RAG retrieval

The same information does not need to be fully duplicated in both systems.

The vector database stores only the text and metadata required for semantic search.

---

# Current Hosting Decision

The main cloud operational database is Microsoft SQL Server hosted using Somee.com.

The vector database is PostgreSQL with pgvector on Supabase, separate from Somee because SQL Server on Somee has no vector search.