import asyncio

import pytest
from mcp.server.mcpserver.exceptions import ToolError

from app.extensions import db
from app.models.domain_event import DomainEvent
from app.models.user import User
from tests.place_data import FIXTURE_PLACE, OTHER_PLACE

CLIENT = {
    "name": "Search Client",
    "email": "mcp-search-client@example.com",
    "password": "password",
    "confirm_password": "password",
    "phone": "0500000301",
    "roles": ["CLIENT"],
    **FIXTURE_PLACE,
}

VOLUNTEER_ONLY = {
    "name": "Volunteer Only",
    "email": "mcp-search-volunteer-only@example.com",
    "password": "password",
    "confirm_password": "password",
    "phone": "0500000302",
    "roles": ["VOLUNTEER"],
    **FIXTURE_PLACE,
}

MORNING = {
    "name": "Ada Morning",
    "email": "mcp-ada-morning@example.com",
    "password": "password",
    "confirm_password": "password",
    "phone": "0500000303",
    "roles": ["VOLUNTEER"],
    **FIXTURE_PLACE,
}

AFTERNOON = {
    "name": "Zoe Afternoon",
    "email": "mcp-zoe-afternoon@example.com",
    "password": "password",
    "confirm_password": "password",
    "phone": "0500000304",
    "roles": ["VOLUNTEER"],
    **OTHER_PLACE,
}

BOTH_ROLES = {
    "name": "Maya Both",
    "email": "mcp-maya-both@example.com",
    "password": "password",
    "confirm_password": "password",
    "phone": "0500000305",
    "roles": ["CLIENT", "VOLUNTEER"],
    **FIXTURE_PLACE,
}

PRIVATE_FIELDS = (
    "email",
    "phone",
    "password",
    "password_hash",
    "google_place_id",
    "latitude",
    "longitude",
)


def _register(client, payload):
    return client.post("/api/auth/register", json=payload)


def _login(client, payload):
    return client.post(
        "/api/auth/login",
        json={"email": payload["email"], "password": payload["password"]},
    )


def _auth_header(client, payload):
    _register(client, payload)
    token = _login(client, payload).get_json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def _user_id(app, email):
    with app.app_context():
        return (
            db.session.execute(db.select(User).where(User.email == email))
            .scalar_one()
            .id
        )


def _setup_volunteer(client, payload, categories):
    headers = _auth_header(client, payload)
    client.put(
        "/api/volunteers/me/categories",
        headers=headers,
        json={"categories": categories},
    )
    return headers


def _event_count(app):
    with app.app_context():
        return db.session.execute(
            db.select(db.func.count()).select_from(DomainEvent)
        ).scalar()


def _bind(monkeypatch, app):
    monkeypatch.setattr("agent.mcp_server._flask_app", lambda: app)


def _search(**kwargs):
    from agent.mcp_server import search_volunteers

    return search_volunteers(**kwargs)


def test_registered_arguments_are_client_and_optional_filters():
    from agent.mcp_server import mcp

    tools = asyncio.run(mcp.list_tools())
    tool = next(item for item in tools if item.name == "search_volunteers")
    schema = tool.input_schema
    assert set(schema["properties"]) == {
        "client_id",
        "category",
        "date",
        "start_time",
        "radius_km",
    }
    assert schema.get("required") == ["client_id"]
    assert "request_id" not in schema["properties"]
    assert "latitude" not in schema["properties"]
    assert "longitude" not in schema["properties"]


def test_unfiltered_search_returns_volunteers(client, app, monkeypatch):
    _bind(monkeypatch, app)
    _setup_volunteer(client, MORNING, ["Shopping"])
    _setup_volunteer(client, AFTERNOON, ["Tutoring"])
    _auth_header(client, CLIENT)
    client_id = _user_id(app, CLIENT["email"])
    before = _event_count(app)

    result = _search(client_id=client_id)

    names = [item["name"] for item in result.volunteers]
    assert names == ["Ada Morning", "Zoe Afternoon"]
    assert _event_count(app) == before


def test_client_who_is_also_a_volunteer_is_excluded(client, app, monkeypatch):
    _bind(monkeypatch, app)
    _setup_volunteer(client, BOTH_ROLES, ["Shopping"])
    _setup_volunteer(client, MORNING, ["Shopping"])
    client_id = _user_id(app, BOTH_ROLES["email"])

    names = [item["name"] for item in _search(client_id=client_id).volunteers]
    assert names == ["Ada Morning"]
    assert "Maya Both" not in names


