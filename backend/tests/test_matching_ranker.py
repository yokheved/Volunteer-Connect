import asyncio
from datetime import date, time
from types import SimpleNamespace

import pytest
from langchain.agents.middleware import ModelResponse
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from pydantic import ValidationError

from agent.constants import LLM_CANDIDATES, MAX_RESULTS, SEARCH_CALL_MAX_TOKENS
from agent.matching.ranker import (
    EXPLANATION_RULES,
    WEB_SEARCH_TOOL,
    InvalidRanking,
    SearchThenAnswer,
    _answer_from_text,
    explanation_language,
    rank_candidates,
    ranking_schema,
    request_message,
    validate_ranking,
)

MATCHING = SimpleNamespace(
    id=1,
    category="Shopping",
    description="עזרה בקניות לאמא שלי",
    date=date(2099, 1, 12),
    start_time=time(10, 0),
    duration=2,
)


def _answer(ids, scores=None):
    scores = scores or [90 - index for index in range(len(ids))]
    return [
        {"volunteer_id": volunteer_id, "score": score, "explanation": "Fits"}
        for volunteer_id, score in zip(ids, scores)
    ]


def test_seven_sent_six_returned_is_accepted():
    sent = list(range(1, LLM_CANDIDATES + 1))
    ranked = validate_ranking(_answer(sent[:MAX_RESULTS]), sent)
    assert len(ranked) == MAX_RESULTS


def test_result_is_sorted_by_score():
    ranked = validate_ranking(_answer([1, 2, 3], [50, 90, 70]), [1, 2, 3])
    assert [item["volunteer_id"] for item in ranked] == [2, 3, 1]


def test_fewer_than_seven_must_all_be_returned():
    with pytest.raises(InvalidRanking):
        validate_ranking(_answer([1, 2]), [1, 2, 3])


def test_excluding_more_than_one_is_rejected():
    sent = list(range(1, LLM_CANDIDATES + 1))
    with pytest.raises(InvalidRanking):
        validate_ranking(_answer(sent[:MAX_RESULTS - 1]), sent)


def test_returning_all_seven_is_rejected():
    sent = list(range(1, LLM_CANDIDATES + 1))
    with pytest.raises(InvalidRanking):
        validate_ranking(_answer(sent), sent)


def test_invented_id_is_rejected():
    with pytest.raises(InvalidRanking):
        validate_ranking(_answer([1, 42]), [1, 2])


def test_duplicate_id_is_rejected():
    with pytest.raises(InvalidRanking):
        validate_ranking(_answer([1, 1]), [1, 2])


def test_rank_candidates_uses_the_given_llm():
    candidates = [{"volunteer_id": 1}, {"volunteer_id": 2}]
    seen = {}

    async def ask(message):
        seen["message"] = message
        return _answer([2, 1])

    ranked = asyncio.run(rank_candidates(MATCHING, candidates, ask=ask))
    assert [item["volunteer_id"] for item in ranked] == [2, 1]
    assert "עזרה בקניות לאמא שלי" in seen["message"]


def test_no_candidates_does_not_call_the_llm():
    async def ask(message):
        raise AssertionError("the LLM must not be called")

    assert asyncio.run(rank_candidates(MATCHING, [], ask=ask)) == []


def test_request_message_holds_the_request_and_the_volunteers():
    message = request_message(MATCHING, [{"volunteer_id": 5, "name": "מרים"}])
    assert "2099-01-12" in message
    assert '"volunteer_id": 5' in message
    assert "מרים" in message


def test_ranking_schema_allows_only_sent_ids_and_the_expected_count():
    sent = list(range(1, LLM_CANDIDATES + 1))
    schema = ranking_schema(sent)
    volunteers = schema.model_json_schema()["properties"]["volunteers"]
    assert volunteers["minItems"] == volunteers["maxItems"] == MAX_RESULTS
    schema.model_validate({"volunteers": _answer(sent[:MAX_RESULTS])})
    with pytest.raises(ValidationError):
        schema.model_validate({"volunteers": _answer(sent[: MAX_RESULTS - 1])})
    with pytest.raises(ValidationError):
        schema.model_validate({"volunteers": _answer([42] + sent[: MAX_RESULTS - 1])})


