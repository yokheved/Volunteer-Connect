import sys
from pathlib import Path

from pydantic import BaseModel, Field

BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ToolError

from app.errors import AppError
from app.extensions import db
from app.queries.check_volunteer_schedule import CheckVolunteerSchedule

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


class TravelTrip(BaseModel):
    """One trip the agent already measured. This tool does not call Google."""

    from_place_id: str = Field(description="Google Place ID of the origin")
    to_place_id: str = Field(description="Google Place ID of the destination")
    minutes: int = Field(ge=0, description="Travel minutes already returned for this trip")


class ScheduleCheckResult(BaseModel):
    available: bool
    explanation: str


def _flask_app():
    global _application
    if _application is None:
        from app import create_app

        _application = create_app()
    return _application


def _trip_dicts(travel: list[TravelTrip]) -> list[dict]:
    dumped = []
    for trip in travel:
        if isinstance(trip, TravelTrip):
            dumped.append(trip.model_dump())
        else:
            dumped.append(trip)
    return dumped


@mcp.tool(
    name="check_volunteer_schedule",
    description=(
        "Decide whether one volunteer can take one request without a schedule conflict. "
        "Compares approved commitments with the trip minutes supplied in travel. "
        "Each trip has from_place_id, to_place_id, and minutes. "
        "Does not call Google Maps and does not approve or reject the request."
    ),
)
def check_volunteer_schedule(
    volunteer_id: int,
    request_id: int,
    travel: list[TravelTrip],
) -> ScheduleCheckResult:
    try:
        with _flask_app().app_context():
            try:
                result = CheckVolunteerSchedule().execute(
                    volunteer_id, request_id, _trip_dicts(travel)
                )
            finally:
                db.session.remove()
    except AppError as error:
        raise ToolError(error.message) from error
    return ScheduleCheckResult(**result)


if __name__ == "__main__":
    mcp.run()
