import asyncio

import pytest
from mcp.server.mcpserver.exceptions import ToolError

from app.extensions import db
from app.models.domain_event import DomainEvent
from app.models.user import User
from tests.place_data import FIXTURE_PLACE, OTHER_PLACE

CLIENT = {
    "name": "Details Client",
    "email": "mcp-details-client@example.com",
    "password": "password",
    "confirm_password": "password",
    "phone": "0500000401",
    "roles": ["CLIENT"],
    **FIXTURE_PLACE,
}

OTHER_CLIENT = {
    "name": "Other Client",
    "email": "mcp-details-other-client@example.com",
    "password": "password",
    "confirm_password": "password",
    "phone": "0500000402",
    "roles": ["CLIENT"],
    **FIXTURE_PLACE,
}

VOLUNTEER_ONLY = {
    "name": "Volunteer Only",
    "email": "mcp-details-volunteer-only@example.com",
    "password": "password",
    "confirm_password": "password",
    "phone": "0500000403",
    "roles": ["VOLUNTEER"],
    **FIXTURE_PLACE,
}

ADA = {
    "name": "Ada Details",
    "email": "mcp-ada-details@example.com",
    "password": "password",
    "confirm_password": "password",
    "phone": "0500000404",
    "roles": ["VOLUNTEER"],
    **FIXTURE_PLACE,
}

ZOE = {
    "name": "Zoe Details",
    "email": "mcp-zoe-details@example.com",
    "password": "password",
    "confirm_password": "password",
    "phone": "0500000405",
    "roles": ["VOLUNTEER"],
    **OTHER_PLACE,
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


def _setup_volunteer(client, app, payload, categories):
    headers = _auth_header(client, payload)
    client.put(
        "/api/volunteers/me/categories",
        headers=headers,
        json={"categories": categories},
    )
    return _user_id(app, payload["email"])


def _setup_client(client, app, payload):
    _auth_header(client, payload)
    return _user_id(app, payload["email"])


def _event_count(app):
    with app.app_context():
        return db.session.execute(
            db.select(db.func.count()).select_from(DomainEvent)
        ).scalar()


def _bind(monkeypatch, app):
    monkeypatch.setattr("agent.mcp_server._flask_app", lambda: app)


def _details(**kwargs):
    from agent.mcp_server import get_volunteer_details

    return get_volunteer_details(**kwargs)


def test_registered_arguments_are_client_and_volunteer_ids():
    from agent.mcp_server import mcp

    tools = asyncio.run(mcp.list_tools())
    tool = next(item for item in tools if item.name == "get_volunteer_details")
    schema = tool.input_schema
    assert set(schema["properties"]) == {"client_id", "volunteer_ids"}
    assert sorted(schema.get("required")) == ["client_id", "volunteer_ids"]
    assert "request_id" not in schema["properties"]


def test_returns_profiles_in_requested_order(client, app, monkeypatch):
    _bind(monkeypatch, app)
    ada_id = _setup_volunteer(client, app, ADA, ["Shopping"])
    zoe_id = _setup_volunteer(client, app, ZOE, ["Tutoring"])
    client_id = _setup_client(client, app, CLIENT)
    before = _event_count(app)

    result = _details(client_id=client_id, volunteer_ids=[zoe_id, ada_id])

    assert [item["id"] for item in result.volunteers] == [zoe_id, ada_id]
    zoe = result.volunteers[0]
    assert zoe["name"] == "Zoe Details"
    assert zoe["categories"] == ["Tutoring"]
    assert set(zoe) == {
        "id",
        "name",
        "address",
        "categories",
        "about_me",
        "availability",
    }
    assert _event_count(app) == before


def test_duplicate_ids_are_returned_once(client, app, monkeypatch):
    _bind(monkeypatch, app)
    ada_id = _setup_volunteer(client, app, ADA, ["Shopping"])
    client_id = _setup_client(client, app, CLIENT)

    result = _details(client_id=client_id, volunteer_ids=[ada_id, ada_id])
    assert [item["id"] for item in result.volunteers] == [ada_id]


def test_profiles_omit_sensitive_fields(client, app, monkeypatch):
    _bind(monkeypatch, app)
    ada_id = _setup_volunteer(client, app, ADA, ["Shopping"])
    client_id = _setup_client(client, app, CLIENT)

    volunteer = _details(client_id=client_id, volunteer_ids=[ada_id]).volunteers[0]
    assert volunteer["address"] == "Jerusalem, Israel"
    assert "Kikar" not in volunteer["address"]
    for field in PRIVATE_FIELDS:
        assert field not in volunteer


def test_missing_client_is_not_found(client, app, monkeypatch):
    _bind(monkeypatch, app)
    ada_id = _setup_volunteer(client, app, ADA, ["Shopping"])

    with pytest.raises(ToolError, match="User not found"):
        _details(client_id=99999, volunteer_ids=[ada_id])


def test_user_without_client_role_is_rejected(client, app, monkeypatch):
    _bind(monkeypatch, app)
    ada_id = _setup_volunteer(client, app, ADA, ["Shopping"])
    volunteer_id = _setup_client(client, app, VOLUNTEER_ONLY)

    with pytest.raises(ToolError, match="Client role is required"):
        _details(client_id=volunteer_id, volunteer_ids=[ada_id])


def test_unknown_volunteer_fails_the_call(client, app, monkeypatch):
    _bind(monkeypatch, app)
    ada_id = _setup_volunteer(client, app, ADA, ["Shopping"])
    client_id = _setup_client(client, app, CLIENT)

    with pytest.raises(ToolError, match="Volunteer not found"):
        _details(client_id=client_id, volunteer_ids=[ada_id, 99999])


def test_user_who_is_not_a_volunteer_is_not_found(client, app, monkeypatch):
    _bind(monkeypatch, app)
    client_id = _setup_client(client, app, CLIENT)
    other_id = _setup_client(client, app, OTHER_CLIENT)

    with pytest.raises(ToolError, match="Volunteer not found"):
        _details(client_id=client_id, volunteer_ids=[other_id])


def test_empty_volunteer_ids_is_a_tool_error(client, app, monkeypatch):
    _bind(monkeypatch, app)
    client_id = _setup_client(client, app, CLIENT)

    with pytest.raises(ToolError, match="volunteer_ids"):
        _details(client_id=client_id, volunteer_ids=[])
