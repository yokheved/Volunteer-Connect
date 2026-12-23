import asyncio
from datetime import date, time
from types import SimpleNamespace

import pytest

from agent.constants import LLM_CANDIDATES, MAX_RESULTS
from agent.matching.ranker import (
    InvalidRanking,
    _answer_from_text,
    rank_candidates,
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


def test_answer_is_read_from_plain_text_json():
    text = 'Here you go: {"volunteers": [{"volunteer_id": 3, "score": 80, "explanation": "ok"}]}'
    assert _answer_from_text(text)["volunteers"][0]["volunteer_id"] == 3
    with pytest.raises(InvalidRanking):
        _answer_from_text("no json here")
