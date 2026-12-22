from contextlib import asynccontextmanager

from agent.worker import run_once, safe_error
from app.commands.create_matching_request import CreateMatchingRequest
from app.commands.register_user import RegisterUser
from app.models.matching_request import DONE, FAILED
from app.queries.get_matching_request import GetMatchingRequest
from tests.place_data import FIXTURE_PLACE
from tests.rag_fakes import FakeStore, fake_embed


class Tools:
    async def search_volunteers(self, **arguments):
        return [{"id": 7, "name": "V7", "about_me": "I help with shopping"}]

    async def check_volunteer_schedule(self, date, timeslot, client_id, volunteer_id):
        return {"available": True, "explanation": "fits"}


class SearchableStore(FakeStore):
    def search(self, query_vector, volunteer_ids, exclude_ids, limit):
        return []

    def scores_for(self, query_vector, volunteer_ids):
        return []


@asynccontextmanager
async def open_tools():
    yield Tools()


def _client_with_matching():
    client = RegisterUser().execute(
        {
            "name": "Worker Client",
            "email": "worker-client@example.com",
            "password": "password",
            "confirm_password": "password",
            "phone": "0500000555",
            "roles": ["CLIENT"],
            **FIXTURE_PLACE,
        }
    )
    matching = CreateMatchingRequest().execute(
        client.id, {"category": "Shopping", "description": "Weekly groceries for my mother who lives alone"}
    )
    return client.id, matching["id"]


def test_a_round_completes_a_matching_request(app):
    async def ask(message):
        return [{"volunteer_id": 7, "score": 88, "explanation": "Has shopping experience"}]

    with app.app_context():
        client_id, matching_id = _client_with_matching()

        assert run_once(SearchableStore(), fake_embed, open_tools, ask=ask)

        stored = GetMatchingRequest().execute(client_id, matching_id)
        assert stored["status"] == DONE
        assert stored["result"] == [
            {"volunteer_id": 7, "score": 88, "explanation": "Has shopping experience"}
        ]


def test_a_failing_llm_fails_the_matching_request(app):
    async def ask(message):
        raise RuntimeError("model crashed")

    with app.app_context():
        client_id, matching_id = _client_with_matching()

        assert run_once(SearchableStore(), fake_embed, open_tools, ask=ask)

        stored = GetMatchingRequest().execute(client_id, matching_id)
        assert stored["status"] == FAILED
        assert "model crashed" in stored["error"]


def test_nothing_to_do_returns_false(app):
    with app.app_context():
        assert not run_once(SearchableStore(), fake_embed, open_tools)


def test_secrets_are_hidden_in_errors(monkeypatch):
    monkeypatch.setenv("TAVILY_API_KEY", "tvly-secret-value")
    message = safe_error(RuntimeError("bad url ...?tavilyApiKey=tvly-secret-value"))
    assert "tvly-secret-value" not in message
    assert "<hidden>" in message
