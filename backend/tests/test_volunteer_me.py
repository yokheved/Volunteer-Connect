from datetime import datetime, timedelta

from app.extensions import db
from app.models.user import User
from app.models.volunteer_request import APPROVED, COMPLETED, PENDING, REJECTED
from tests import test_request_status as helpers

PRIVATE_USER_FIELDS = ("email", "phone", "address", "password", "password_hash")


def _set_goal(app, user_id, goal):
    with app.app_context():
        db.session.get(User, user_id).monthly_hours_goal = goal
        db.session.commit()


def _hours(client, headers, month=None):
    query = f"?month={month}" if month else ""
    response = client.get(f"/api/volunteers/me{query}", headers=headers)
    assert response.status_code == 200
    return response.get_json()["monthly_hours"]


# --- permissions --------------------------------------------------------------


def test_client_only_user_is_forbidden(client, app):
    client_headers, _, _, _ = helpers._setup(client, app)

    assert client.get("/api/volunteers/me", headers=client_headers).status_code == 403
    assert (
        client.get("/api/volunteers/me/requests", headers=client_headers).status_code
        == 403
    )


def test_missing_token_is_unauthorized(client):
    assert client.get("/api/volunteers/me").status_code == 401
    assert client.get("/api/volunteers/me/requests").status_code == 401


# --- GET /api/volunteers/me ---------------------------------------------------


def test_volunteer_data_has_categories_and_availability_but_no_private_fields(
    client, app
):
    _, volunteer_headers, _, volunteer_id = helpers._setup(client, app)
    client.put(
        "/api/volunteers/me/categories",
        headers=volunteer_headers,
        json={"categories": ["Shopping", "Tutoring"]},
    )
    window = {"day_of_week": "MONDAY", "start_time": "09:00", "end_time": "13:00"}
    client.put(
        "/api/volunteers/me/availability",
        headers=volunteer_headers,
        json={"availability": [window]},
    )

    body = client.get("/api/volunteers/me", headers=volunteer_headers).get_json()

    assert body["id"] == volunteer_id
    assert body["name"] == helpers.VOLUNTEER["name"]
    assert body["categories"] == ["Shopping", "Tutoring"]
    assert body["availability"] == [window]
    for field in PRIVATE_USER_FIELDS:
        assert field not in body


def test_only_completed_requests_of_that_month_count(client, app):
    _, volunteer_headers, client_id, volunteer_id = helpers._setup(client, app)
    other_headers = helpers._auth_header(client, helpers.OTHER_VOLUNTEER)
    other_id = helpers._user_id(app, helpers.OTHER_VOLUNTEER["email"])
    october = datetime(2026, 10, 15, 10, 0)
    helpers._seed(app, client_id, volunteer_id, october, duration=3, status=COMPLETED)
    helpers._seed(app, client_id, volunteer_id, october, duration=2, status=REJECTED)
    helpers._seed(
        app, client_id, volunteer_id, datetime(2026, 9, 30, 10, 0), duration=5,
        status=COMPLETED,
    )
    helpers._seed(app, client_id, other_id, october, duration=4, status=COMPLETED)

    assert _hours(client, volunteer_headers, "2026-10")["completed"] == 3
    assert _hours(client, volunteer_headers, "2026-09")["completed"] == 5
    assert _hours(client, other_headers, "2026-10")["completed"] == 4


def test_default_month_is_current_and_future_approved_does_not_count(client, app):
    _, volunteer_headers, client_id, volunteer_id = helpers._setup(client, app)
    today = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
    helpers._seed(app, client_id, volunteer_id, today, duration=2, status=COMPLETED)
    helpers._seed(app, client_id, volunteer_id, helpers._future(), status=APPROVED)

    hours = _hours(client, volunteer_headers)

    assert hours["month"] == today.strftime("%Y-%m")
    assert hours["completed"] == 2


def test_ended_approved_request_is_completed_and_counted(client, app):
    _, volunteer_headers, client_id, volunteer_id = helpers._setup(client, app)
    start = helpers._at(days=-2)
    request_id = helpers._seed(
        app, client_id, volunteer_id, start, duration=2, status=APPROVED
    )

    hours = _hours(client, volunteer_headers, start.strftime("%Y-%m"))

    assert hours["completed"] == 2
    assert helpers._status(app, request_id) == COMPLETED


