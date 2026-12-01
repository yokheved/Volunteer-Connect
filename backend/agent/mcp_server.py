import sys
from pathlib import Path

from pydantic import BaseModel

BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ToolError

from agent.maps_client import travel_minutes
from app.errors import AppError
from app.extensions import db
from app.queries.check_volunteer_schedule import (
    CheckVolunteerSchedule,
    TravelTimeUnavailable,
)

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


if __name__ == "__main__":
    mcp.run()
