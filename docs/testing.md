# Testing Strategy

## Overview

VolunteerConnect will include automated tests for the main application workflows.

Testing focuses primarily on:

- Authentication
- Authorization
- Business rules
- CQRS handlers
- Request lifecycle
- Database operations
- AI integration boundaries

The goal is to test important behavior without creating unnecessary testing complexity for the scope of the project.

---

# Backend Testing

Backend tests will be written using Python testing tools compatible with Flask.

The tests should verify both successful operations and important failure cases.

---

# Authentication Tests

Test scenarios include:

```text
Register valid user
Reject duplicate email
Login with valid credentials
Reject invalid credentials
Access protected endpoint without authentication
```

---

# Role Authorization Tests

The system supports:

```text
CLIENT
VOLUNTEER
CLIENT + VOLUNTEER
```

Important tests include:

```text
CLIENT can search volunteers
CLIENT can create request
CLIENT cannot approve request

VOLUNTEER can manage availability
VOLUNTEER can approve assigned request
VOLUNTEER cannot approve another volunteer's request

User with both roles can access both feature sets
```

---

# Volunteer Request Tests

The request lifecycle is:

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

Tests should verify valid transitions:

```text
PENDING → APPROVED
PENDING → REJECTED
APPROVED → COMPLETED
```

Tests should also verify that invalid transitions are rejected.

Examples:

```text
REJECTED → COMPLETED     ✗
COMPLETED → APPROVED     ✗
PENDING → COMPLETED      ✗
```

---

# Command Tests

Important command handlers should be tested independently where practical.

Examples:

```text
RegisterUserCommand
UpdateVolunteerAvailabilityCommand
CreateVolunteerRequestCommand
ApproveVolunteerRequestCommand
RejectVolunteerRequestCommand
CompleteVolunteerRequestCommand
```

A command test should verify:

1. Input is validated.
2. Correct state change occurs.
3. Appropriate domain event is generated when required.

---

# Query Tests

Important query handlers include:

```text
SearchVolunteersQuery
GetVolunteerDetails
GetVolunteer
ListVolunteerRequests
ListClientRequests
GetPendingRequestsQuery
```

Query tests should verify that:

- Correct records are returned.
- Unauthorized information is not returned.
- Filters work correctly.
- Queries do not modify application state.

---

# Event Sourcing Tests

Important state-changing actions should create the expected domain events.

Example:

```text
CreateVolunteerRequest
        │
        ▼
VolunteerRequestCreated
```

Approving the request should produce:

```text
VolunteerRequestApproved
```

Completing the request should produce:

```text
VolunteerRequestCompleted
```

Tests should verify that event information references the correct domain entity.

---

# Monthly Goal Tests

Completed volunteering hours are used to calculate monthly progress.

Example:

```text
Monthly Goal:       20
Completed Requests: 12 hours
Remaining:           8 hours
Progress:           60%
```

Only `COMPLETED` volunteering activities should contribute to completed hours.

Pending, approved, and rejected requests should not count toward the completed-hours total.

Implemented in `backend/tests/test_volunteer_me.py`:

```text
Only COMPLETED requests of the requested month count
Another volunteer's hours do not count
An APPROVED request whose end time passed is completed and counted
Goal 20, completed 12 → remaining 8, progress 60
Completed above the goal → remaining 0, progress 100
No goal → remaining and progress are null
Bad month format → 400
GET /api/volunteers/me/requests returns only requests where the caller is the volunteer
status, from and to filters; bad values → 400
```

Implemented in `backend/tests/test_client_me.py`:

```text
GET /api/clients/me/requests requires the CLIENT role
Only requests the caller sent as a client; not requests sent to them as a volunteer
volunteer_name is returned; email and phone are not
status, from and to filters; bad values → 400
Ended APPROVED requests are returned as COMPLETED, expired PENDING as REJECTED
```

---

# Volunteer Search Tests

Structured volunteer search should test:

- Category filtering
- Availability filtering
- Location-related filtering
- Multiple filters together
- No matching volunteers

Example:

```text
Requested category: Shopping
Requested time: Monday 10:00

Volunteer A:
Shopping ✓
Monday 09:00–13:00 ✓

Volunteer B:
Shopping ✓
Monday 14:00–18:00 ✗
```

Only Volunteer A should pass the availability filter.

## Volunteer Profile Tests

Implemented in `backend/tests/test_volunteer_details.py`:

```text
A client gets the public profile: city and country, categories, availability, About Me
No email, phone, street, coordinates, Place ID or monthly goal
The profile equals the volunteer's item in the search results
Volunteer-only caller → 403, no token → 401
Unknown id or a client-only user → 404
A user with both roles can open a profile
```

---

# RAG Tests

RAG tests should verify that semantic retrieval can identify relevant volunteer information.

Example:

```text
Request:
Help an elderly person with grocery shopping.

Volunteer profile:
I regularly assist senior citizens with errands.
```

The system should be capable of retrieving the volunteer profile as semantically relevant.

Testing does not require an exact AI response string.

The important behavior is that relevant information is retrieved and supplied to the matching process.

Automated RAG tests use a fake embedder and a fake vector store, so they need neither Ollama nor Supabase. They should verify that:

