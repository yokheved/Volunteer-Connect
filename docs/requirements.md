# System Requirements

## Roles
- CLIENT
- VOLUNTEER
- A user may have one or both roles.

## Authentication
- Register
- Login
- Logout

## Volunteer
- Update profile
- Select volunteering categories
- Define availability
- Define monthly volunteering-hours goal
- View dashboard
- Approve/reject volunteering requests

## Client
- Update profile
- Search volunteers
- View volunteer details
- Send volunteering request
- View dashboard

## Volunteer Request
Status:
- PENDING
- APPROVED
- REJECTED
- COMPLETED

## AI matching
- A background Deep Agent ranks eligible volunteers during search and returns at most six, highest score first.
- The agent uses RAG, the two custom MCP tools `search_volunteers` and `check_volunteer_schedule`, and Tavily when needed.
- Every volunteer has an About Me. About Me and completed tasks are stored in the vector database with the volunteer id.
- Each search creates a matching request with its own id, so several searches can run at the same time.
- The hard rules (category, radius, timeslot within availability, no overlapping approved task) run before semantic search. The Google Maps travel check runs after semantic ranking, until seven volunteers pass.
- The LLM receives at most seven volunteers. It excludes exactly one when it received seven, and none when it received fewer.
- Explanations never quote names or details from earlier requests.
- `check_volunteer_schedule` runs during search, before a request exists. Each call passes the date, timeslot, client id, and volunteer id. It calls Google Maps for travel time. It does not take a request id.
- The agent returns at most six volunteers. It does not approve or reject requests and does not send email.
- The client UI shows the first three volunteers, then **Show More** for any remaining volunteers.
- A volunteering request is created only after the client selects a volunteer.

## Non-functional
- The backend writes request, application, and error logs to rotating files.
- Passwords and tokens are not written to those logs.