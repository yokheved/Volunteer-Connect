from datetime import datetime

import pytest

from app.errors import NotFoundError, ValidationError
from app.extensions import db
from app.models.domain_event import DomainEvent
from app.models.user import User
from app.models.volunteer_request import APPROVED, PENDING, VolunteerRequest
from app.queries.check_volunteer_schedule import CheckVolunteerSchedule
from tests.place_data import FIXTURE_PLACE, OTHER_PLACE

HOME = OTHER_PLACE["google_place_id"]
TASK = FIXTURE_PLACE["google_place_id"]
PREVIOUS = "ChIJ-previous-task"
NEXT = "ChIJ-next-task"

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
    **OTHER_PLACE,
}

OTHER_VOLUNTEER = {
    "name": "Other Schedule Volunteer",
    "email": "other-schedule-volunteer@example.com",
    "password": "password",
    "confirm_password": "password",
    "phone": "0500000403",
    "roles": ["VOLUNTEER"],
    **OTHER_PLACE,
}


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


def _at(hour, minute=0):
    return datetime(2026, 12, 6, hour, minute)


def _seed(
    app,
    client_id,
    volunteer_id,
    start,
    duration=1,
    status=PENDING,
    place_id=TASK,
):
    with app.app_context():
        request = VolunteerRequest(
            client_id=client_id,
            volunteer_id=volunteer_id,
            category="Shopping",
            date=start.date(),
            start_time=start.time(),
            duration=duration,
            location="Schedule fixture",
            google_place_id=place_id,
            latitude=FIXTURE_PLACE["latitude"],
            longitude=FIXTURE_PLACE["longitude"],
            location_cached_at=datetime(2026, 1, 1),
            description="Schedule check fixture.",
            status=status,
        )
        db.session.add(request)
        db.session.commit()
        return request.id


def _status(app, request_id):
    with app.app_context():
        return db.session.get(VolunteerRequest, request_id).status


def _event_count(app):
    with app.app_context():
        return db.session.execute(
            db.select(db.func.count()).select_from(DomainEvent)
        ).scalar_one()


def _check(app, volunteer_id, request_id, travel):
    with app.app_context():
        return CheckVolunteerSchedule().execute(volunteer_id, request_id, travel)


def _home_trip(minutes=20):
    return [{"from_place_id": HOME, "to_place_id": TASK, "minutes": minutes}]


def _setup(client, app):
    _register(client, CLIENT)
    _register(client, VOLUNTEER)
    return _user_id(app, CLIENT["email"]), _user_id(app, VOLUNTEER["email"])


def test_no_commitments_is_available_when_home_travel_is_supplied(client, app):
    client_id, volunteer_id = _setup(client, app)
    request_id = _seed(app, client_id, volunteer_id, _at(10))

    result = _check(app, volunteer_id, request_id, _home_trip(20))

    assert result["available"] is True
    assert result["explanation"] == (
        "No approved commitment conflicts. Travel from home is 20 minutes."
    )


def test_overlapping_approved_task_is_not_available_without_travel(client, app):
    client_id, volunteer_id = _setup(client, app)
    _seed(app, client_id, volunteer_id, _at(10), duration=2, status=APPROVED)
    request_id = _seed(app, client_id, volunteer_id, _at(11), duration=2)

    result = _check(app, volunteer_id, request_id, [])

    assert result["available"] is False
    assert "overlap" in result["explanation"].lower()


def test_previous_task_travel_longer_than_the_gap_is_not_available(client, app):
    client_id, volunteer_id = _setup(client, app)
    _seed(
        app,
        client_id,
        volunteer_id,
        _at(8),
        status=APPROVED,
        place_id=PREVIOUS,
    )
    request_id = _seed(app, client_id, volunteer_id, _at(10))

    result = _check(
        app,
        volunteer_id,
        request_id,
        [{"from_place_id": PREVIOUS, "to_place_id": TASK, "minutes": 90}],
    )

    assert result["available"] is False
    assert "90" in result["explanation"]


def test_previous_task_travel_that_fits_the_gap_is_available(client, app):
    client_id, volunteer_id = _setup(client, app)
    _seed(
        app,
        client_id,
        volunteer_id,
        _at(8),
        status=APPROVED,
        place_id=PREVIOUS,
    )
    request_id = _seed(app, client_id, volunteer_id, _at(10))

    result = _check(
        app,
        volunteer_id,
        request_id,
        [{"from_place_id": PREVIOUS, "to_place_id": TASK, "minutes": 60}],
    )

    assert result["available"] is True


def test_next_task_travel_longer_than_the_gap_is_not_available(client, app):
    client_id, volunteer_id = _setup(client, app)
    request_id = _seed(app, client_id, volunteer_id, _at(10), duration=2)
    _seed(
        app,
        client_id,
        volunteer_id,
        _at(12, 30),
        status=APPROVED,
        place_id=NEXT,
    )

    result = _check(
        app,
        volunteer_id,
        request_id,
        _home_trip(15)
        + [{"from_place_id": TASK, "to_place_id": NEXT, "minutes": 45}],
    )

    assert result["available"] is False
    assert "45" in result["explanation"]


