from app.extensions import db
from app.models.user import User
from tests import test_request_status as helpers

WINDOW = {"day_of_week": "MONDAY", "start_time": "09:00", "end_time": "13:00"}
HIDDEN_FIELDS = (
    "email",
    "phone",
    "password",
    "password_hash",
    "latitude",
    "longitude",
    "google_place_id",
    "monthly_hours_goal",
)


def _prepare_volunteer(client, app, volunteer_headers, volunteer_id):
    client.put(
        "/api/volunteers/me/categories",
        headers=volunteer_headers,
        json={"categories": ["Shopping", "Elderly Assistance"]},
    )
    client.put(
        "/api/volunteers/me/availability",
        headers=volunteer_headers,
        json={"availability": [WINDOW]},
    )
    with app.app_context():
        user = db.session.get(User, volunteer_id)
        user.about_me = "I enjoy assisting elderly people."
        user.monthly_hours_goal = 20
        db.session.commit()


def test_client_sees_public_profile(client, app):
    client_headers, volunteer_headers, _, volunteer_id = helpers._setup(client, app)
    _prepare_volunteer(client, app, volunteer_headers, volunteer_id)

    response = client.get(f"/api/volunteers/{volunteer_id}", headers=client_headers)

    assert response.status_code == 200
    assert response.get_json() == {
        "id": volunteer_id,
        "name": helpers.VOLUNTEER["name"],
        "address": "Tel Aviv-Yafo, Israel",
        "categories": ["Elderly Assistance", "Shopping"],
        "about_me": "I enjoy assisting elderly people.",
        "availability": [WINDOW],
    }


def test_profile_hides_private_fields_and_street(client, app):
    client_headers, volunteer_headers, _, volunteer_id = helpers._setup(client, app)
    _prepare_volunteer(client, app, volunteer_headers, volunteer_id)

    body = client.get(f"/api/volunteers/{volunteer_id}", headers=client_headers).get_json()

    for field in HIDDEN_FIELDS:
        assert field not in body
    assert "Rabin Square" not in body["address"]


def test_profile_matches_search_result(client, app):
    client_headers, volunteer_headers, _, volunteer_id = helpers._setup(client, app)
    _prepare_volunteer(client, app, volunteer_headers, volunteer_id)

    profile = client.get(f"/api/volunteers/{volunteer_id}", headers=client_headers).get_json()
    results = client.get("/api/volunteers", headers=client_headers).get_json()["volunteers"]

    assert [item for item in results if item["id"] == volunteer_id] == [profile]


def test_volunteer_only_user_is_forbidden(client, app):
    _, volunteer_headers, _, volunteer_id = helpers._setup(client, app)

    response = client.get(f"/api/volunteers/{volunteer_id}", headers=volunteer_headers)

    assert response.status_code == 403


def test_missing_token_is_unauthorized(client):
    assert client.get("/api/volunteers/1").status_code == 401


def test_unknown_id_and_client_only_user_are_not_found(client, app):
    client_headers, _, client_id, _ = helpers._setup(client, app)

    assert client.get("/api/volunteers/9999", headers=client_headers).status_code == 404
    assert client.get(f"/api/volunteers/{client_id}", headers=client_headers).status_code == 404


def test_user_with_both_roles_can_open_a_profile(client, app):
    both_headers = helpers._auth_header(client, helpers.BOTH_ROLES)
    _, _, _, volunteer_id = helpers._setup(client, app)

    response = client.get(f"/api/volunteers/{volunteer_id}", headers=both_headers)

    assert response.status_code == 200
    assert response.get_json()["id"] == volunteer_id


def test_me_routes_still_work(client, app):
    _, volunteer_headers, _, _ = helpers._setup(client, app)

    assert client.get("/api/volunteers/me", headers=volunteer_headers).status_code == 200
