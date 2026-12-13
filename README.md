# VolunteerConnect

VolunteerConnect is a smart volunteer coordination platform designed to connect people who need assistance with volunteers who are available, nearby, and interested in the relevant type of volunteering.

The system allows users to act as **clients**, **volunteers**, or both under a single account. Clients can search for suitable volunteers and send volunteering requests, while volunteers manage their interests and availability, approve or reject requests, and track their monthly volunteering goals.

An AI-based matching agent enhances the matching process by combining structured data such as availability, location, and volunteering categories with semantic information retrieved using RAG and a vector database.

---

## 🎯 Project Goals

The goal of VolunteerConnect is to simplify the process of finding suitable volunteers while providing volunteers with an organized way to manage their activities and track their contribution.

The system focuses on:

- Connecting clients with suitable volunteers
- Matching by volunteering category, availability, and location
- Managing volunteering requests and approvals
- Tracking completed volunteering hours
- Providing personalized dashboards
- Using AI and semantic search to improve volunteer matching

---

## 👥 User Roles

VolunteerConnect uses a single user account system with role-based functionality.

A user may have one or both of the following roles:

### Volunteer

A volunteer can:

- Update personal information such as name, phone number, and address
- Select preferred volunteering categories
- Define volunteering availability
- Write a short personal description about volunteering interests and experience
- Set a monthly volunteering-hours goal
- Receive volunteering requests from clients
- Approve or reject volunteering requests
- View upcoming volunteering activities
- Track completed volunteering hours

### Client

A client can:

- Update personal information
- Search for volunteers
- Filter volunteers by:
  - Volunteering category
  - Availability
  - Location
- View volunteer details
- Send a volunteering request
- Track pending and approved requests
- View upcoming volunteering activities

### Multiple Roles

A user does not need to create separate accounts in order to volunteer and request assistance.

For example:

```text
User
├── CLIENT
└── VOLUNTEER
```

Authorization and available functionality are determined according to the user's active roles.

---

## 📅 Volunteering Request Flow

A client searches for a suitable volunteer and sends a request containing:

- Volunteering category
- Date and time
- Location
- Expected duration
- Description

The request then follows the following lifecycle:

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

A volunteering activity is counted toward the volunteer's monthly goal only after it has been completed.

---

## 📊 Dashboards

### Volunteer Dashboard

The volunteer dashboard provides an overview of the volunteer's activity.

It includes:

- Monthly volunteering goal
- Completed volunteering hours
- Remaining hours
- Circular progress indicator
- Upcoming volunteering activity
- Volunteering schedule
- Pending requests requiring approval

Example:

```text
Monthly Goal

       12 / 20 hours
          ◯ 60%

8 hours remaining
```

### Client Dashboard

The client dashboard includes:

- Upcoming volunteering activity
- Pending requests
- Approved requests
- Completed volunteering activities
- Volunteering schedule

Summary cards provide a quick overview of the client's current requests.

---

## 🔎 Volunteer Search

Clients can search for volunteers based on structured criteria such as:

- Volunteering category
- Requested date and time
- Location

The system first filters volunteers according to these requirements.

Potential matches can then be evaluated by the AI matching process to provide more meaningful recommendations.

---

## 🤖 AI Volunteer Matching Agent

VolunteerConnect includes an independent Deep Agent that runs as a separate background process and is responsible for evaluating potential volunteer matches.

The agent processes volunteering requests and relevant volunteer information and evaluates the suitability of potential volunteers.

The Deep Agent manages the matching workflow as follows:

1. A client searches for volunteers and may include a date and start time.
2. Flask validates the search and gives the agent the authenticated client's id.
3. The agent calls `search_volunteers` for the structured filters.
4. When the search includes a date and start time, the agent calls `check_volunteer_schedule`.
5. That tool reads approved commitments and calls Google Maps MCP for the travel time from home or from the previous approved task.
6. The agent combines the structured search with the schedule result.
7. The agent uses semantic search, `get_volunteer_history`, `get_volunteer_details`, and Tavily when they help judge the candidates.
8. The agent returns at most six volunteers, with a short explanation for each.
9. The screen shows three volunteers first. **Show More** reveals the other three only when more than three were returned.
10. A volunteering request is created, with status `PENDING`, only after the client selects a volunteer and submits it.
11. The selected volunteer approves or rejects that request. The agent does not send email.

The matching process may consider:

1. Volunteer availability
2. Selected volunteering categories
3. Location and distance
4. Volunteer profile and interests
5. Relevant previous volunteering experience
6. Semantic similarity between the request and volunteer information

The agent can combine information from:

- The relational database
- A vector database using RAG
- External services through MCP: Tavily for web search, and Google Maps for travel time. The schedule tool calls Google Maps. The agent does not query the database directly.

A possible result:

