import json
from datetime import datetime, time as dt_time

from marshmallow import (
    RAISE,
    Schema,
    ValidationError as MarshmallowValidationError,
    fields,
    pre_load,
    validate,
)

from app.commands.create_volunteer_request import DATE_PATTERN
from app.commands.register_user import format_schema_errors
from app.commands.text_rules import MIN_TEXT_LENGTH
from app.commands.update_volunteer_availability import TIME_PATTERN
from app.commands.update_volunteer_categories import ALLOWED_CATEGORIES
from app.errors import ForbiddenError, NotFoundError, ValidationError
from app.models.domain_event import DomainEvent
from app.models.matching_request import QUEUED, MatchingRequest
from app.persistence.event_repository import EventRepository
from app.persistence.matching_repository import MatchingRepository
from app.persistence.session import commit, flush, rollback
from app.persistence.user_repository import UserRepository
from app.queries.search_volunteers import MAX_RADIUS_KM, MIN_RADIUS_KM
from app.services import request_time

TIMESLOT_FIELDS = ("date", "start_time", "duration")
MAX_DURATION_HOURS = 12


class CreateMatchingRequestSchema(Schema):
    class Meta:
        unknown = RAISE

    category = fields.Str(required=True, validate=validate.Length(min=1, max=100))
    description = fields.Str(
        required=True,
        validate=validate.Length(
            min=MIN_TEXT_LENGTH,
            max=2000,
            error=f"description must be {MIN_TEXT_LENGTH} to 2000 characters",
        ),
    )
    date = fields.Str(load_default=None)
    start_time = fields.Str(load_default=None)
    duration = fields.Integer(
        load_default=None, validate=validate.Range(min=1, max=MAX_DURATION_HOURS)
    )
    radius_km = fields.Float(
        load_default=None, validate=validate.Range(min=MIN_RADIUS_KM, max=MAX_RADIUS_KM)
    )

    @pre_load
    def strip_text_fields(self, data, **_kwargs):
        if not isinstance(data, dict):
            return data
        stripped = dict(data)
        for key in ("category", "description", "date", "start_time"):
            value = stripped.get(key)
            if isinstance(value, str):
                stripped[key] = value.strip() or None
        return stripped


class CreateMatchingRequest:
    """A client asks the matching agent for volunteers. The agent works on it later."""

    def __init__(
        self,
        users: UserRepository | None = None,
        matchings: MatchingRepository | None = None,
        events: EventRepository | None = None,
    ):
        self.users = users or UserRepository()
        self.matchings = matchings or MatchingRepository()
        self.events = events or EventRepository()

    def execute(self, user_id: int, data: dict) -> dict:
        client = self.users.get_by_id(user_id)
        if client is None:
            raise NotFoundError("User not found")
        if "CLIENT" not in client.roles():
            raise ForbiddenError("Client role is required")

        payload = self._validate(data)
        if payload["radius_km"] is not None and (
            client.latitude is None or client.longitude is None
        ):
            raise ValidationError("Set your profile address to search by radius")

        matching = MatchingRequest(
            client_id=client.id,
            category=payload["category"],
            description=payload["description"],
            date=payload["date"],
            start_time=payload["start_time"],
            duration=payload["duration"],
            radius_km=payload["radius_km"],
            status=QUEUED,
        )
        try:
            self.matchings.add(matching)
            flush()
            self.events.add(
                DomainEvent(
                    aggregate_type="MatchingRequest",
                    aggregate_id=matching.id,
                    event_type="MatchingRequested",
                    event_data=json.dumps(
                        {
                            "matching_id": matching.id,
                            "client_id": client.id,
                            "category": matching.category,
                            "date": matching.date.isoformat() if matching.date else None,
                            "start_time": (
                                matching.start_time.strftime("%H:%M")
                                if matching.start_time
                                else None
                            ),
                            "duration": matching.duration,
                            "radius_km": matching.radius_km,
                        }
                    ),
                )
            )
            body = {"id": matching.id, "status": QUEUED}
            commit()
        except Exception:
            rollback()
            raise
        return body

    def _validate(self, data: dict) -> dict:
        raw = data if isinstance(data, dict) else {}
        try:
            payload = CreateMatchingRequestSchema().load(raw)
        except MarshmallowValidationError as error:
            raise ValidationError(format_schema_errors(error.messages)) from error

        if payload["category"] not in ALLOWED_CATEGORIES:
            raise ValidationError(f"Unknown category: {payload['category']}")

        sent = [field for field in TIMESLOT_FIELDS if payload[field] is not None]
        if sent and len(sent) != len(TIMESLOT_FIELDS):
            raise ValidationError("date, start_time and duration must be sent together")

        day = start = None
        if sent:
            if not DATE_PATTERN.fullmatch(payload["date"]):
                raise ValidationError("date must be YYYY-MM-DD")
            try:
                day = datetime.strptime(payload["date"], "%Y-%m-%d").date()
            except ValueError as error:
                raise ValidationError("date must be YYYY-MM-DD") from error
            if day < request_time.now().date():
                raise ValidationError("date cannot be in the past")
            if not TIME_PATTERN.fullmatch(payload["start_time"]):
                raise ValidationError("start_time must be HH:MM on a 24-hour clock")
            hour, minute = payload["start_time"].split(":")
            start = dt_time(int(hour), int(minute))
            end_minutes = start.hour * 60 + start.minute + payload["duration"] * 60
            if end_minutes > 24 * 60:
                raise ValidationError("The timeslot must end on the same day")

        return {
            "category": payload["category"],
            "description": payload["description"],
            "date": day,
            "start_time": start,
            "duration": payload["duration"],
            "radius_km": payload["radius_km"],
        }
