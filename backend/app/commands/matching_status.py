import json

from app.models.domain_event import DomainEvent
from app.models.matching_request import DONE, FAILED, PROCESSING, QUEUED, MatchingRequest
from app.persistence.event_repository import EventRepository
from app.persistence.matching_repository import MatchingRepository
from app.persistence.session import commit, rollback

# Longest error text stored on a failed matching request.
MAX_ERROR_LENGTH = 500


class _MatchingTransition:
    def __init__(
        self,
        matchings: MatchingRepository | None = None,
        events: EventRepository | None = None,
    ):
        self.matchings = matchings or MatchingRepository()
        self.events = events or EventRepository()

    def _move(self, matching_id, from_status, to_status, event_type, data, **values) -> bool:
        try:
            if not self.matchings.transition_status(
                matching_id, from_status, to_status, **values
            ):
                rollback()
                return False
            self.events.add(
                DomainEvent(
                    aggregate_type="MatchingRequest",
                    aggregate_id=matching_id,
                    event_type=event_type,
                    event_data=json.dumps(
                        {
                            "matching_id": matching_id,
                            "previous_status": from_status,
                            "status": to_status,
                            **data,
                        }
                    ),
                )
            )
            commit()
        except Exception:
            rollback()
            raise
        return True


class ClaimNextMatchingRequest(_MatchingTransition):
    """The agent takes the oldest QUEUED request. Two workers never get the same one."""

    def execute(self) -> MatchingRequest | None:
        while True:
            matching = self.matchings.oldest_with_status(QUEUED)
            if matching is None:
                return None
            if self._move(matching.id, QUEUED, PROCESSING, "MatchingStarted", {}):
                return self.matchings.get_by_id(matching.id)
            # Another worker claimed it first; try the next one.


class CompleteMatchingRequest(_MatchingTransition):
    def execute(self, matching_id: int, volunteers: list[dict]) -> bool:
        return self._move(
            matching_id,
            PROCESSING,
            DONE,
            "MatchingCompleted",
            {"volunteer_ids": [item["volunteer_id"] for item in volunteers]},
            result=json.dumps(volunteers, ensure_ascii=False),
            error=None,
        )


class FailMatchingRequest(_MatchingTransition):
    def execute(self, matching_id: int, error: str) -> bool:
        message = (error or "Matching failed").strip()[:MAX_ERROR_LENGTH]
        return self._move(
            matching_id,
            PROCESSING,
            FAILED,
            "MatchingFailed",
            {"error": message},
            error=message,
        )
