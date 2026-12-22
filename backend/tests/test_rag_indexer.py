from datetime import date

import pytest

from agent.constants import DOMAIN_EVENTS_CURSOR
from agent.rag.indexer import about_entry_id, index_new_events, task_entry_id
from agent.scripts.seed_demo import _create_completed_tasks
from app.commands.register_user import RegisterUser
from app.commands.update_user_profile import UpdateUserProfile
from app.extensions import db
from app.models.domain_event import DomainEvent
from tests.place_data import FIXTURE_PLACE
from tests.rag_fakes import FakeStore, failing_embed, fake_embed

PASSWORD = "password"
REGISTERED_ABOUT = "I like helping neighbours with small everyday jobs."
SHOPPING_ABOUT = "I help older people with shopping and errands."


def _register(email, roles):
    payload = {
        "name": email.split("@")[0],
        "email": email,
        "password": PASSWORD,
        "confirm_password": PASSWORD,
        "phone": "0500000999",
        "roles": roles,
        **FIXTURE_PLACE,
    }
    if "VOLUNTEER" in roles:
        payload["about_me"] = REGISTERED_ABOUT
    return RegisterUser().execute(payload)


def _update(user, roles, **fields):
    UpdateUserProfile().execute(
        user.id,
        {
            "current_password": PASSWORD,
            "name": user.name,
            "phone": user.phone,
            "roles": list(roles),
            "address": user.address,
            "google_place_id": user.google_place_id,
            "latitude": user.latitude,
            "longitude": user.longitude,
            **fields,
        },
    )


def _set_about(user, about_me):
    _update(user, ["VOLUNTEER"], about_me=about_me)


def _last_event_id():
    return db.session.execute(db.select(db.func.max(DomainEvent.id))).scalar()


def test_about_me_is_indexed_with_its_volunteer(app):
    with app.app_context():
        volunteer = _register("about@example.com", ["VOLUNTEER"])
        _set_about(volunteer, SHOPPING_ABOUT)
        store = FakeStore()

        index_new_events(store, fake_embed)

        entry = store.entries[about_entry_id(volunteer.id)]
        assert entry["volunteer_id"] == volunteer.id
        assert entry["type"] == "about_me"
        assert entry["category"] is None
        assert entry["content"] == SHOPPING_ABOUT
        assert len(entry["embedding"]) == 1024


def test_a_new_about_me_replaces_the_old_one(app):
    with app.app_context():
        volunteer = _register("replace@example.com", ["VOLUNTEER"])
        store = FakeStore()
        index_new_events(store, fake_embed)

        _set_about(volunteer, SHOPPING_ABOUT)
        index_new_events(store, fake_embed)

        about = [entry for entry in store.entries.values() if entry["type"] == "about_me"]
        assert [entry["content"] for entry in about] == [SHOPPING_ABOUT]


def test_leaving_the_volunteer_role_deletes_the_entry(app):
    with app.app_context():
        volunteer = _register("clear@example.com", ["VOLUNTEER"])
        store = FakeStore()
        index_new_events(store, fake_embed)
        assert about_entry_id(volunteer.id) in store.entries

        _update(volunteer, ["CLIENT"])
        index_new_events(store, fake_embed)

        assert about_entry_id(volunteer.id) not in store.entries


def test_a_client_gets_no_entry(app):
    with app.app_context():
        _register("client@example.com", ["CLIENT"])
        store = FakeStore()

        index_new_events(store, fake_embed)

        assert store.entries == {}


def test_completed_task_is_indexed_with_category_and_description(app):
    with app.app_context():
        client = _register("task-client@example.com", ["CLIENT"])
        volunteer = _register("task-volunteer@example.com", ["VOLUNTEER"])
        _create_completed_tasks(
            volunteer,
            [("Shopping", 5, "09:00", 2, "Weekly groceries for my grandmother at home")],
            [client],
            date(2026, 12, 1),
        )
        store = FakeStore()

        index_new_events(store, fake_embed)

        tasks = [entry for entry in store.entries.values() if entry["type"] == "completed_task"]
        assert len(tasks) == 1
        assert tasks[0]["volunteer_id"] == volunteer.id
        assert tasks[0]["category"] == "Shopping"
        assert tasks[0]["content"] == "Shopping: Weekly groceries for my grandmother at home"
        assert tasks[0]["id"].startswith(f"vol-{volunteer.id}-task-")


def test_cursor_moves_to_the_last_event_and_a_rerun_does_nothing(app):
    with app.app_context():
        volunteer = _register("cursor@example.com", ["VOLUNTEER"])
        _set_about(volunteer, SHOPPING_ABOUT)
        store = FakeStore()

        index_new_events(store, fake_embed, batch_size=1)

        assert store.get_cursor(DOMAIN_EVENTS_CURSOR) == _last_event_id()
        assert index_new_events(store, fake_embed) == 0


def test_failing_embedder_keeps_the_cursor_and_saves_nothing(app):
    with app.app_context():
        volunteer = _register("fail@example.com", ["VOLUNTEER"])
        store = FakeStore()

        with pytest.raises(RuntimeError):
            index_new_events(store, failing_embed)

        assert store.get_cursor(DOMAIN_EVENTS_CURSOR) == 0
        assert store.entries == {}
        assert store.rollbacks == 1

        index_new_events(store, fake_embed)
        assert about_entry_id(volunteer.id) in store.entries


def test_task_entry_id_format():
    assert task_entry_id(7, 31) == "vol-7-task-31"
    assert about_entry_id(7) == "vol-7-about"