```text
Volunteer Match Score: 91%

Availability:        ✓
Category Match:      ✓
Location:            ✓
Semantic Match:      High

Recommendation:
Highly suitable volunteer for this request.
```

---

## 🧠 RAG & Semantic Search

Structured information such as availability and categories is stored and queried using the relational database.

Free-text information can be embedded and stored in a vector database, including:

- Volunteer "About Me" descriptions
- Volunteering interests
- Relevant volunteering experience
- Descriptions of previous volunteering activities

Example volunteer description:

> I enjoy helping elderly people with shopping and errands. I have a car and previous volunteering experience assisting seniors.

A client request such as:

> I need someone to help me with grocery shopping.

can therefore be semantically matched with relevant volunteers even when the exact same keywords are not used.

The RAG layer provides relevant semantic context to the AI agent when evaluating a match.

---

## 🗄️ Data Model

The main entities include:

### Users

```text
users
-----
id
name
email
password_hash
phone
address
is_client
is_volunteer
monthly_hours_goal
about_me
```

### Volunteer Categories

```text
volunteer_categories
--------------------
volunteer_id
category
```

### Volunteer Availability

```text
availability
------------
id
volunteer_id
day_of_week
start_time
end_time
```

### Volunteering Requests

```text
volunteer_requests
------------------
id
client_id
volunteer_id
category
date
start_time
duration
location
description
status
created_at
```

Request status can be:

```text
PENDING
APPROVED
REJECTED
COMPLETED
```

---

## 🏗️ Architecture

The backend is implemented using **Flask** and organized according to **CQRS/MVC principles**.

### CQRS

Commands are responsible for operations that change the system state, such as:

- Create volunteering request
- Approve request
- Reject request
- Complete volunteering activity
- Update volunteer availability
- Update volunteering preferences

Queries are responsible for retrieving information, such as:

- Search volunteers
- Get volunteer details
- Get pending requests
- Get volunteer dashboard
- Get client dashboard

Example:

```text
                  Flask API
                      │
             ┌────────┴────────┐
             │                 │
          Commands           Queries
             │                 │
             ▼                 ▼
       Command Handlers    Query Handlers
             │                 │
             └────────┬────────┘
                      ▼
                  Database
```

### Logging

The Flask backend writes rotating files under `backend/logs/`:

- `access.log` — one line per HTTP request
- `app.log` — application messages
- `error.log` — errors and unhandled exceptions

These files are operational logs, not domain events.

---

## 📝 Event Sourcing

Important state-changing actions are represented as domain events.

Examples:

```text
UserRegistered
VolunteerProfileUpdated
AvailabilityUpdated
VolunteeringRequestCreated
VolunteeringRequestApproved
VolunteeringRequestRejected
VolunteeringCompleted
```

These events provide a history of important changes in the system and support the Event Sourcing architecture.

---

## 🔐 Authentication & Authorization

Users must authenticate before accessing protected system functionality.

Authentication is handled by the Flask backend.

Authorization is role-based:

```text
CLIENT
VOLUNTEER
CLIENT + VOLUNTEER
```

The same authenticated user can therefore access both client and volunteer functionality when both roles are enabled.

---

## 🛠️ Technology Stack

### Frontend

- React
- Vite
- JavaScript / TypeScript
- Responsive UI

### Backend

- Python
- Flask
- REST API
- CQRS / MVC architecture

### Database

- Microsoft SQL Server
- Cloud-hosted operational database (Somee.com)

### Vector Search

- PostgreSQL with pgvector or another compatible vector database
- Embeddings
- Semantic similarity search
- RAG

### AI

- Deep Agent (separate background matching process)
- Retrieval-Augmented Generation (RAG)
- AI-based volunteer matching

### External Services

External services can be accessed through **MCP (Model Context Protocol)**.

Four custom MCP tools are developed for the project: `search_volunteers`, `get_volunteer_details`, `check_volunteer_schedule`, and `get_volunteer_history`. Tavily and Google Maps are external MCP services. They are not custom tools. Google Places Autocomplete in the web app is separate from these MCP tools.

### Development

- Git
- GitHub
- Markdown-based specification documents
- AI-assisted development workflow

---

## 🔧 MCP Tools

The project exposes four custom MCP tools from one MCP server. Semantic matching stays in the RAG layer. `check_volunteer_schedule` calls Google Maps for travel time.

```text
search_volunteers(client_id, category, date, start_time, radius_km)
get_volunteer_details(client_id, volunteer_ids)
check_volunteer_schedule(date, timeslot, client_id, volunteer_id)
get_volunteer_history(...)
```

`search_volunteers` calls the existing volunteer search. `category` is optional. `date` (`YYYY-MM-DD`) and `start_time` (`HH:MM`) are sent together or not at all, and they only check the volunteer's declared weekly window. `radius_km` is optional, from 1 to 100. When it is present, the tool uses the client's stored coordinates and does not call Google. If those coordinates are missing, the tool returns an error and does not search. There is no request id and no coordinate argument. The call does not create or change a request.

