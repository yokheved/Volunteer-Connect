from datetime import datetime, timedelta

from app.errors import NotFoundError, ValidationError
from app.models.volunteer_request import VolunteerRequest
from app.persistence.request_repository import RequestRepository
from app.persistence.user_repository import UserRepository
from app.services.request_time import activity_end, activity_start, overlaps

MISSING_TRAVEL = "The travel time was not provided."


class CheckVolunteerSchedule:
    """Whether one volunteer can take one request without a schedule conflict."""

    def __init__(
        self,
        users: UserRepository | None = None,
        requests: RequestRepository | None = None,
    ):
        self.users = users or UserRepository()
        self.requests = requests or RequestRepository()

    def execute(self, volunteer_id: int, request_id: int, travel: list) -> dict:
        trips = _parse_travel(travel)
        _require_id("volunteer_id", volunteer_id)
        _require_id("request_id", request_id)

        user = self.users.get_by_id(volunteer_id)
        if user is None:
            raise NotFoundError("User not found")
        if "VOLUNTEER" not in user.roles():
            raise ValidationError("Volunteer role is required")

        task = self.requests.get_by_id(request_id)
        if task is None:
            raise NotFoundError("Request not found")

        approved = [
            item
            for item in self.requests.list_approved_for_volunteer_on(
                volunteer_id, task.date
            )
            if item.id != task.id
        ]
        task_start = activity_start(task)
        task_end = activity_end(task)

        if any(overlaps(task, other) for other in approved):
            return {
                "available": False,
                "explanation": "This task overlaps an approved commitment.",
            }

        notes: list[str] = []
        previous = _latest_ending_at_or_before(approved, task_start)
        if previous is None:
            minutes = _trip_minutes(
                trips, user.google_place_id, task.google_place_id
            )
            if minutes is None:
                return {"available": False, "explanation": MISSING_TRAVEL}
            notes.append(f"Travel from home is {minutes} minutes.")
        else:
            minutes = _trip_minutes(
                trips, previous.google_place_id, task.google_place_id
            )
            if minutes is None:
                return {"available": False, "explanation": MISSING_TRAVEL}
            gap = task_start - activity_end(previous)
            if gap < timedelta(minutes=minutes):
                return _not_enough_time("from the previous approved task", gap, minutes)
            notes.append(
                f"Travel from the previous approved task is {minutes} minutes."
            )

        following = _earliest_starting_at_or_after(approved, task_end)
        if following is not None:
            minutes = _trip_minutes(
                trips, task.google_place_id, following.google_place_id
            )
            if minutes is None:
                return {"available": False, "explanation": MISSING_TRAVEL}
            gap = activity_start(following) - task_end
            if gap < timedelta(minutes=minutes):
                return _not_enough_time("to the next approved task", gap, minutes)
            notes.append(f"Travel to the next approved task is {minutes} minutes.")

        return {
            "available": True,
            "explanation": "No approved commitment conflicts. " + " ".join(notes),
        }


def _require_id(name: str, value: object) -> None:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValidationError(f"{name} must be an integer")


def _parse_travel(travel: object) -> list[tuple[str, str, int]]:
    if not isinstance(travel, list):
        raise ValidationError("travel must be a list")
    parsed: list[tuple[str, str, int]] = []
    for item in travel:
        if not isinstance(item, dict):
            raise ValidationError(
                "each travel trip must include from_place_id, to_place_id, and minutes"
            )
        origin = item.get("from_place_id")
        destination = item.get("to_place_id")
        minutes = item.get("minutes")
        if not isinstance(origin, str) or not origin.strip():
            raise ValidationError("from_place_id is required")
        if not isinstance(destination, str) or not destination.strip():
            raise ValidationError("to_place_id is required")
        if isinstance(minutes, bool) or not isinstance(minutes, int) or minutes < 0:
            raise ValidationError("minutes must be a whole number of 0 or more")
        parsed.append((origin.strip(), destination.strip(), minutes))
    return parsed


def _trip_minutes(
    trips: list[tuple[str, str, int]], origin: str | None, destination: str | None
) -> int | None:
    if origin is None or destination is None:
        return None
    origin = origin.strip()
    destination = destination.strip()
    if not origin or not destination:
        return None
    for from_place_id, to_place_id, minutes in trips:
        if from_place_id == origin and to_place_id == destination:
            return minutes
    return None


def _latest_ending_at_or_before(
    approved: list[VolunteerRequest], task_start: datetime
) -> VolunteerRequest | None:
    candidates = [item for item in approved if activity_end(item) <= task_start]
    if not candidates:
        return None
    return max(candidates, key=lambda item: (activity_end(item), item.id))


def _earliest_starting_at_or_after(
    approved: list[VolunteerRequest], task_end: datetime
) -> VolunteerRequest | None:
    candidates = [item for item in approved if activity_start(item) >= task_end]
    if not candidates:
        return None
    return min(candidates, key=lambda item: (activity_start(item), item.id))


def _not_enough_time(direction: str, gap: timedelta, minutes: int) -> dict:
    gap_minutes = int(gap.total_seconds() // 60)
    return {
        "available": False,
        "explanation": (
            f"Not enough time to travel {direction}. "
            f"The gap is {gap_minutes} minutes and travel takes {minutes} minutes."
        ),
    }
