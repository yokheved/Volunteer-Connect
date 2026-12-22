"""Adds demo clients, volunteers and completed tasks, then indexes them into the RAG.

Run from backend:  .venv\\Scripts\\python.exe agent\\scripts\\seed_demo.py

Users go through the app's commands, so each change records its domain event.
A second run skips seed users that already exist. Nothing is deleted.
"""

import json
import sys
from datetime import date, datetime, time, timedelta
from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parents[2]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from agent.constants import SEED_EMAIL_DOMAIN
from agent.scripts.seed_data import CITIES, CLIENTS, SEED_PASSWORD, VOLUNTEERS
from app.commands.close_ended_requests import SYSTEM, status_event
from app.commands.register_user import RegisterUser
from app.commands.update_user_profile import UpdateUserProfile
from app.commands.update_volunteer_availability import UpdateVolunteerAvailability
from app.commands.update_volunteer_categories import UpdateVolunteerCategories
from app.models.domain_event import DomainEvent
from app.models.volunteer_request import APPROVED, COMPLETED, PENDING, VolunteerRequest
from app.persistence.event_repository import EventRepository
from app.persistence.request_repository import RequestRepository
from app.persistence.session import commit, flush, rollback
from app.persistence.user_repository import UserRepository
from app.services import request_time

# Seed requests look as if they were sent a few days before the activity.
DAYS_BEFORE_ACTIVITY_CREATED = 3


def seed_email(key: str) -> str:
    return f"{key}@{SEED_EMAIL_DOMAIN}"


def run_seed(store, embed, today: date | None = None) -> dict:
    """Adds the demo data and indexes new domain events. Returns the counts."""
    from agent.rag.indexer import index_new_events

    today = today or request_time.now().date()
    users = UserRepository()
    counts = {
        "clients_created": 0,
        "volunteers_created": 0,
        "volunteers_skipped": 0,
        "tasks_created": 0,
    }

    clients_by_city: dict[str, list] = {}
    for index, (key, name, city, street, offset) in enumerate(CLIENTS):
        client = users.get_by_email(seed_email(key))
        if client is None:
            client = RegisterUser().execute(
                _registration(key, name, city, street, offset, index, ["CLIENT"])
            )
            counts["clients_created"] += 1
        clients_by_city.setdefault(city, []).append(client)

    for index, volunteer in enumerate(VOLUNTEERS, start=len(CLIENTS)):
        if users.get_by_email(seed_email(volunteer["key"])) is not None:
            counts["volunteers_skipped"] += 1
            continue
        user = _create_volunteer(volunteer, index)
        counts["volunteers_created"] += 1
        counts["tasks_created"] += _create_completed_tasks(
            user, volunteer["tasks"], clients_by_city[volunteer["city"]], today
        )

    counts["entries_indexed"] = index_new_events(store, embed)
    return counts


def _location(city: str, street: str, offset: tuple[float, float]) -> dict:
    base = CITIES[city]
    return {
        "address": f"{street}, {base['address']}",
        "google_place_id": base["google_place_id"],
        "latitude": round(base["latitude"] + offset[0], 6),
        "longitude": round(base["longitude"] + offset[1], 6),
    }


def _phone(index: int) -> str:
    return f"05{index:08d}"


def _registration(key, name, city, street, offset, index, roles) -> dict:
    return {
        "name": name,
        "email": seed_email(key),
        "password": SEED_PASSWORD,
        "confirm_password": SEED_PASSWORD,
        "phone": _phone(index),
        "roles": roles,
        **_location(city, street, offset),
    }


def _create_volunteer(volunteer: dict, index: int):
    registration = _registration(
        volunteer["key"],
        volunteer["name"],
        volunteer["city"],
        volunteer["street"],
        volunteer["offset"],
        index,
        ["VOLUNTEER"],
    )
    user = RegisterUser().execute({**registration, "about_me": volunteer["about_me"]})

    if volunteer.get("monthly_hours_goal"):
        UpdateUserProfile().execute(
            user.id,
            {
                "current_password": SEED_PASSWORD,
                "name": registration["name"],
                "phone": registration["phone"],
                "roles": ["VOLUNTEER"],
                "address": registration["address"],
                "google_place_id": registration["google_place_id"],
                "latitude": registration["latitude"],
                "longitude": registration["longitude"],
                "monthly_hours_goal": volunteer["monthly_hours_goal"],
            },
        )

    UpdateVolunteerCategories().execute(user.id, {"categories": volunteer["categories"]})
    UpdateVolunteerAvailability().execute(
        user.id,
        {
            "availability": [
                {"day_of_week": day, "start_time": start, "end_time": end}
                for day, start, end in volunteer["availability"]
            ]
        },
    )
    return user


def _create_completed_tasks(volunteer, tasks, city_clients, today: date) -> int:
    """Past requests are stored as COMPLETED with the events the app records.

    The app cannot create and approve a request whose time has passed, so the
    history is written here directly.
    """
    requests = RequestRepository()
    events = EventRepository()
    created = 0
    try:
        for number, (category, days_ago, start, duration, description) in enumerate(tasks):
            client = city_clients[number % len(city_clients)]
            day = today - timedelta(days=days_ago)
            hour, minute = start.split(":")
            request = VolunteerRequest(
                client_id=client.id,
                volunteer_id=volunteer.id,
                category=category,
                date=day,
                start_time=time(int(hour), int(minute)),
                duration=duration,
                location=client.address,
                google_place_id=client.google_place_id,
                latitude=client.latitude,
                longitude=client.longitude,
                location_cached_at=client.location_cached_at,
                description=description,
                status=PENDING,
                created_at=datetime.combine(
                    day - timedelta(days=DAYS_BEFORE_ACTIVITY_CREATED), time(12, 0)
                ),
            )
            requests.add(request)
            flush()
            events.add(_created_event(request))
            events.add(status_event(request, PENDING, APPROVED, volunteer.id))
            events.add(status_event(request, APPROVED, COMPLETED, SYSTEM))
            request.status = COMPLETED
            created += 1
        commit()
    except Exception:
        rollback()
        raise
    return created


def _created_event(request: VolunteerRequest) -> DomainEvent:
    return DomainEvent(
        aggregate_type="VolunteerRequest",
        aggregate_id=request.id,
        event_type="VolunteerRequestCreated",
        event_data=json.dumps(
            {
                "request_id": request.id,
                "client_id": request.client_id,
                "volunteer_id": request.volunteer_id,
                "category": request.category,
                "date": request.date.isoformat(),
                "start_time": request.start_time.strftime("%H:%M"),
                "duration": request.duration,
                "location": request.location,
                "google_place_id": request.google_place_id,
                "status": PENDING,
            }
        ),
    )


def main() -> None:
    from agent.ollama_client import embed
    from agent.rag.schema import connect, ensure_vector_schema
    from agent.rag.vector_store import VectorStore
    from app import create_app

    application = create_app()
    with application.app_context():
        connection = connect()
        try:
            ensure_vector_schema(connection)
            connection.commit()
            counts = run_seed(VectorStore(connection), embed)
        finally:
            connection.close()

    print(f"Clients created:        {counts['clients_created']}")
    print(f"Volunteers created:     {counts['volunteers_created']}")
    print(f"Volunteers skipped:     {counts['volunteers_skipped']} (already existed)")
    print(f"Completed tasks:        {counts['tasks_created']}")
    print(f"Vector entries changed: {counts['entries_indexed']}")
    print(f"Log in as any seed user, e.g. {seed_email(VOLUNTEERS[0]['key'])}, "
          f"password {SEED_PASSWORD}")


if __name__ == "__main__":
    main()
