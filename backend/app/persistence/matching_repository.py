from app.extensions import db
from app.models.matching_request import MatchingRequest
from app.models.user import utc_now


class MatchingRepository:
    def add(self, matching: MatchingRequest) -> None:
        db.session.add(matching)

    def get_by_id(self, matching_id: int) -> MatchingRequest | None:
        return db.session.get(MatchingRequest, matching_id)

    def oldest_with_status(self, status: str) -> MatchingRequest | None:
        return db.session.execute(
            db.select(MatchingRequest)
            .where(MatchingRequest.status == status)
            .order_by(MatchingRequest.id)
            .limit(1)
        ).scalar_one_or_none()

    def transition_status(
        self, matching_id: int, from_status: str, to_status: str, **values
    ) -> bool:
        """Change the status only if it is still from_status. Does not commit."""
        result = db.session.execute(
            db.update(MatchingRequest)
            .where(
                MatchingRequest.id == matching_id,
                MatchingRequest.status == from_status,
            )
            .values(status=to_status, updated_at=utc_now(), **values)
            .execution_options(synchronize_session=False)
        )
        return result.rowcount == 1