def test_missing_trip_from_the_previous_task_is_not_available(client, app):
    client_id, volunteer_id = _setup(client, app)
    _seed(
        app,
        client_id,
        volunteer_id,
        _at(8),
        status=APPROVED,
        place_id=PREVIOUS,
    )
    request_id = _seed(app, client_id, volunteer_id, _at(10))

    result = _check(app, volunteer_id, request_id, [])

    assert result["available"] is False
    assert "travel time was not provided" in result["explanation"].lower()


def test_missing_trip_to_the_next_task_is_not_available(client, app):
    client_id, volunteer_id = _setup(client, app)
    request_id = _seed(app, client_id, volunteer_id, _at(10), duration=2)
    _seed(
        app,
        client_id,
        volunteer_id,
        _at(12, 30),
        status=APPROVED,
        place_id=NEXT,
    )

    result = _check(app, volunteer_id, request_id, _home_trip(15))

    assert result["available"] is False
    assert "travel time was not provided" in result["explanation"].lower()


def test_pending_commitment_on_the_same_date_is_ignored(client, app):
    client_id, volunteer_id = _setup(client, app)
    _seed(app, client_id, volunteer_id, _at(10), duration=2, status=PENDING)
    request_id = _seed(app, client_id, volunteer_id, _at(11), duration=2)

    result = _check(app, volunteer_id, request_id, _home_trip(20))

    assert result["available"] is True


def test_check_does_not_change_status_or_record_an_event(client, app):
    client_id, volunteer_id = _setup(client, app)
    request_id = _seed(app, client_id, volunteer_id, _at(10), status=APPROVED)
    before = _event_count(app)

    _check(app, volunteer_id, request_id, _home_trip(20))

    assert _status(app, request_id) == APPROVED
    assert _event_count(app) == before


def test_touching_commitment_with_zero_travel_is_available(client, app):
    client_id, volunteer_id = _setup(client, app)
    _seed(
        app,
        client_id,
        volunteer_id,
        _at(9),
        status=APPROVED,
        place_id=PREVIOUS,
    )
    request_id = _seed(app, client_id, volunteer_id, _at(10))

    result = _check(
        app,
        volunteer_id,
        request_id,
        [{"from_place_id": PREVIOUS, "to_place_id": TASK, "minutes": 0}],
    )

    assert result["available"] is True


def test_checks_the_candidate_volunteer_rather_than_the_assigned_one(client, app):
    client_id, assigned_id = _setup(client, app)
    _register(client, OTHER_VOLUNTEER)
    candidate_id = _user_id(app, OTHER_VOLUNTEER["email"])
    request_id = _seed(app, client_id, assigned_id, _at(10), duration=2)
    _seed(
        app,
        client_id,
        candidate_id,
        _at(10),
        duration=2,
        status=APPROVED,
        place_id=PREVIOUS,
    )

    result = _check(app, candidate_id, request_id, _home_trip(10))

    assert result["available"] is False


def test_unknown_request_is_not_found(client, app):
    _, volunteer_id = _setup(client, app)

    with app.app_context():
        with pytest.raises(NotFoundError, match="Request not found"):
            CheckVolunteerSchedule().execute(volunteer_id, 9999, _home_trip())


def test_client_only_user_is_rejected(client, app):
    client_id, volunteer_id = _setup(client, app)
    request_id = _seed(app, client_id, volunteer_id, _at(10))

    with app.app_context():
        with pytest.raises(ValidationError, match="Volunteer role is required"):
            CheckVolunteerSchedule().execute(client_id, request_id, _home_trip())


def test_negative_travel_minutes_are_rejected(client, app):
    client_id, volunteer_id = _setup(client, app)
    request_id = _seed(app, client_id, volunteer_id, _at(10))

    with app.app_context():
        with pytest.raises(ValidationError, match="whole number"):
            CheckVolunteerSchedule().execute(
                volunteer_id,
                request_id,
                [{"from_place_id": HOME, "to_place_id": TASK, "minutes": -1}],
            )


def test_mcp_tool_is_registered_without_opening_the_database():
    import asyncio

    from mcp.server.mcpserver.exceptions import ToolError

    from agent.mcp_server import _application, mcp

    assert _application is None
    tools = asyncio.run(mcp.list_tools())
    assert [tool.name for tool in tools] == ["check_volunteer_schedule"]
    properties = tools[0].input_schema["properties"]
    assert "volunteer_id" in properties
    assert "request_id" in properties
    assert "travel" in properties
    assert "from_place_id" in tools[0].input_schema["$defs"]["TravelTrip"]["properties"]
    assert tools[0].output_schema["properties"]["available"]["type"] == "boolean"
    assert "does not call google" in tools[0].description.lower()

    async def reject_negative_minutes():
        await mcp.call_tool(
            "check_volunteer_schedule",
            {
                "volunteer_id": 1,
                "request_id": 1,
                "travel": [
                    {"from_place_id": "home", "to_place_id": "task", "minutes": -1}
                ],
            },
        )

    with pytest.raises(ToolError):
        asyncio.run(reject_negative_minutes())
    assert _application is None

