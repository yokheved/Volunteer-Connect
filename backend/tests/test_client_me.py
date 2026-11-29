from datetime import timedelta

from app.models.volunteer_request import APPROVED, COMPLETED, PENDING, REJECTED
from tests import test_request_status as helpers

OTHER_CLIENT = {
    "name": "Other Status Client",
    "email": "other-status-client@example.com",
    "password": "password",
    "confirm_password": "password",
    "phone": "0500000305",
    "roles": ["CLIENT"],
    **helpers.FIXTURE_PLACE,
}


def _ids(client, headers, query=""):
    response = client.get(f"/api/clients/me/requests{query}", headers=headers)
    assert response.status_code == 200
    return [item["id"] for item in response.get_json()]


# --- permissions --------------------------------------------------------------


def test_volunteer_only_user_is_forbidden(client, app):
    _, volunteer_headers, _, _ = helpers._setup(client, app)

    response = client.get("/api/clients/me/requests", headers=volunteer_headers)

    assert response.status_code == 403


def test_missing_token_is_unauthorized(client):
    assert client.get("/api/clients/me/requests").status_code == 401


# --- list ---------------------------------------------------------------------


def test_lists_only_requests_the_caller_sent(client, app):
    both_headers = helpers._auth_header(client, helpers.BOTH_ROLES)
    helpers._auth_header(client, OTHER_CLIENT)
    _, _, client_id, volunteer_id = helpers._setup(client, app)
    both_id = helpers._user_id(app, helpers.BOTH_ROLES["email"])
    other_client_id = helpers._user_id(app, OTHER_CLIENT["email"])
    base = helpers._future()
    later = helpers._seed(app, both_id, volunteer_id, base + timedelta(days=2))
    earlier = helpers._seed(app, both_id, volunteer_id, base + timedelta(days=1))
    helpers._seed(app, client_id, both_id, base)  # sent to BOTH_ROLES as volunteer
    helpers._seed(app, other_client_id, volunteer_id, base)  # another client

    response = client.get("/api/clients/me/requests", headers=both_headers)

    assert response.status_code == 200
    items = response.get_json()
    assert [item["id"] for item in items] == [earlier, later]
    for item in items:
        assert item["volunteer_name"] == helpers.VOLUNTEER["name"]
        for field in helpers.PRIVATE_FIELDS:
            assert field not in item


def test_filters_by_status_and_dates(client, app):
    client_headers, _, client_id, volunteer_id = helpers._setup(client, app)
    base = helpers._future()
    pending = helpers._seed(app, client_id, volunteer_id, base)
    approved_soon = helpers._seed(
        app, client_id, volunteer_id, base + timedelta(days=1), status=APPROVED
    )
    approved_late = helpers._seed(
        app, client_id, volunteer_id, base + timedelta(days=20), status=APPROVED
    )
    to_day = (base + timedelta(days=5)).date().isoformat()
    from_day = (base + timedelta(days=1)).date().isoformat()

    assert _ids(client, client_headers, "?status=pending") == [pending]
    assert _ids(client, client_headers, "?status=APPROVED") == [approved_soon, approved_late]
    assert _ids(client, client_headers, f"?status=APPROVED&to={to_day}") == [approved_soon]
    assert _ids(client, client_headers, f"?from={from_day}&to={to_day}") == [approved_soon]


def test_bad_filters_return_bad_request(client, app):
    client_headers, _, _, _ = helpers._setup(client, app)

    for query in (
        "status=DONE",
        "from=2026-13-01",
        "to=tomorrow",
        "from=2026-11-10&to=2026-11-01",
    ):
        response = client.get(f"/api/clients/me/requests?{query}", headers=client_headers)
        assert response.status_code == 400, query


def test_list_closes_ended_requests_first(client, app):
    client_headers, _, client_id, volunteer_id = helpers._setup(client, app)
    ended = helpers._seed(app, client_id, volunteer_id, helpers._at(days=-2), status=APPROVED)
    expired = helpers._seed(app, client_id, volunteer_id, helpers._at(hours=-1))

    assert _ids(client, client_headers, f"?status={COMPLETED}") == [ended]
    assert _ids(client, client_headers, f"?status={PENDING}") == []
    assert helpers._status(app, expired) == REJECTED