def test_missing_client_is_not_found(app, monkeypatch):
    _bind(monkeypatch, app)

    with pytest.raises(ToolError, match="User not found"):
        _search(client_id=99999)


def test_user_without_client_role_is_rejected(client, app, monkeypatch):
    _bind(monkeypatch, app)
    _auth_header(client, VOLUNTEER_ONLY)
    volunteer_id = _user_id(app, VOLUNTEER_ONLY["email"])

    with pytest.raises(ToolError, match="Client role is required"):
        _search(client_id=volunteer_id)


def test_filters_that_match_nobody_return_an_empty_list(client, app, monkeypatch):
    _bind(monkeypatch, app)
    _setup_volunteer(client, MORNING, ["Shopping"])
    _auth_header(client, CLIENT)
    client_id = _user_id(app, CLIENT["email"])

    result = _search(client_id=client_id, category="Tutoring")
    assert result.volunteers == []


def test_results_omit_sensitive_fields(client, app, monkeypatch):
    _bind(monkeypatch, app)
    _setup_volunteer(client, MORNING, ["Shopping"])
    _auth_header(client, CLIENT)
    client_id = _user_id(app, CLIENT["email"])

    volunteer = _search(client_id=client_id).volunteers[0]
    assert volunteer["address"] == "Jerusalem, Israel"
    assert "Kikar" not in volunteer["address"]
    for field in PRIVATE_FIELDS:
        assert field not in volunteer


def test_category_is_passed_to_search(app, monkeypatch):
    _bind(monkeypatch, app)
    seen = {}

    class Spy:
        def execute(self, user_id, filters):
            seen["user_id"] = user_id
            seen["filters"] = dict(filters)
            return {"volunteers": []}

    monkeypatch.setattr("agent.mcp_server.SearchVolunteers", Spy)

    result = _search(client_id=7, category="Shopping")
    assert result.volunteers == []
    assert seen == {"user_id": 7, "filters": {"category": "Shopping"}}


def test_radius_uses_the_clients_stored_coordinates(client, app, monkeypatch):
    _bind(monkeypatch, app)
    _auth_header(client, CLIENT)
    client_id = _user_id(app, CLIENT["email"])
    seen = {}

    class Spy:
        def execute(self, user_id, filters):
            seen["filters"] = dict(filters)
            return {"volunteers": []}

    monkeypatch.setattr("agent.mcp_server.SearchVolunteers", Spy)

    _search(client_id=client_id, radius_km=25)
    filters = seen["filters"]
    assert float(filters["latitude"]) == FIXTURE_PLACE["latitude"]
    assert float(filters["longitude"]) == FIXTURE_PLACE["longitude"]
    assert float(filters["radius_km"]) == 25
    assert "category" not in filters


def test_radius_without_stored_coordinates_does_not_search(client, app, monkeypatch):
    _bind(monkeypatch, app)
    _auth_header(client, CLIENT)
    client_id = _user_id(app, CLIENT["email"])
    with app.app_context():
        stored = db.session.get(User, client_id)
        stored.latitude = None
        stored.longitude = None
        db.session.commit()

    calls = {"count": 0}

    class Spy:
        def execute(self, user_id, filters):
            calls["count"] += 1
            return {"volunteers": []}

    monkeypatch.setattr("agent.mcp_server.SearchVolunteers", Spy)

    with pytest.raises(ToolError, match="no stored coordinates"):
        _search(client_id=client_id, radius_km=10)
    assert calls["count"] == 0


@pytest.mark.parametrize("radius_km", [0, 101])
def test_radius_outside_1_to_100_is_rejected(client, app, monkeypatch, radius_km):
    _bind(monkeypatch, app)
    _auth_header(client, CLIENT)
    client_id = _user_id(app, CLIENT["email"])

    with pytest.raises(ToolError, match="radius_km"):
        _search(client_id=client_id, radius_km=radius_km)


def test_date_without_start_time_is_a_tool_error(client, app, monkeypatch):
    _bind(monkeypatch, app)
    _auth_header(client, CLIENT)
    client_id = _user_id(app, CLIENT["email"])

    with pytest.raises(ToolError, match="date and start_time must be sent together"):
        _search(client_id=client_id, date="2026-10-12")
