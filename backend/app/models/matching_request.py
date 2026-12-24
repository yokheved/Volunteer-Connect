from app.extensions import db
from app.models.user import utc_now

QUEUED = "QUEUED"
PROCESSING = "PROCESSING"
DONE = "DONE"
FAILED = "FAILED"
MATCHING_STATUSES = (QUEUED, PROCESSING, DONE, FAILED)


class MatchingRequest(db.Model):
    """One client search for the matching agent. The agent writes the result back."""

    __tablename__ = "matching_requests"

    id = db.Column(db.Integer, primary_key=True)
    client_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    category = db.Column(db.String(100), nullable=False)
    description = db.Column(db.UnicodeText, nullable=False)
    date = db.Column(db.Date, nullable=True)
    start_time = db.Column(db.Time, nullable=True)
    duration = db.Column(db.Integer, nullable=True)
    radius_km = db.Column(db.Float, nullable=True)
    status = db.Column(db.String(20), nullable=False, default=QUEUED)
    result = db.Column(db.UnicodeText, nullable=True)
    error = db.Column(db.UnicodeText, nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utc_now)
    updated_at = db.Column(db.DateTime, nullable=False, default=utc_now)