- Every stored entry carries its `volunteer_id`, type, and category.
- A `UserRegistered` or `UserProfileUpdated` event with About Me replaces `vol-{id}-about`.
- A `VolunteerRequestCompleted` event adds `vol-{id}-task-{request_id}`.
- When indexing fails, the last indexed event does not move, and the event is indexed on the next round.
- A search returns only entries of the given candidates and leaves out the excluded entries.

---

# Deep Agent Tests

The Deep Agent should be tested at the workflow level.

Automated agent tests use fake MCP tools, a fake embedder, and a fake LLM. A matching test can verify that the agent:

1. Claims a `QUEUED` matching request, and two workers never claim the same one.
2. Calls `search_volunteers` with the client and the search parameters, and returns "no matches" when it finds nobody.
3. Runs three semantic rounds, each leaving out the entries already found, and stops early when a round returns nothing.
4. Sorts volunteers by the average score of their entries, with 0 for a volunteer with no entry.
5. Calls `check_volunteer_schedule` down the sorted list and stops when seven pass or the list ends. A volunteer with no entry is not checked while enough others remain, and is checked when the agent would otherwise fall short.
6. Sends the LLM, for each volunteer, the three best entries, the scores of the other completed tasks, the About Me, the profile, and the schedule result.
7. Accepts an LLM answer only with ids that were sent, no duplicates, six results when seven were sent, and all of them when fewer were sent. An answer that excludes more than one, or excludes when fewer than seven were sent, fails the matching request.
8. Does not create, approve, or reject a volunteering request and does not send email.

AI-generated wording should not be tested using exact string equality.

Tests should focus on expected structure and workflow behavior.

---

# MCP Tool Tests

## search_volunteers

Tests should verify that the tool takes `client_id` and optional `category`, `date`, `timeslot`, and `radius_km`. It does not take a request id, a shared client id, or coordinates. With a date and timeslot, a volunteer whose window covers only part of the timeslot, or who has an approved task overlapping it, is left out. A date without a timeslot, a timeslot without a date, and a badly formed timeslot are tool errors.

An unfiltered search returns the volunteers and leaves out a client who is also a volunteer. A missing user is not found. A user without the CLIENT role is rejected. Filters that match nobody return an empty list. Results omit email, phone, street, Place ID, and coordinates.

`radius_km` is passed to the existing search with the client's stored coordinates. A radius outside 1–100 is rejected. A radius with no stored coordinates returns an error and does not search. The call does not record a domain event.

`date` and `timeslot` keep only volunteers whose availability covers the whole timeslot and who have no overlapping approved task. The MCP server stays closed to other callers.

## check_volunteer_schedule

Tests should verify that the tool takes `date`, `timeslot`, `client_id`, and `volunteer_id`, and that it does not require a request id or a shared client id.

A timeslot outside weekly availability, or overlapping an approved task, is rejected before any travel lookup. Travel from the previous approved task to the client, and from the client to the next approved task, comes from an injected function in automated tests. A missing travel time is not treated as zero minutes. The tool does not change request status and does not record a domain event.

Google Maps is not called from automated tests. A manual Inspector check runs `mcp dev agent/mcp_server.py` from `backend`, connects the server, and calls the tool with a date, a timeslot, a client id, and a volunteer id. That call needs `GOOGLE_MAPS_MCP_API_KEY`.

---

## Google Maps and Tavily

Automated tests should mock both external MCP services. The schedule tool's travel time is injected in tests. Tests should not call Google or Tavily on every run.

---

# API Tests

Important REST endpoints should be tested using the Flask test client.

Example scenarios:

```text
POST /api/auth/register
POST /api/auth/login

GET /api/volunteers
POST /api/requests

POST /api/requests/{id}/approve
POST /api/requests/{id}/reject

GET /api/volunteers/me
GET /api/volunteers/me/requests
GET /api/clients/me/requests
```

Tests should verify:

- HTTP status code
- Response structure
- Database state
- Authorization

---

# Frontend Testing

Frontend testing will focus on important user flows rather than exhaustive UI testing.

Important flows include:

```text
Login
Volunteer search
Create volunteering request
Approve/reject request
Dashboard display
Matching results, including Show More when more than three matches exist
```

The exact frontend testing tools will be selected during implementation if required.

---

# Manual End-to-End Test

Before final submission, the complete workflow should be tested manually.

Example scenario:

```text
1. Register Volunteer A.

2. Volunteer A:
   - selects categories
   - defines availability
   - writes About Me
   - defines monthly goal

3. Register Client B.

4. Client B:
   - searches for a volunteer
   - views Volunteer A
   - creates a volunteering request

5. Verify:
   - request status = PENDING
   - agent can evaluate the match
   - matching result is stored
   - no email is sent by the agent

6. Volunteer A:
   - views pending request
   - approves request

7. Verify:
   - status = APPROVED

8. Complete the volunteering activity.

9. Verify:
   - status = COMPLETED
   - volunteer dashboard hours are updated
   - monthly progress is updated
```

This scenario covers the primary business flow of VolunteerConnect.

---

# Testing Scope

The project prioritizes tests for important business rules and architectural requirements.

The testing strategy intentionally avoids excessive test infrastructure that would add complexity without improving the educational goals of the project.