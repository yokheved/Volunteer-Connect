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

1. A client searches for volunteers with a category, a description of the request, and optionally a date, a timeslot, and a radius.
2. Flask stores a **matching request** with its own id and the authenticated client's id, and returns that id. Several matching requests can run at the same time.
3. The agent, in its own process, reads the queued matching request from the database.
4. The agent calls `search_volunteers` for the hard rules: category, radius, the whole timeslot inside the volunteer's weekly availability, and no overlap with an approved task. This step does not call Google.
5. The agent runs three rounds of semantic search over the candidates' vectors. Each round leaves out the vectors already found. Each found vector is attached to its volunteer, and volunteers are sorted by the average score of their vectors. A volunteer with no found vector has an average of 0.
6. Going down the sorted list, the agent calls `check_volunteer_schedule`, which uses Google Maps for travel time, until seven volunteers pass or the list ends. A volunteer with no found vector is skipped unless the agent would otherwise fall short of seven.
7. For each of those volunteers the LLM receives the three best matching texts with their scores, the scores of the other completed tasks, the About Me, the profile, and the schedule result. It may also use Tavily.
8. The LLM ranks them and writes a short explanation for each. When it received seven, it excludes exactly one and returns six. When it received fewer, it returns all of them. The explanation describes the kind of experience and never quotes names or details from earlier requests.
9. The result is checked and stored on the matching request. The screen shows three volunteers first. **Show More** reveals the others.
10. A volunteering request is created, with status `PENDING`, only after the client selects a volunteer and submits it.
11. The selected volunteer approves or rejects that request. The agent does not send email.

The limits (three rounds, twenty vectors per round, seven candidates, six results, three texts per volunteer) are named constants in `backend/agent/constants.py`.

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
- External services through MCP: Tavily for web search, and Google Maps for travel time. The schedule tool calls Google Maps. The LLM reads data only through the MCP tools and the retrieved texts.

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

Free-text information is embedded and stored in a vector database:

- The volunteer's About Me. It is required for every volunteer.
- Each completed volunteering task: its category and description.

Each stored entry keeps the vector, the original text, and metadata with the `volunteer_id`, the type (`about_me` or `completed_task`), and the category. A volunteer can have many entries. The About Me entry is replaced when the profile is saved. A task entry is added when the task becomes `COMPLETED`.

The agent process indexes from the domain events (`UserRegistered`, `UserProfileUpdated`, `VolunteerRequestCompleted`), so saving a profile or closing a task never waits for the vector database. If indexing fails, it is retried on the next round.

Embeddings come from the multilingual `bge-m3` model, run locally with Ollama. The vector database is PostgreSQL with pgvector on Supabase.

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
- `agent.log` — one matching request's steps, only when `AGENT_LOGGING` is `true`, `1`, or `yes`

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

- PostgreSQL with pgvector (Supabase)
- Embeddings with `bge-m3` through Ollama
- Semantic similarity search
- RAG

### AI

- Deep Agent (separate background matching process)
- Retrieval-Augmented Generation (RAG)
- AI-based volunteer matching

### External Services

External services can be accessed through **MCP (Model Context Protocol)**.

Two custom MCP tools are developed for the project: `search_volunteers` and `check_volunteer_schedule`. Tavily and Google Maps are external MCP services. They are not custom tools. Google Places Autocomplete in the web app is separate from these MCP tools.

### Development

- Git
- GitHub
- Markdown-based specification documents
- AI-assisted development workflow

---

## 🔧 MCP Tools

The project exposes two custom MCP tools from one MCP server. Semantic matching stays in the RAG layer. `check_volunteer_schedule` calls Google Maps for travel time.

```text
search_volunteers(client_id, category, date, timeslot, radius_km)
check_volunteer_schedule(date, timeslot, client_id, volunteer_id)
```

A separate profile tool or history tool is not needed. `search_volunteers` already returns each candidate's public profile, and the volunteer's About Me and completed tasks are in the vector database.

`search_volunteers` applies the hard rules. `date` (`YYYY-MM-DD`) and `timeslot` (`HH:MM-HH:MM`) are sent together or not at all; with them, only volunteers whose weekly availability covers the whole timeslot and who have no approved task overlapping it are returned. That needs no Google call. `check_volunteer_schedule` is called later, only for the best-ranked volunteers, for travel time.

Every volunteer has an About Me of at least 30 characters, and every volunteering request and matching request has a description of at least 30 characters, because semantic search works on these texts.

### Running the agent

The agent is a separate process. From the project folder in Command Prompt:

```text
run-agent.cmd
```

That starts Ollama, makes sure `bge-m3` and `qwen2.5:7b` are present, and keeps the worker running in the same window. Ctrl+C stops the worker and leaves the Ollama container running. The Flask backend must already be running if a matching request is going to be created. The script does not start Flask, the frontend, or `seed_demo.py`.

The same steps can still be run separately. From the `backend` folder:

```text
cd agent
docker compose up -d                 # Ollama, once per session
cd ..
.venv\Scripts\python.exe agent\scripts\seed_demo.py   # demo data, once
.venv\Scripts\python.exe agent\worker.py              # keep it running
```

The worker indexes new domain events into the vector database, then takes the oldest `QUEUED` matching request, runs it, and stores the result. It starts the MCP server itself over stdio. The LLM is set by `AGENT_LLM_MODEL` in `.env` (`ollama:qwen2.5:7b` by default, or for example `anthropic:claude-sonnet-5-5` with `ANTHROPIC_API_KEY`). Tavily is used only when `TAVILY_API_KEY` is set. Set `AGENT_LOGGING=true` to write each matching request's received fields, candidate ids, semantic scores, schedule checks, LLM ids, and final status to `backend/logs/agent.log`. The file does not store embeddings, retrieved texts, or secrets.

On a laptop without a dedicated GPU, a local 7B model takes a few minutes per matching request.

`search_volunteers` calls the existing volunteer search. `category` is optional. `date` (`YYYY-MM-DD`) and `start_time` (`HH:MM`) are sent together or not at all, and they only check the volunteer's declared weekly window. `radius_km` is optional, from 1 to 100. When it is present, the tool uses the client's stored coordinates and does not call Google. If those coordinates are missing, the tool returns an error and does not search. There is no request id and no coordinate argument. The call does not create or change a request.

Checking that the user exists and has the CLIENT role does not prove the caller is that client. When the Deep Agent is implemented, the backend must bind the tool call to the authenticated client and pass that client's id. This tool does not add that binding yet. Until then, the MCP server must not be exposed to unauthorized callers.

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
│   │   └── routes/
│   │
│   ├── agent/           # everything the agent process uses
│   │   ├── mcp_server.py, maps_client.py
│   │   ├── constants.py, ollama_client.py, worker.py
│   │   ├── rag/         # vector store and event-driven indexer
│   │   ├── matching/    # pipeline and LLM ranking
│   │   └── scripts/     # reindex and demo data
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

## ▶️ Start the system

Open three Command Prompt windows, in this order. Leave each window running.

1. Backend, from the project folder:

```text
cd backend
.venv\Scripts\python.exe run.py
```

2. Frontend, from the project folder:

```text
cd frontend
npm run dev
```

The app is at `http://localhost:5174`.

3. Agent, from the project folder:

```text
run-agent.cmd
```

---

## 👩‍💻 Authors

### [Yokheved Rose](mailto:yokheved.rose@gmail.com)
### [Yael Rosenbom](mailto:glick.yael3@gmail.com)
Developed as a final project for the **Software Engineering in the AI Era** course at the Jerusalem College of Technology (JCT).