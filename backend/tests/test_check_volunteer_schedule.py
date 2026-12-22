from datetime import date, datetime, time

import pytest

from app.errors import NotFoundError, ValidationError
from app.extensions import db
from app.models.availability import Availability
from app.models.domain_event import DomainEvent
from app.models.user import User
from app.models.volunteer_request import APPROVED, PENDING, VolunteerRequest
from app.queries.check_volunteer_schedule import (
    CheckVolunteerSchedule,
    TravelRouteMissing,
    TravelTimeUnavailable,
)
from app.services.availability_match import weekday_name
from tests.place_data import FIXTURE_PLACE, OTHER_PLACE

HOME = OTHER_PLACE["google_place_id"]
CLIENT_PLACE = FIXTURE_PLACE["google_place_id"]
PREVIOUS = "ChIJ-previous-task"
NEXT = "ChIJ-next-task"
DAY = date(2026, 12, 6)
WHEN = {"date": "2026-12-06", "timeslot": "10:00-12:00"}

CLIENT = {
    "name": "Schedule Client",
    "email": "schedule-client@example.com",
    "password": "password",
    "confirm_password": "password",
    "phone": "0500000401",
    "roles": ["CLIENT"],
    **FIXTURE_PLACE,
}

VOLUNTEER = {
    "name": "Schedule Volunteer",
    "email": "schedule-volunteer@example.com",
    "password": "password",
    "confirm_password": "password",
    "phone": "0500000402",
    "roles": ["VOLUNTEER"],
    "about_me": "I enjoy helping people in my neighborhood with everyday tasks.",
    **OTHER_PLACE,
}


class Trips:
    def __init__(self, minutes=20, error=None):
        self.calls = []
        self.minutes = minutes
        self.error = error

    def __call__(self, origin, destination):
        self.calls.append((origin, destination))
        if self.error is not None:
            raise self.error
        if isinstance(self.minutes, dict):
            return self.minutes[(origin, destination)]
        return self.minutes


def _register(client, payload):
    response = client.post("/api/auth/register", json=payload)
    assert response.status_code == 201


def _user_id(app, email):
    with app.app_context():
        return (
            db.session.execute(db.select(User).where(User.email == email))
            .scalar_one()
            .id
        )


def _setup(client, app):
    _register(client, CLIENT)
    _register(client, VOLUNTEER)
    return _user_id(app, CLIENT["email"]), _user_id(app, VOLUNTEER["email"])


def _window(app, volunteer_id):
    with app.app_context():
        db.session.add(
            Availability(
                volunteer_id=volunteer_id,
                day_of_week=weekday_name(DAY),
                start_time=time(9, 0),
                end_time=time(13, 0),
            )
        )
        db.session.commit()


def _request(
    app,
    client_id,
    volunteer_id,
    hour,
    minute=0,
    duration=1,
    status=APPROVED,
    place_id=PREVIOUS,
):
    with app.app_context():
        row = VolunteerRequest(
            client_id=client_id,
            volunteer_id=volunteer_id,
            category="Shopping",
            date=DAY,
            start_time=time(hour, minute),
            duration=duration,
            location="Schedule fixture",
            google_place_id=place_id,
            latitude=FIXTURE_PLACE["latitude"],
            longitude=FIXTURE_PLACE["longitude"],
            location_cached_at=datetime(2026, 1, 1),
            description="Schedule check fixture.",
            status=status,
        )
        db.session.add(row)
        db.session.commit()
        return row.id


def _check(app, client_id, volunteer_id, trips, when=None):
    with app.app_context():
        return CheckVolunteerSchedule(travel_minutes=trips).execute(
            client_id, volunteer_id, when or WHEN
        )


def _event_count(app):
    with app.app_context():
        return db.session.execute(
            db.select(db.func.count()).select_from(DomainEvent)
        ).scalar_one()


def _status(app, request_id):
    with app.app_context():
        return db.session.get(VolunteerRequest, request_id).status


def test_no_neighboring_task_is_available_without_google(client, app):
    client_id, volunteer_id = _setup(client, app)
    _window(app, volunteer_id)
    trips = Trips()

    result = _check(app, client_id, volunteer_id, trips)

    assert result["available"] is True
    assert "no earlier approved task" in result["explanation"].lower()
    assert "no later approved task" in result["explanation"].lower()
    assert trips.calls == []


def test_timeslot_outside_weekly_availability_is_rejected_without_google(client, app):
    client_id, volunteer_id = _setup(client, app)
    trips = Trips()

    result = _check(app, client_id, volunteer_id, trips)

    assert result["available"] is False
    assert "availability" in result["explanation"].lower()
    assert trips.calls == []


def test_overlapping_approved_task_is_rejected_without_google(client, app):
    client_id, volunteer_id = _setup(client, app)
    _window(app, volunteer_id)
    _request(app, client_id, volunteer_id, 11, duration=1)
    trips = Trips()

    result = _check(app, client_id, volunteer_id, trips)

    assert result["available"] is False
    assert "overlap" in result["explanation"].lower()
    assert trips.calls == []


