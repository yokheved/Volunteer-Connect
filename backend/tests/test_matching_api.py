import json

from app.commands.matching_status import (
    ClaimNextMatchingRequest,
    CompleteMatchingRequest,
    FailMatchingRequest,
)
from app.extensions import db
from app.models.domain_event import DomainEvent
from app.models.matching_request import DONE, FAILED, PROCESSING, QUEUED, MatchingRequest
from tests.place_data import FIXTURE_PLACE


VOLUNTEER_ABOUT = "I enjoy helping people in my neighborhood with everyday tasks."


def _user(client, email, roles):
    client.post(
        "/api/auth/register",
        json={
            "name": email.split("@")[0],
            "email": email,
            "password": "password",
            "confirm_password": "password",
            "phone": "0500000777",
            "roles": roles,
            **FIXTURE_PLACE,
            **({"about_me": VOLUNTEER_ABOUT} if "VOLUNTEER" in roles else {}),
        },
    )
    token = client.post(
        "/api/auth/login", json={"email": email, "password": "password"}
    ).get_json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def _create(client, headers, **overrides):
    body = {"category": "Shopping", "description": "Help my elderly mother with weekly groceries"}
    body.update(overrides)
    return client.post("/api/matching", headers=headers, json=body)


def test_client_creates_a_queued_matching_request(client, app):
    headers = _user(client, "matching-client@example.com", ["CLIENT"])

    response = _create(
        client,
        headers,
        date="2099-01-12",
        start_time="10:00",
        duration=2,
        radius_km=10,
    )

    assert response.status_code == 201
    assert response.get_json()["status"] == QUEUED
    with app.app_context():
        event = db.session.execute(
            db.select(DomainEvent).where(DomainEvent.event_type == "MatchingRequested")
        ).scalar_one()
        assert json.loads(event.event_data)["matching_id"] == response.get_json()["id"]


def test_volunteer_only_user_cannot_create(client):
    headers = _user(client, "matching-volunteer@example.com", ["VOLUNTEER"])
    assert _create(client, headers).status_code == 403


def test_invalid_requests_are_rejected(client):
    headers = _user(client, "matching-invalid@example.com", ["CLIENT"])

    assert _create(client, headers, category="Gardening").status_code == 400
    assert _create(client, headers, description="").status_code == 400
    assert _create(client, headers, description="Too short to search").status_code == 400
    assert _create(client, headers, date="2099-01-12").status_code == 400
    assert _create(client, headers, date="2000-01-01", start_time="10:00", duration=2).status_code == 400
    assert _create(client, headers, date="2099-01-12", start_time="23:00", duration=3).status_code == 400
    assert _create(client, headers, radius_km=500).status_code == 400


def test_only_the_owner_can_read_it(client):
    owner = _user(client, "matching-owner@example.com", ["CLIENT"])
    other = _user(client, "matching-other@example.com", ["CLIENT"])
    matching_id = _create(client, owner).get_json()["id"]

    mine = client.get(f"/api/matching/{matching_id}", headers=owner)
    assert mine.status_code == 200
    assert mine.get_json()["status"] == QUEUED
    assert mine.get_json()["result"] is None
    assert client.get(f"/api/matching/{matching_id}", headers=other).status_code == 404


def test_claim_complete_and_read_the_result(client, app):
    headers = _user(client, "matching-flow@example.com", ["CLIENT"])
    first = _create(client, headers).get_json()["id"]
    second = _create(client, headers).get_json()["id"]

    with app.app_context():
        claimed = ClaimNextMatchingRequest().execute()
        assert claimed.id == first
        assert claimed.status == PROCESSING
        assert ClaimNextMatchingRequest().execute().id == second
        assert ClaimNextMatchingRequest().execute() is None

        result = [{"volunteer_id": 4, "score": 90, "explanation": "Fits well"}]
        assert CompleteMatchingRequest().execute(first, result)
        assert FailMatchingRequest().execute(second, "Ollama is down")
        assert not CompleteMatchingRequest().execute(first, result)

    done = client.get(f"/api/matching/{first}", headers=headers).get_json()
    assert done["status"] == DONE
    assert done["result"] == result
    failed = client.get(f"/api/matching/{second}", headers=headers).get_json()
    assert failed["status"] == FAILED
    assert failed["error"] == "Ollama is down"


def test_a_claimed_request_is_not_claimed_again(client, app):
    headers = _user(client, "matching-twice@example.com", ["CLIENT"])
    matching_id = _create(client, headers).get_json()["id"]

    with app.app_context():
        stored = db.session.get(MatchingRequest, matching_id)
        stored.status = PROCESSING
        db.session.commit()

        assert ClaimNextMatchingRequest().execute() is None
