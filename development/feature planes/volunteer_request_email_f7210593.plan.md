---
name: Volunteer request email
overview: Do not add volunteer email. The project docs do not define an email when a client creates a request, and they say the agent must not send email. The volunteer already sees the pending request on the volunteer dashboard.
todos:
  - id: no-email-feature
    content: Do not add volunteer email until the docs define it
    status: completed
isProject: false
---

# Volunteer request email

Do not implement this. `/docs` has no requirement to email a volunteer after `POST /api/requests`. The decision for now is to leave volunteer email out.

## What the docs say

- [docs/features.md](docs/features.md) Create Volunteering Request stores a `PENDING` request. It does not mention mail.
- [docs/features.md](docs/features.md) Volunteer Dashboard: the volunteer sees pending requests and can approve or reject them from `GET /api/volunteers/me/requests`.
- [docs/requirements.md](docs/requirements.md) and [docs/testing.md](docs/testing.md): the agent does not send email. The manual test says to verify that no email is sent by the agent.
- [docs/features.md](docs/features.md) Scope: advanced messaging is outside the project unless a course requirement adds it.
- An older approval plan listed email as out of scope. There is no SMTP setting in [backend/.env.example](backend/.env.example) and no mail code in the backend.

## Actors and operations

A CLIENT creates the request (`CreateVolunteerRequest`, command, event `VolunteerRequestCreated`). A VOLUNTEER reads it later (query). Sending mail would be a new side effect that is not specified: no recipient rule, no message text, no failure behavior, and no event.

## If a course requirement appears later

Add the rule to the docs first: who is emailed, the exact fields in the message, and what happens if sending fails. Then implement it inside the existing create-request command, after a successful commit, without letting a mail failure undo the saved request.