def test_goal_remaining_and_progress(client, app):
    _, volunteer_headers, client_id, volunteer_id = helpers._setup(client, app)
    _set_goal(app, volunteer_id, 20)
    october = datetime(2026, 10, 15, 10, 0)
    helpers._seed(app, client_id, volunteer_id, october, duration=12, status=COMPLETED)

    hours = _hours(client, volunteer_headers, "2026-10")
    assert hours == {
        "month": "2026-10",
        "goal": 20,
        "completed": 12,
        "remaining": 8,
        "progress_percent": 60,
    }

    helpers._seed(
        app, client_id, volunteer_id, october + timedelta(days=1), duration=10,
        status=COMPLETED,
    )
    hours = _hours(client, volunteer_headers, "2026-10")
    assert hours["remaining"] == 0
    assert hours["progress_percent"] == 100


def test_without_goal_the_derived_values_are_null(client, app):
    _, volunteer_headers, _, volunteer_id = helpers._setup(client, app)

    hours = _hours(client, volunteer_headers, "2026-10")
    assert hours["goal"] is None
    assert hours["remaining"] is None
    assert hours["progress_percent"] is None

    _set_goal(app, volunteer_id, 0)
    hours = _hours(client, volunteer_headers, "2026-10")
    assert hours["remaining"] == 0
    assert hours["progress_percent"] is None


def test_bad_month_returns_bad_request(client, app):
    _, volunteer_headers, _, _ = helpers._setup(client, app)

    for month in ("bad", "2026-13", "2026-1", "10-2026"):
        response = client.get(f"/api/volunteers/me?month={month}", headers=volunteer_headers)
        assert response.status_code == 400, month


# --- GET /api/volunteers/me/requests ------------------------------------------


def test_lists_only_requests_where_caller_is_volunteer(client, app):
    both_headers = helpers._auth_header(client, helpers.BOTH_ROLES)
    _, _, client_id, volunteer_id = helpers._setup(client, app)
    both_id = helpers._user_id(app, helpers.BOTH_ROLES["email"])
    helpers._seed(app, both_id, volunteer_id, helpers._future())  # sent as client
    later = helpers._seed(app, client_id, both_id, helpers._future() + timedelta(days=2))
    earlier = helpers._seed(app, client_id, both_id, helpers._future() + timedelta(days=1))

    response = client.get("/api/volunteers/me/requests", headers=both_headers)

    assert response.status_code == 200
    items = response.get_json()
    assert [item["id"] for item in items] == [earlier, later]
    for item in items:
        assert item["client_name"] == helpers.CLIENT["name"]
        for field in helpers.PRIVATE_FIELDS:
            assert field not in item


def test_filters_by_status_and_dates(client, app):
    _, volunteer_headers, client_id, volunteer_id = helpers._setup(client, app)
    base = helpers._future()
    pending = helpers._seed(app, client_id, volunteer_id, base)
    approved_soon = helpers._seed(
        app, client_id, volunteer_id, base + timedelta(days=1), status=APPROVED
    )
    approved_late = helpers._seed(
        app, client_id, volunteer_id, base + timedelta(days=20), status=APPROVED
    )

    def ids(query):
        response = client.get(f"/api/volunteers/me/requests?{query}", headers=volunteer_headers)
        assert response.status_code == 200
        return [item["id"] for item in response.get_json()]

    assert ids("status=pending") == [pending]
    assert ids("status=APPROVED") == [approved_soon, approved_late]
    to_day = (base + timedelta(days=5)).date().isoformat()
    assert ids(f"status=APPROVED&to={to_day}") == [approved_soon]
    from_day = (base + timedelta(days=1)).date().isoformat()
    assert ids(f"from={from_day}&to={to_day}") == [approved_soon]


def test_bad_filters_return_bad_request(client, app):
    _, volunteer_headers, _, _ = helpers._setup(client, app)

    for query in (
        "status=DONE",
        "from=2026-13-01",
        "to=tomorrow",
        "from=2026-11-10&to=2026-11-01",
    ):
        response = client.get(f"/api/volunteers/me/requests?{query}", headers=volunteer_headers)
        assert response.status_code == 400, query


def test_list_closes_ended_requests_first(client, app):
    _, volunteer_headers, client_id, volunteer_id = helpers._setup(client, app)
    expired = helpers._seed(app, client_id, volunteer_id, helpers._at(hours=-1))

    response = client.get(
        f"/api/volunteers/me/requests?status={PENDING}", headers=volunteer_headers
    )

    assert response.get_json() == []
    assert helpers._status(app, expired) == REJECTED
