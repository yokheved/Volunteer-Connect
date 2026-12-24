from contextlib import asynccontextmanager

from agent.agent_log import reset_agent_log
from agent.worker import run_once
from app.commands.create_matching_request import CreateMatchingRequest
from app.commands.register_user import RegisterUser
from app.models.matching_request import DONE
from tests.place_data import FIXTURE_PLACE
from tests.rag_fakes import FakeStore, fake_embed


class Tools:
    async def search_volunteers(self, **arguments):
        return [{"id": 7, "name": "V7", "about_me": "I help with shopping"}]

    async def check_volunteer_schedule(self, date, timeslot, client_id, volunteer_id):
        return {"available": True, "explanation": "fits"}


class ScoredStore(FakeStore):
    def search(self, query_vector, volunteer_ids, exclude_ids, limit):
        if exclude_ids:
            return []
        return [
            {
                "id": "vol-7-about",
                "volunteer_id": 7,
                "type": "about_me",
                "category": None,
                "content": "I help with shopping",
                "score": 0.91,
            }
        ]

    def scores_for(self, query_vector, volunteer_ids):
        return self.search(query_vector, volunteer_ids, [], 20)


@asynccontextmanager
async def open_tools():
    yield Tools()


def _queue_matching():
    client = RegisterUser().execute(
        {
            "name": "Log Client",
            "email": "log-client@example.com",
            "password": "password",
            "confirm_password": "password",
            "phone": "0500000666",
            "roles": ["CLIENT"],
            **FIXTURE_PLACE,
        }
    )
    matching = CreateMatchingRequest().execute(
        client.id, {"category": "Shopping", "description": "Groceries for my mother this week"}
    )
    return matching["id"]


async def _ask(message):
    return [{"volunteer_id": 7, "score": 88, "explanation": "Has shopping experience"}]


def test_logging_on_writes_the_matching_steps(app, tmp_path, monkeypatch):
    log_dir = tmp_path / "agent-logs"
    monkeypatch.setenv("AGENT_LOGGING", "true")
    monkeypatch.setenv("LOG_DIR", str(log_dir))
    reset_agent_log()

    with app.app_context():
        matching_id = _queue_matching()
        assert run_once(ScoredStore(), fake_embed, open_tools, ask=_ask)
        stored_status = DONE

    text = (log_dir / "agent.log").read_text(encoding="utf-8")
    assert "matching %s received" % matching_id in text
    assert "description=Groceries for my mother this week" in text
    assert "hard filter candidates=1 ids=[7]" in text
    assert "vol-7-about volunteer_id=7 score=0.910" in text
    assert "7=0.910" in text
    assert "schedule skipped" in text
    assert "llm input 7 best=[vol-7-about=0.910]" in text
    assert "llm output 7 score=88" in text
    assert "matching %s DONE ids=[7]" % matching_id in text
    assert stored_status == DONE
    reset_agent_log()


def test_logging_off_writes_no_agent_log(app, tmp_path, monkeypatch):
    log_dir = tmp_path / "agent-logs-off"
    monkeypatch.setenv("AGENT_LOGGING", "false")
    monkeypatch.setenv("LOG_DIR", str(log_dir))
    reset_agent_log()

    with app.app_context():
        _queue_matching()
        assert run_once(ScoredStore(), fake_embed, open_tools, ask=_ask)

    assert not (log_dir / "agent.log").exists()
    reset_agent_log()


def test_a_secret_is_hidden_in_the_agent_log(app, tmp_path, monkeypatch):
    log_dir = tmp_path / "agent-logs-secret"
    monkeypatch.setenv("AGENT_LOGGING", "yes")
    monkeypatch.setenv("LOG_DIR", str(log_dir))
    monkeypatch.setenv("TAVILY_API_KEY", "tvly-secret-value")
    reset_agent_log()

    async def ask(message):
        raise RuntimeError("bad url tavilyApiKey=tvly-secret-value")

    with app.app_context():
        matching_id = _queue_matching()
        assert run_once(ScoredStore(), fake_embed, open_tools, ask=ask)

    text = (log_dir / "agent.log").read_text(encoding="utf-8")
    assert "matching %s FAILED" % matching_id in text
    assert "tvly-secret-value" not in text
    assert "<hidden>" in text
    reset_agent_log()
