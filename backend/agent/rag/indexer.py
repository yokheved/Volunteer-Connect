import json

from agent.constants import DOMAIN_EVENTS_CURSOR, INDEX_BATCH_SIZE
from app.models.volunteer_request import COMPLETED
from app.persistence.event_repository import EventRepository
from app.persistence.request_repository import RequestRepository
from app.persistence.user_repository import UserRepository

ABOUT_ME = "about_me"
COMPLETED_TASK = "completed_task"
PROFILE_EVENTS = ("UserRegistered", "UserProfileUpdated")
TASK_COMPLETED_EVENT = "VolunteerRequestCompleted"


def about_entry_id(volunteer_id: int) -> str:
    return f"vol-{volunteer_id}-about"


def task_entry_id(volunteer_id: int, request_id: int) -> str:
    return f"vol-{volunteer_id}-task-{request_id}"


def index_new_events(
    store,
    embed,
    batch_size: int = INDEX_BATCH_SIZE,
    events: EventRepository | None = None,
    users: UserRepository | None = None,
    requests: RequestRepository | None = None,
) -> int:
    """Brings the vector database up to date with the domain events.

    Returns how many entries were written or deleted. On an error nothing from
    the failing batch is saved and the cursor stays, so the next run retries.
    """
    events = events or EventRepository()
    users = users or UserRepository()
    requests = requests or RequestRepository()

    changed = 0
    while True:
        cursor = store.get_cursor(DOMAIN_EVENTS_CURSOR)
        batch = events.list_after(cursor, batch_size)
        if not batch:
            return changed

        pending: dict[str, dict] = {}
        removed: set[str] = set()
        for event in batch:
            for entry_id, entry in _changes_for(event, users, requests):
                if entry is None:
                    pending.pop(entry_id, None)
                    removed.add(entry_id)
                else:
                    removed.discard(entry_id)
                    pending[entry_id] = entry

        try:
            entries = list(pending.values())
            vectors = embed([entry["content"] for entry in entries])
            for entry, vector in zip(entries, vectors):
                entry["embedding"] = vector
            store.upsert(entries)
            store.delete(sorted(removed))
            store.set_cursor(DOMAIN_EVENTS_CURSOR, batch[-1].id)
            store.commit()
        except Exception:
            store.rollback()
            raise
        changed += len(entries) + len(removed)


def _changes_for(event, users, requests):
    """(entry id, entry) pairs for one event. An entry of None means delete."""
    data = _event_data(event)

    if event.event_type in PROFILE_EVENTS:
        user_id = data.get("user_id", event.aggregate_id)
        user = users.get_by_id(user_id)
        entry_id = about_entry_id(user_id)
        about_me = (user.about_me or "").strip() if user is not None else ""
        if user is None or "VOLUNTEER" not in user.roles() or not about_me:
            return [(entry_id, None)]
        return [
            (
                entry_id,
                {
                    "id": entry_id,
                    "volunteer_id": user.id,
                    "type": ABOUT_ME,
                    "category": None,
                    "content": about_me,
                },
            )
        ]

    if event.event_type == TASK_COMPLETED_EVENT:
        request = requests.get_by_id(data.get("request_id", event.aggregate_id))
        if request is None or request.status != COMPLETED:
            return []
        entry_id = task_entry_id(request.volunteer_id, request.id)
        return [
            (
                entry_id,
                {
                    "id": entry_id,
                    "volunteer_id": request.volunteer_id,
                    "type": COMPLETED_TASK,
                    "category": request.category,
                    "content": f"{request.category}: {request.description}",
                },
            )
        ]

    return []


def _event_data(event) -> dict:
    try:
        data = json.loads(event.event_data)
    except (TypeError, json.JSONDecodeError):
        return {}
    return data if isinstance(data, dict) else {}
