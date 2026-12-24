"""Optional matching log. AGENT_LOGGING turns backend/logs/agent.log on."""

import logging
import os
from logging.handlers import RotatingFileHandler
from pathlib import Path

LOGGER_NAME = "volunteerconnect.agent"
LOG_FORMAT = "%(asctime)s %(levelname)s %(message)s"
LOG_DATE_FORMAT = "%Y-%m-%d %H:%M:%S"
DEFAULT_LOG_DIR = Path(__file__).resolve().parents[1] / "logs"

# Same values the worker already hides in a stored error.
SECRET_VARIABLES = (
    "TAVILY_API_KEY",
    "ANTHROPIC_API_KEY",
    "GOOGLE_MAPS_MCP_API_KEY",
    "vectorDBPassword",
    "vectorDBConnectionString",
    "loginPassword",
    "JWT_SECRET_KEY",
)

_configured_dir = None


def logging_enabled() -> bool:
    return os.environ.get("AGENT_LOGGING", "").strip().lower() in {"true", "1", "yes"}


def reset_agent_log() -> None:
    """Closes the file handler. Tests call this when LOG_DIR changes."""
    global _configured_dir
    logger = logging.getLogger(LOGGER_NAME)
    for handler in list(logger.handlers):
        logger.removeHandler(handler)
        handler.close()
    _configured_dir = None


def received(matching) -> None:
    _write(
        "matching %s received client_id=%s category=%s description=%s "
        "date=%s start_time=%s duration=%s radius_km=%s"
        % (
            matching.id,
            matching.client_id,
            matching.category,
            matching.description,
            _date(matching.date),
            _time(matching.start_time),
            matching.duration,
            matching.radius_km,
        )
    )


def claimed(matching_id: int) -> None:
    _write("matching %s claimed status=PROCESSING" % matching_id)


def hard_filter(matching_id: int, volunteer_ids: list[int]) -> None:
    _write(
        "matching %s hard filter candidates=%s ids=%s"
        % (matching_id, len(volunteer_ids), volunteer_ids)
    )


def semantic(matching_id: int, found: dict, ranked: list[int], average_score) -> None:
    entries = []
    for volunteer_id in ranked:
        for entry in found.get(volunteer_id, []):
            entries.append(
                "%s volunteer_id=%s score=%.3f"
                % (entry["id"], entry["volunteer_id"], float(entry["score"]))
            )
    averages = [
        "%s=%.3f" % (volunteer_id, average_score(found.get(volunteer_id, [])))
        for volunteer_id in ranked
    ]
    _write(
        "matching %s semantic entries=[%s] averages=[%s]"
        % (matching_id, "; ".join(entries), "; ".join(averages))
    )


def schedule(matching_id: int, skipped: bool, checks: list[tuple[int, bool]]) -> None:
    if skipped:
        _write("matching %s schedule skipped" % matching_id)
        return
    parts = [
        "%s passed=%s" % (volunteer_id, "yes" if passed else "no")
        for volunteer_id, passed in checks
    ]
    _write("matching %s schedule %s" % (matching_id, "; ".join(parts) or "none"))


def llm_input(matching_id: int, candidates: list[dict]) -> None:
    if not candidates:
        _write("matching %s llm skipped no candidates" % matching_id)
        return
    parts = []
    for candidate in candidates:
        best = [
            "%s=%.3f" % (entry["id"], float(entry["score"]))
            for entry in candidate.get("best_entries", [])
        ]
        parts.append("%s best=[%s]" % (candidate["volunteer_id"], "; ".join(best)))
    _write("matching %s llm input %s" % (matching_id, "; ".join(parts)))


def llm_output(matching_id: int, volunteers: list[dict]) -> None:
    parts = [
        "%s score=%s explanation=%s"
        % (item["volunteer_id"], item["score"], item["explanation"])
        for item in volunteers
    ]
    _write("matching %s llm output %s" % (matching_id, "; ".join(parts) or "none"))


def finished(matching_id: int, volunteer_ids: list[int]) -> None:
    _write("matching %s DONE ids=%s" % (matching_id, volunteer_ids))


def failed(matching_id: int, error: str) -> None:
    _write("matching %s FAILED error=%s" % (matching_id, error))


def _write(message: str) -> None:
    if not logging_enabled():
        return
    try:
        logger = _logger()
        if logger is None:
            return
        logger.info(_hide_secrets(message))
    except Exception:
        pass


def _logger():
    global _configured_dir
    log_dir = Path(os.environ.get("LOG_DIR", "").strip() or DEFAULT_LOG_DIR)
    logger = logging.getLogger(LOGGER_NAME)
    if _configured_dir == log_dir and logger.handlers:
        return logger
    reset_agent_log()
    log_dir.mkdir(parents=True, exist_ok=True)
    handler = RotatingFileHandler(
        log_dir / "agent.log",
        maxBytes=int(os.environ.get("LOG_MAX_BYTES", "1048576")),
        backupCount=int(os.environ.get("LOG_BACKUP_COUNT", "5")),
        encoding="utf-8",
    )
    handler.setLevel(logging.INFO)
    handler.setFormatter(logging.Formatter(LOG_FORMAT, datefmt=LOG_DATE_FORMAT))
    logger.setLevel(logging.INFO)
    logger.propagate = False
    logger.addHandler(handler)
    _configured_dir = log_dir
    return logger


def _hide_secrets(message: str) -> str:
    hidden = message
    for name in SECRET_VARIABLES:
        value = os.environ.get(name, "").strip().strip('"')
        if value:
            hidden = hidden.replace(value, "<hidden>")
    return hidden


def _date(value) -> str:
    if value is None:
        return "-"
    return value.isoformat()


def _time(value) -> str:
    if value is None:
        return "-"
    return value.strftime("%H:%M")
