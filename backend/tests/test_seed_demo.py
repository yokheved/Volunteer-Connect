from datetime import date

from agent.constants import SEED_EMAIL_DOMAIN
from agent.rag.indexer import about_entry_id
from agent.scripts.seed_data import CLIENTS, VOLUNTEERS
from agent.scripts.seed_demo import run_seed, seed_email
from app.extensions import db
from app.models.availability import Availability
from app.models.domain_event import DomainEvent
from app.models.user import User
from app.models.volunteer_category import VolunteerCategory
from app.models.volunteer_request import COMPLETED, VolunteerRequest
from tests.rag_fakes import FakeStore, fake_embed

TODAY = date(2026, 12, 20)
TASK_COUNT = sum(len(volunteer["tasks"]) for volunteer in VOLUNTEERS)


def _count(model, *conditions):
    query = db.select(db.func.count()).select_from(model)
    for condition in conditions:
        query = query.where(condition)
    return db.session.execute(query).scalar()


def test_seed_adds_users_tasks_and_events(app):
    with app.app_context():
        counts = run_seed(FakeStore(), fake_embed, today=TODAY)

        assert counts["clients_created"] == len(CLIENTS)
        assert counts["volunteers_created"] == len(VOLUNTEERS)
        assert counts["tasks_created"] == TASK_COUNT
        assert _count(User, User.email.like(f"%@{SEED_EMAIL_DOMAIN}")) == len(CLIENTS) + len(VOLUNTEERS)
        assert _count(VolunteerRequest, VolunteerRequest.status == COMPLETED) == TASK_COUNT
        assert _count(VolunteerCategory) == sum(len(v["categories"]) for v in VOLUNTEERS)
        assert _count(Availability) == sum(len(v["availability"]) for v in VOLUNTEERS)
        assert _count(DomainEvent, DomainEvent.event_type == "VolunteerRequestCompleted") == TASK_COUNT
        assert _count(DomainEvent, DomainEvent.event_type == "VolunteerRequestApproved") == TASK_COUNT


def test_every_seed_volunteer_has_an_about_me_entry(app):
    with app.app_context():
        store = FakeStore()
        run_seed(store, fake_embed, today=TODAY)

        for volunteer in VOLUNTEERS:
            user = db.session.execute(
                db.select(User).where(User.email == seed_email(volunteer["key"]))
            ).scalar_one()
            assert store.entries[about_entry_id(user.id)]["content"] == volunteer["about_me"]
        tasks = [entry for entry in store.entries.values() if entry["type"] == "completed_task"]
        assert len(tasks) == TASK_COUNT


def test_completed_tasks_are_in_the_past(app):
    with app.app_context():
        run_seed(FakeStore(), fake_embed, today=TODAY)

        latest = db.session.execute(db.select(db.func.max(VolunteerRequest.date))).scalar()
        assert latest < TODAY


def test_second_run_adds_nothing(app):
    with app.app_context():
        store = FakeStore()
        run_seed(store, fake_embed, today=TODAY)
        users_before = _count(User)
        events_before = _count(DomainEvent)

        counts = run_seed(store, fake_embed, today=TODAY)

        assert counts["clients_created"] == 0
        assert counts["volunteers_created"] == 0
        assert counts["volunteers_skipped"] == len(VOLUNTEERS)
        assert counts["tasks_created"] == 0
        assert counts["entries_indexed"] == 0
        assert _count(User) == users_before
        assert _count(DomainEvent) == events_before
