"""Schedule rules that need only the database, no travel time."""

from datetime import datetime

from app.models.volunteer_request import VolunteerRequest
from app.services.availability_match import weekday_name
from app.services.request_time import activity_end, activity_start


def slot_in_availability(windows: list[dict], start: datetime, end: datetime) -> bool:
    """The whole slot fits inside one of the volunteer's weekly windows."""
    weekday = weekday_name(start.date())
    slot_start = _minutes(start)
    slot_end = _minutes(end)
    for window in windows:
        if window["day_of_week"] != weekday:
            continue
        if _hhmm(window["start_time"]) <= slot_start and slot_end <= _hhmm(window["end_time"]):
            return True
    return False


def overlaps_slot(request: VolunteerRequest, start: datetime, end: datetime) -> bool:
    return activity_start(request) < end and start < activity_end(request)


def _minutes(value: datetime) -> int:
    return value.hour * 60 + value.minute


def _hhmm(value: str) -> int:
    hour, minute = value.split(":")
    return int(hour) * 60 + int(minute)
