from datetime import date

from app.commands.close_ended_requests import CloseEndedRequests
from app.commands.create_volunteer_request import public_request
from app.errors import ForbiddenError, NotFoundError, ValidationError
from app.models.volunteer_request import STATUSES
from app.persistence.event_repository import EventRepository
from app.persistence.request_repository import RequestRepository
from app.persistence.user_repository import UserRepository


class ListVolunteerRequests:
    """Requests where the caller is the volunteer, with optional filters."""

    def __init__(
        self,
        users: UserRepository | None = None,
        requests: RequestRepository | None = None,
        events: EventRepository | None = None,
    ):
        self.users = users or UserRepository()
        self.requests = requests or RequestRepository()
        self.events = events or EventRepository()

    def execute(self, user_id: int, filters: dict) -> list[dict]:
        status = (filters.get("status") or "").strip().upper() or None
        if status is not None and status not in STATUSES:
            raise ValidationError(f"status must be one of: {', '.join(STATUSES)}")
        from_day = _parse_day(filters.get("from"), "from")
        to_day = _parse_day(filters.get("to"), "to")
        if from_day and to_day and from_day > to_day:
            raise ValidationError("from must not be after to")

        user = self.users.get_by_id(user_id)
        if user is None:
            raise NotFoundError("User not found")
        if "VOLUNTEER" not in user.roles():
            raise ForbiddenError("Volunteer role is required")

        # Statuses whose time has passed are updated before they are returned.
        CloseEndedRequests(self.requests, self.events).execute(user_id)

        names: dict[int, str] = {}

        def name_of(other_id: int) -> str:
            if other_id not in names:
                other = self.users.get_by_id(other_id)
                names[other_id] = other.name if other else ""
            return names[other_id]

        items = []
        for request in self.requests.list_for_volunteer(user.id, status, from_day, to_day):
            item = public_request(request)
            item["client_name"] = name_of(request.client_id)
            items.append(item)
        return items


def _parse_day(value: str | None, field: str) -> date | None:
    if value is None or not value.strip():
        return None
    try:
        return date.fromisoformat(value.strip())
    except ValueError as error:
        raise ValidationError(f"{field} must be a date in YYYY-MM-DD format") from error