def test_previous_task_travel_that_runs_into_the_finish_is_rejected(client, app):
    client_id, volunteer_id = _setup(client, app)
    _window(app, volunteer_id)
    _request(app, client_id, volunteer_id, 8, place_id=PREVIOUS)
    trips = Trips({(PREVIOUS, CLIENT_PLACE): 90})

    result = _check(app, client_id, volunteer_id, trips)

    assert result["available"] is False
    assert "90" in result["explanation"]
    assert trips.calls == [(PREVIOUS, CLIENT_PLACE)]


def test_previous_task_travel_that_fits_is_available(client, app):
    client_id, volunteer_id = _setup(client, app)
    _window(app, volunteer_id)
    _request(app, client_id, volunteer_id, 8, place_id=PREVIOUS)
    trips = Trips({(PREVIOUS, CLIENT_PLACE): 60})

    result = _check(app, client_id, volunteer_id, trips)

    assert result["available"] is True
    assert "60" in result["explanation"]


def test_next_task_travel_that_runs_into_the_start_is_rejected(client, app):
    client_id, volunteer_id = _setup(client, app)
    _window(app, volunteer_id)
    _request(app, client_id, volunteer_id, 12, minute=30, place_id=NEXT)
    trips = Trips({(CLIENT_PLACE, NEXT): 45})

    result = _check(app, client_id, volunteer_id, trips)

    assert result["available"] is False
    assert "45" in result["explanation"]
    assert trips.calls == [(CLIENT_PLACE, NEXT)]


def test_next_task_travel_that_fits_is_available(client, app):
    client_id, volunteer_id = _setup(client, app)
    _window(app, volunteer_id)
    _request(app, client_id, volunteer_id, 12, minute=30, place_id=NEXT)
    trips = Trips({(CLIENT_PLACE, NEXT): 20})

    result = _check(app, client_id, volunteer_id, trips)

    assert result["available"] is True
    assert trips.calls == [(CLIENT_PLACE, NEXT)]


def test_a_pending_task_is_ignored(client, app):
    client_id, volunteer_id = _setup(client, app)
    _window(app, volunteer_id)
    _request(app, client_id, volunteer_id, 11, status=PENDING)
    trips = Trips()

    result = _check(app, client_id, volunteer_id, trips)

    assert result["available"] is True
    assert trips.calls == []


def test_missing_route_is_not_treated_as_zero_minutes(client, app):
    client_id, volunteer_id = _setup(client, app)
    _window(app, volunteer_id)
    _request(app, client_id, volunteer_id, 8, place_id=PREVIOUS)
    trips = Trips(error=TravelRouteMissing("missing"))

    result = _check(app, client_id, volunteer_id, trips)

    assert result["available"] is False
    assert "did not return a travel time" in result["explanation"]


def test_maps_outage_fails_the_check(client, app):
    client_id, volunteer_id = _setup(client, app)
    _window(app, volunteer_id)
    _request(app, client_id, volunteer_id, 8, place_id=PREVIOUS)

    with app.app_context():
        with pytest.raises(TravelTimeUnavailable):
            CheckVolunteerSchedule(
                travel_minutes=Trips(error=TravelTimeUnavailable("down"))
            ).execute(client_id, volunteer_id, WHEN)


def test_client_without_a_place_is_rejected_before_google(client, app):
    client_id, volunteer_id = _setup(client, app)
    _window(app, volunteer_id)
    with app.app_context():
        db.session.get(User, client_id).google_place_id = None
        db.session.commit()
    trips = Trips()

    with app.app_context():
        with pytest.raises(ValidationError, match="no saved place"):
            CheckVolunteerSchedule(travel_minutes=trips).execute(
                client_id, volunteer_id, WHEN
            )
    assert trips.calls == []


def test_unknown_client_is_not_found(client, app):
    _, volunteer_id = _setup(client, app)

    with app.app_context():
        with pytest.raises(NotFoundError, match="User not found"):
            CheckVolunteerSchedule(travel_minutes=Trips()).execute(9999, volunteer_id, WHEN)


def test_a_client_only_user_cannot_be_the_volunteer(client, app):
    client_id, volunteer_id = _setup(client, app)

    with app.app_context():
        with pytest.raises(ValidationError, match="Volunteer role is required"):
            CheckVolunteerSchedule(travel_minutes=Trips()).execute(
                client_id, client_id, WHEN
            )


def test_check_does_not_change_status_or_record_an_event(client, app):
    client_id, volunteer_id = _setup(client, app)
    _window(app, volunteer_id)
    request_id = _request(app, client_id, volunteer_id, 8)
    before = _event_count(app)

    _check(app, client_id, volunteer_id, Trips({(PREVIOUS, CLIENT_PLACE): 60}))

    assert _status(app, request_id) == APPROVED
    assert _event_count(app) == before


def test_mcp_tool_asks_for_the_four_arguments():
    import asyncio

    from agent.mcp_server import _application, mcp

    assert _application is None
    tools = asyncio.run(mcp.list_tools())
    properties = tools[0].input_schema["properties"]
    assert set(properties) == {"date", "timeslot", "client_id", "volunteer_id"}
    assert "request_id" not in properties
