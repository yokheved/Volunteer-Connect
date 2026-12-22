import sys
from pathlib import Path

from pydantic import BaseModel

BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ToolError

from agent.maps_client import travel_minutes
from app.errors import AppError, ValidationError
from app.extensions import db
from app.persistence.user_repository import UserRepository
from app.queries.check_volunteer_schedule import (
    TIMESLOT_PATTERN,
    CheckVolunteerSchedule,
    TravelTimeUnavailable,
)
from app.queries.search_volunteers import SearchVolunteers

mcp = MCPServer("volunteer-connect")
# Names only. mcp dev passes these through cmd.exe, which treats < and > as redirection.
mcp.dependencies.extend(
    [
        "flask",
        "flask-sqlalchemy",
        "flask-jwt-extended",
        "flask-cors",
        "python-dotenv",
        "pyodbc",
        "marshmallow",
        "werkzeug",
    ]
)

_application = None


class ScheduleCheckResult(BaseModel):
    available: bool
    explanation: str


class VolunteerSearchResult(BaseModel):
    volunteers: list[dict]


def _flask_app():
    global _application
    if _application is None:
        from app import create_app

        _application = create_app()
    return _application


@mcp.tool(
    name="check_volunteer_schedule",
    description=(
        "Check whether one volunteer can work a timeslot on a date at the "
        "client's saved place. Arguments are date, timeslot (HH:MM-HH:MM), "
        "client_id, and volunteer_id. Uses that volunteer's approved tasks "
        "and Google Maps travel from the previous task to the client and "
        "from the client to the next task. Does not take a request id or "
        "precomputed minutes, and does not create or change a request."
    ),
)
def check_volunteer_schedule(
    date: str, timeslot: str, client_id: int, volunteer_id: int
) -> ScheduleCheckResult:
    try:
        with _flask_app().app_context():
            try:
                result = CheckVolunteerSchedule(travel_minutes=travel_minutes).execute(
                    client_id,
                    volunteer_id,
                    {"date": date, "timeslot": timeslot},
                )
            finally:
                db.session.remove()
    except (AppError, TravelTimeUnavailable) as error:
        raise ToolError(str(error)) from error
    return ScheduleCheckResult(**result)


@mcp.tool(
    name="search_volunteers",
    description=(
        "Search volunteers for one client with the hard rules. Arguments are "
        "client_id and optional category, date (YYYY-MM-DD), timeslot "
        "(HH:MM-HH:MM), and radius_km (1-100). Date and timeslot must be sent "
        "together; then only volunteers whose weekly availability covers the "
        "whole timeslot and who have no approved task overlapping it are "
        "returned. radius_km uses the client's stored coordinates and is "
        "omitted when there is no geographic filter. Does not take a request "
        "id or coordinates, does not call Google, and does not create or "
        "change a request. client_id must be the authenticated client's id."
    ),
)
def search_volunteers(
    client_id: int,
    category: str | None = None,
    date: str | None = None,
    timeslot: str | None = None,
    radius_km: float | None = None,
) -> VolunteerSearchResult:
    try:
        with _flask_app().app_context():
            try:
                result = SearchVolunteers().execute(
                    client_id,
                    _search_filters(
                        client_id, category, date, timeslot, radius_km
                    ),
                )
            finally:
                db.session.remove()
    except AppError as error:
        raise ToolError(str(error)) from error
    return VolunteerSearchResult(**result)


def _search_filters(
    client_id: int,
    category: str | None,
    date: str | None,
    timeslot: str | None,
    radius_km: float | None,
) -> dict:
    filters = {}
    for key, value in (("category", category), ("date", date)):
        text = (value or "").strip()
        if text:
            filters[key] = text

    slot = (timeslot or "").strip()
    if bool(slot) != ("date" in filters):
        raise ValidationError("date and timeslot must be sent together")
    if slot:
        if not TIMESLOT_PATTERN.fullmatch(slot):
            raise ValidationError("timeslot must be HH:MM-HH:MM on a 24-hour clock")
        filters["start_time"], filters["end_time"] = slot.split("-")
    if radius_km is None:
        return filters

    client = UserRepository().get_by_id(client_id)
    if client is not None and (client.latitude is None or client.longitude is None):
        raise ValidationError("The client has no stored coordinates")
    if client is not None:
        filters["latitude"] = str(client.latitude)
        filters["longitude"] = str(client.longitude)
        filters["radius_km"] = str(radius_km)
    return filters


if __name__ == "__main__":
    mcp.run()