Checking that the user exists and has the CLIENT role does not prove the caller is that client. When the Deep Agent is implemented, the backend must bind the tool call to the authenticated client and pass that client's id. This tool does not add that binding yet. Until then, the MCP server must not be exposed to unauthorized callers.

`get_volunteer_details` returns the public profile for one or more volunteer ids the agent already holds, mainly from semantic search. It reuses the query behind `GET /api/volunteers/{volunteer_id}`: name, city and country, categories, About Me, and weekly availability, with no email, phone, street, Place ID, or coordinates. Profiles follow the order of `volunteer_ids`, and a repeated id is returned once. An empty list, or an id that is missing or not a volunteer, fails the call. The same client binding note applies as for `search_volunteers`.

`get_volunteer_history` returns completed tasks, categories, relevant experience, and participation statistics from existing records.

`check_volunteer_schedule` runs during search, before a volunteering request exists. Each call names the date, the timeslot (`HH:MM-HH:MM`), the client, and the volunteer. There is no shared client id and no request id. The place is the client's saved Place ID. The tool rejects a timeslot that overlaps one of that volunteer's approved tasks. When another approved task ends just before the slot, it calls Google Maps for the drive from that task to the client and rejects the slot if the drive runs into the earlier finish. When another approved task starts just after the slot, it calls Google Maps for the drive from the client to that task and rejects the slot if the drive runs into the later start. A missing travel time is not treated as zero. The tool does not create or change a request.

To try it in the MCP Inspector, from the `backend` folder with the virtualenv active:

```text
mcp dev agent/mcp_server.py
```

Connect the **uv** server and call `check_volunteer_schedule` with a date, a timeslot, a client id, and a volunteer id. A live call also needs `GOOGLE_MAPS_MCP_API_KEY`. Automated tests use a fake travel time and do not call Google.

**Tavily** is an external web-search MCP service. The agent uses it when matching needs up-to-date outside information. It is not a custom tool.

**Google Maps** is Google's MCP service at `https://mapstools.googleapis.com/mcp`. `check_volunteer_schedule` calls `compute_routes` with stored Place IDs. Results are distance and estimated driving duration, not live traffic. The API key is `GOOGLE_MAPS_MCP_API_KEY`. Google's current Essentials list includes 10,000 free requests per month, then usage-based billing. Confirm the current price before a deployment that may exceed that cap.

---

## 📁 Proposed Project Structure

```text
VolunteerConnect/
│
├── backend/
│   ├── app/
│   │   ├── commands/
│   │   ├── queries/
│   │   ├── models/
│   │   ├── services/
│   │   ├── agents/
│   │   ├── rag/
│   │   └── routes/
│   │
│   ├── tests/
│   └── requirements.txt
│
├── frontend/
│   ├── src/
│   │   ├── components/
│   │   ├── pages/
│   │   ├── services/
│   │   └── hooks/
│   └── package.json
│
├── docs/
│   ├── requirements.md
│   ├── architecture.md
│   ├── database.md
│   ├── api.md
│   └── testing.md
│
├── skills/
├── rules/
│
└── README.md
```

---

## 🚀 Main Features

- User registration and authentication
- Client and volunteer roles
- Multiple roles per account
- Volunteer profiles
- Volunteering categories
- Volunteer availability management
- Volunteer search and filtering
- Volunteering request creation
- Request approval/rejection
- Volunteering schedule
- Monthly volunteering goal tracking
- Client dashboard
- Volunteer dashboard
- AI volunteer matching
- Semantic search
- RAG
- Vector database integration
- MCP tools
- CQRS/MVC architecture
- Event Sourcing

---

## 📌 Project Status

🚧 Currently under development.

### Our Workflow

        ┌── Plan Agent ───────────┐
        │   plans the feature     │
        └────────────┬────────────┘
                     ↓
        ┌── Build Agent ──────────┐
        │   implements feature    │
        │   using the Skill       │
        └────────────┬────────────┘
                     ↓
             Code Review Agent
                     ↓
              Review findings
                     ↓
                    YOU
          accept / reject / modify
                     ↓
          Original Build Agent
             implements fixes
                     ↓
                  Tests
                     ↓
              Debug Agent
          investigates failures
          and fixes actual bugs
                     ↓
                  Tests
                     ↓
               Final Review
                     ↓
                  Commit

---

## 👩‍💻 Authors

### [Yokheved Rose](mailto:yokheved.rose@gmail.com)
### [Yael Rosenbom](mailto:glick.yael3@gmail.com)
Developed as a final project for the **Software Engineering in the AI Era** course at the Jerusalem College of Technology (JCT).