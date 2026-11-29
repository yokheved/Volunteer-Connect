from datetime import date

from app.errors import ValidationError
from app.models.volunteer_request import STATUSES


def parse_request_filters(filters: dict) -> tuple[str | None, date | None, date | None]:
    """Validates the status / from / to query filters shared by the request lists."""
    status = (filters.get("status") or "").strip().upper() or None
    if status is not None and status not in STATUSES:
        raise ValidationError(f"status must be one of: {', '.join(STATUSES)}")
    from_day = _parse_day(filters.get("from"), "from")
    to_day = _parse_day(filters.get("to"), "to")
    if from_day and to_day and from_day > to_day:
        raise ValidationError("from must not be after to")
    return status, from_day, to_day


def _parse_day(value: str | None, field: str) -> date | None:
    if value is None or not value.strip():
        return None
    try:
        return date.fromisoformat(value.strip())
    except ValueError as error:
        raise ValidationError(f"{field} must be a date in YYYY-MM-DD format") from error
