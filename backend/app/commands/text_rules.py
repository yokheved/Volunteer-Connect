from app.errors import ValidationError

# About Me and request descriptions are the texts semantic search works on, so a
# few words are not enough.
MIN_TEXT_LENGTH = 30


def require_text(value: str | None, field: str) -> str:
    text = (value or "").strip()
    if len(text) < MIN_TEXT_LENGTH:
        raise ValidationError(f"{field} must be at least {MIN_TEXT_LENGTH} characters")
    return text
