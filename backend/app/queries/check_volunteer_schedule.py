import re
from datetime import datetime, time, timedelta

from app.commands.update_volunteer_availability import TIME_PATTERN
from app.errors import NotFoundError, ValidationError
from app.models.volunteer_request import VolunteerRequest
from app.persistence.availability_repository import AvailabilityRepository
from app.persistence.request_repository import RequestRepository
from app.persistence.user_repository import UserRepository
from app.services.availability_match import weekday_name
from app.services.request_time import activity_end, activity_start

DATE_PATTERN = re.compile(r"^\d{4}-\d{2}-\d{2}$")
TIMESLOT_PATTERN = re.compile(
    rf"^({TIME_PATTERN.pattern[1:-1]})-({TIME_PATTERN.pattern[1:-1]})$"
)


class TravelTimeUnavailable(Exception):
    """Google Maps cannot be used for this check."""


class TravelRouteMissing(Exception):
    """One route did not include a usable duration."""


class CheckVolunteerSchedule:
    """Whether one volunteer can cover one timeslot at the client's place."""

    def __init__(
        self,
        users: UserRepository | None = None,
        availability: AvailabilityRepository | None = None,
        requests: RequestRepository | None = None,
        travel_minutes=None,
    ):
        self.users = users or UserRepository()
        self.availability = availability or AvailabilityRepository()
        self.requests = requests or RequestRepository()
        self.travel_minutes = travel_minutes

    def execute(self, client_id: int, volunteer_id: int, when: dict) -> dict:
        if self.travel_minutes is None:
            raise ValidationError("A travel time source is required")
        _require_id("client_id", client_id)
        _require_id("volunteer_id", volunteer_id)
        start, end = _parse_when(when)

        client = self.users.get_by_id(client_id)
        if client is None:
            raise NotFoundError("User not found")
        if "CLIENT" not in client.roles():
            raise ValidationError("Client role is required")
        client_place = _place_id(client.google_place_id)
        if client_place is None:
            raise ValidationError("The client has no saved place")

        volunteer = self.users.get_by_id(volunteer_id)
        if volunteer is None:
            raise NotFoundError("User not found")
        if "VOLUNTEER" not in volunteer.roles():
            raise ValidationError("Volunteer role is required")

        if not _slot_in_availability(
            self.availability.list_for_volunteer(volunteer.id), start, end
        ):
            return _result(
                False, "The timeslot is outside the volunteer's saved availability."
            )

        approved = self.requests.list_approved_for_volunteer_on(
            volunteer.id, start.date()
        )
        if any(_overlaps_slot(item, start, end) for item in approved):
            return _result(False, "This timeslot overlaps an approved volunteering task.")

        previous = _latest_ending_at_or_before(approved, start)
        following = _earliest_starting_at_or_after(approved, end)
        notes = []

        if previous is not None:
            blocked = self._travel_block(
                _place_id(previous.google_place_id),
                client_place,
                activity_end(previous),
                start,
                "from the previous approved task",
                before=True,
            )
            if blocked is not None:
                return blocked
            notes.append(
                f"Travel from the previous approved task is "
                f"{self._last_minutes} minutes and fits before the timeslot."
            )
        else:
            notes.append("There is no earlier approved task.")

        if following is not None:
            blocked = self._travel_block(
                client_place,
                _place_id(following.google_place_id),
                end,
                activity_start(following),
                "to the next approved task",
                before=False,
            )
            if blocked is not None:
                return blocked
            notes.append(
                f"Travel to the next approved task is "
                f"{self._last_minutes} minutes and fits after the timeslot."
            )
        else:
            notes.append("There is no later approved task.")

        label = f"{start.strftime('%H:%M')}-{end.strftime('%H:%M')}"
        return _result(
            True,
            f"The {label} timeslot does not overlap an approved task. "
            + " ".join(notes),
        )

    def _travel_block(
        self,
        origin,
        destination,
        moment,
        boundary,
        direction: str,
        before: bool,
    ) -> dict | None:
        if origin is None or destination is None:
            return _result(False, "Google Maps did not return a travel time.")
        try:
            minutes = self.travel_minutes(origin, destination)
        except TravelTimeUnavailable:
            raise
        except TravelRouteMissing:
            return _result(False, "Google Maps did not return a travel time.")
        if not isinstance(minutes, int) or isinstance(minutes, bool) or minutes < 0:
            return _result(False, "Google Maps did not return a travel time.")
        self._last_minutes = minutes
        if before:
            collides = moment + timedelta(minutes=minutes) > boundary
            edge = "finish"
        else:
            collides = moment + timedelta(minutes=minutes) > boundary
            edge = "start"
        if collides:
            return _result(
                False,
                f"Travel {direction} is {minutes} minutes, which runs into that task's {edge}.",
            )
        return None


def _result(available: bool, explanation: str) -> dict:
    return {"available": available, "explanation": explanation}


def _require_id(name: str, value: object) -> None:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValidationError(f"{name} must be an integer")


def _parse_when(when: dict) -> tuple[datetime, datetime]:
    if not isinstance(when, dict):
        raise ValidationError("date and timeslot are required")
    date_text = when.get("date")
    slot = when.get("timeslot")
    if not isinstance(date_text, str) or not DATE_PATTERN.fullmatch(date_text.strip()):
        raise ValidationError("date must be YYYY-MM-DD")
    if not isinstance(slot, str) or not TIMESLOT_PATTERN.fullmatch(slot.strip()):
        raise ValidationError("timeslot must be HH:MM-HH:MM on a 24-hour clock")
    try:
        day = datetime.strptime(date_text.strip(), "%Y-%m-%d").date()
    except ValueError as error:
        raise ValidationError("date must be YYYY-MM-DD") from error
    start_text, end_text = slot.strip().split("-")
    start = datetime.combine(day, _clock(start_text))
    end = datetime.combine(day, _clock(end_text))
    if end <= start:
        raise ValidationError("timeslot end must be after its start")
    return start, end


def _clock(value: str) -> time:
    hour, minute = value.split(":")
    return time(int(hour), int(minute))


def _place_id(value: str | None) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def _minutes(value: datetime) -> int:
    return value.hour * 60 + value.minute


def _slot_in_availability(windows: list[dict], start: datetime, end: datetime) -> bool:
    weekday = weekday_name(start.date())
    slot_start = _minutes(start)
    slot_end = _minutes(end)
    for window in windows:
        if window["day_of_week"] != weekday:
            continue
        window_start = _hhmm(window["start_time"])
        window_end = _hhmm(window["end_time"])
        if window_start <= slot_start and slot_end <= window_end:
            return True
    return False


def _hhmm(value: str) -> int:
    hour, minute = value.split(":")
    return int(hour) * 60 + int(minute)


def _overlaps_slot(request: VolunteerRequest, start: datetime, end: datetime) -> bool:
    return activity_start(request) < end and start < activity_end(request)


def _latest_ending_at_or_before(
    approved: list[VolunteerRequest], moment: datetime
) -> VolunteerRequest | None:
    candidates = [item for item in approved if activity_end(item) <= moment]
    if not candidates:
        return None
    return max(candidates, key=lambda item: (activity_end(item), item.id))


def _earliest_starting_at_or_after(
    approved: list[VolunteerRequest], moment: datetime
) -> VolunteerRequest | None:
    candidates = [item for item in approved if activity_start(item) >= moment]
    if not candidates:
        return None
    return min(candidates, key=lambda item: (activity_start(item), item.id))
