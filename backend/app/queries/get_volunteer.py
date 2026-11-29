import calendar
import re
from datetime import date

from app.commands.close_ended_requests import CloseEndedRequests
from app.errors import ForbiddenError, NotFoundError, ValidationError
from app.persistence.availability_repository import AvailabilityRepository
from app.persistence.category_repository import CategoryRepository
from app.persistence.event_repository import EventRepository
from app.persistence.request_repository import RequestRepository
from app.persistence.user_repository import UserRepository
from app.services import request_time

MONTH_PATTERN = re.compile(r"^(\d{4})-(\d{2})$")


class GetVolunteer:
    """The caller's volunteer data, including hours completed in one month."""

    def __init__(
        self,
        users: UserRepository | None = None,
        categories: CategoryRepository | None = None,
        availability: AvailabilityRepository | None = None,
        requests: RequestRepository | None = None,
        events: EventRepository | None = None,
    ):
        self.users = users or UserRepository()
        self.categories = categories or CategoryRepository()
        self.availability = availability or AvailabilityRepository()
        self.requests = requests or RequestRepository()
        self.events = events or EventRepository()

    def execute(self, user_id: int, month: str | None = None) -> dict:
        year, month_number = self._parse_month(month)

        user = self.users.get_by_id(user_id)
        if user is None:
            raise NotFoundError("User not found")
        if "VOLUNTEER" not in user.roles():
            raise ForbiddenError("Volunteer role is required")

        # Activities whose end time has passed count as completed.
        CloseEndedRequests(self.requests, self.events).execute(user_id)

        last = calendar.monthrange(year, month_number)[1]
        completed = self.requests.completed_hours_between(
            user.id, date(year, month_number, 1), date(year, month_number, last)
        )
        goal = user.monthly_hours_goal

        return {
            "id": user.id,
            "name": user.name,
            "about_me": user.about_me,
            "categories": self.categories.list_for_volunteer(user.id),
            "availability": self.availability.list_for_volunteer(user.id),
            "monthly_hours": {
                "month": f"{year:04d}-{month_number:02d}",
                "goal": goal,
                "completed": completed,
                "remaining": None if goal is None else max(goal - completed, 0),
                "progress_percent": (
                    min(round(completed / goal * 100), 100) if goal else None
                ),
            },
        }

    @staticmethod
    def _parse_month(month: str | None) -> tuple[int, int]:
        if month is None or not month.strip():
            current = request_time.now()
            return current.year, current.month
        match = MONTH_PATTERN.match(month.strip())
        if not match or not 1 <= int(match.group(2)) <= 12:
            raise ValidationError("month must be in YYYY-MM format")
        return int(match.group(1)), int(match.group(2))
