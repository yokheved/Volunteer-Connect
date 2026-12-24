import json

from app.errors import NotFoundError
from app.models.matching_request import MatchingRequest
from app.persistence.matching_repository import MatchingRepository


class GetMatchingRequest:
    """A client's matching request and, once the agent is done, its result."""

    def __init__(self, matchings: MatchingRepository | None = None):
        self.matchings = matchings or MatchingRepository()

    def execute(self, user_id: int, matching_id: int) -> dict:
        matching = self.matchings.get_by_id(matching_id)
        if matching is None or matching.client_id != user_id:
            raise NotFoundError("Matching request not found")
        return public_matching(matching)


def public_matching(matching: MatchingRequest) -> dict:
    return {
        "id": matching.id,
        "status": matching.status,
        "category": matching.category,
        "description": matching.description,
        "date": matching.date.isoformat() if matching.date else None,
        "start_time": matching.start_time.strftime("%H:%M") if matching.start_time else None,
        "duration": matching.duration,
        "radius_km": matching.radius_km,
        "result": json.loads(matching.result) if matching.result else None,
        "error": matching.error,
        "created_at": matching.created_at.isoformat(),
        "updated_at": matching.updated_at.isoformat(),
    }