def test_explanation_language_follows_the_request():
    assert explanation_language("צריך הסעה לבית חולים") == "Hebrew"
    assert explanation_language("Need a ride to the hospital") == "English"
    assert '"explanation_language": "Hebrew"' in request_message(MATCHING, [])


def test_explanation_rules_close_the_message_in_the_request_language():
    message = request_message(MATCHING, [{"volunteer_id": 5}])
    assert message.endswith(EXPLANATION_RULES["Hebrew"])
    english = SimpleNamespace(**{**vars(MATCHING), "description": "Weekly groceries for my mother"})
    assert request_message(english, []).endswith(EXPLANATION_RULES["English"])


class _Request:
    """The part of a ModelRequest that SearchThenAnswer uses."""

    def __init__(self, messages, tools, response_format="locked", model=None):
        self.messages = messages
        self.tools = tools
        self.response_format = response_format
        self.model = model

    def override(self, **changes):
        values = {
            "messages": self.messages,
            "tools": self.tools,
            "response_format": self.response_format,
            "model": self.model,
        }
        return _Request(**{**values, **changes})


def _run_middleware(request, replies):
    """Runs the middleware; a reply that is an exception is raised by the model call."""
    calls = []

    async def handler(sent):
        calls.append(sent)
        reply = replies[len(calls) - 1]
        if isinstance(reply, Exception):
            raise reply
        return ModelResponse(result=[reply])

    response = asyncio.run(SearchThenAnswer().awrap_model_call(request, handler))
    return calls, response


SEARCH = SimpleNamespace(name=WEB_SEARCH_TOOL)
OTHER_TOOL = SimpleNamespace(name="write_todos")
SEARCH_CALL = AIMessage(content="", tool_calls=[{"name": WEB_SEARCH_TOOL, "args": {"query": "q"}, "id": "1"}])


def test_first_call_is_unlocked_with_only_the_search_tool_and_a_short_reply():
    model = SimpleNamespace(num_predict=None)
    model.model_copy = lambda update: SimpleNamespace(**update)
    request = _Request([HumanMessage("request")], [SEARCH, OTHER_TOOL], model=model)
    calls, _ = _run_middleware(request, [SEARCH_CALL])
    assert len(calls) == 1
    assert calls[0].response_format is None
    assert calls[0].tools == [SEARCH]
    assert calls[0].model.num_predict == SEARCH_CALL_MAX_TOKENS


def test_repeated_search_calls_are_cut_to_one():
    repeated = AIMessage(
        content="",
        tool_calls=[{"name": WEB_SEARCH_TOOL, "args": {"query": "q"}, "id": str(index)} for index in range(5)],
    )
    _, response = _run_middleware(_Request([HumanMessage("request")], [SEARCH]), [repeated])
    assert len(response.result[-1].tool_calls) == 1


def test_call_after_the_search_is_locked_without_tools():
    messages = [HumanMessage("request"), SEARCH_CALL, ToolMessage("results", tool_call_id="1")]
    calls, _ = _run_middleware(_Request(messages, [SEARCH]), [AIMessage("{}")])
    assert len(calls) == 1
    assert calls[0].response_format == "locked"
    assert calls[0].tools == []


def test_skipped_search_falls_back_to_a_locked_answer():
    calls, _ = _run_middleware(_Request([HumanMessage("request")], [SEARCH]), [AIMessage("text"), AIMessage("{}")])
    assert [call.response_format for call in calls] == [None, "locked"]


def test_failed_search_call_falls_back_to_a_locked_answer():
    replies = [RuntimeError("token repeat limit reached"), AIMessage("{}")]
    calls, _ = _run_middleware(_Request([HumanMessage("request")], [SEARCH]), replies)
    assert [call.response_format for call in calls] == [None, "locked"]


def test_without_a_search_tool_the_call_is_locked():
    calls, _ = _run_middleware(_Request([HumanMessage("request")], [OTHER_TOOL]), [AIMessage("{}")])
    assert len(calls) == 1
    assert calls[0].response_format == "locked"


def test_answer_is_read_from_plain_text_json():
    text = 'Here you go: {"volunteers": [{"volunteer_id": 3, "score": 80, "explanation": "ok"}]}'
    assert _answer_from_text(text)["volunteers"][0]["volunteer_id"] == 3
    with pytest.raises(InvalidRanking):
        _answer_from_text("no json here")
