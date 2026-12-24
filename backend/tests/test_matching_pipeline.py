import asyncio
from datetime import date, time
from types import SimpleNamespace

from agent.constants import (
    EVIDENCE_PER_VOLUNTEER,
    LLM_CANDIDATES,
    SEMANTIC_ROUNDS,
    VECTORS_PER_ROUND,
)
from agent.matching.pipeline import average_score, select_candidates, timeslot_of
from tests.rag_fakes import fake_embed


def _matching(with_date=True, radius_km=None):
    return SimpleNamespace(
        id=1,
        client_id=1,
        category="Shopping",
        description="Help my mother with groceries",
        date=date(2099, 1, 12) if with_date else None,
        start_time=time(10, 0) if with_date else None,
        duration=2 if with_date else None,
        radius_km=radius_km,
    )


class FakeTools:
    def __init__(self, volunteer_ids, unavailable=()):
        self.volunteer_ids = volunteer_ids
        self.unavailable = set(unavailable)
        self.search_arguments = None
        self.checked = []

    async def search_volunteers(self, **arguments):
        self.search_arguments = arguments
        return [
            {"id": volunteer_id, "name": f"V{volunteer_id}", "about_me": "About"}
            for volunteer_id in self.volunteer_ids
        ]

    async def check_volunteer_schedule(self, date, timeslot, client_id, volunteer_id):
        self.checked.append((volunteer_id, timeslot))
        available = volunteer_id not in self.unavailable
        return {"available": available, "explanation": f"checked {volunteer_id}"}


class SearchStore:
    """Fixed entries; search returns the best ones, like pgvector would."""

    def __init__(self, scores: dict[int, list[float]]):
        self.entries = [
            {
                "id": f"vol-{volunteer_id}-task-{number}",
                "volunteer_id": volunteer_id,
                "type": "completed_task",
                "category": "Shopping",
                "content": f"task {number} of {volunteer_id}",
                "score": score,
            }
            for volunteer_id, values in scores.items()
            for number, score in enumerate(values)
        ]
        self.search_calls = []

    def search(self, query_vector, volunteer_ids, exclude_ids, limit):
        self.search_calls.append(list(exclude_ids))
        rows = [
            entry
            for entry in self.entries
            if entry["volunteer_id"] in volunteer_ids and entry["id"] not in exclude_ids
        ]
        return sorted(rows, key=lambda entry: -entry["score"])[:limit]

    def scores_for(self, query_vector, volunteer_ids):
        return [entry for entry in self.entries if entry["volunteer_id"] in volunteer_ids]


def _run(matching, tools, store):
    return asyncio.run(select_candidates(matching, tools, store, fake_embed))


def test_no_candidates_returns_nothing():
    store = SearchStore({})
    assert _run(_matching(), FakeTools([]), store) == []
    assert store.search_calls == []


def test_search_gets_the_matching_arguments():
    tools = FakeTools([1])
    _run(_matching(radius_km=5), tools, SearchStore({1: [0.5]}))
    assert tools.search_arguments == {
        "client_id": 1,
        "category": "Shopping",
        "date": "2099-01-12",
        "timeslot": "10:00-12:00",
        "radius_km": 5,
    }


def test_rounds_leave_out_entries_already_found():
    many = {volunteer_id: [0.9 - volunteer_id * 0.01] * 10 for volunteer_id in range(1, 10)}
    store = SearchStore(many)
    _run(_matching(), FakeTools(list(many)), store)

    assert len(store.search_calls) == SEMANTIC_ROUNDS
    assert store.search_calls[0] == []
    assert len(store.search_calls[1]) == VECTORS_PER_ROUND
    assert len(store.search_calls[2]) == 2 * VECTORS_PER_ROUND


def test_rounds_stop_early_when_nothing_is_left():
    store = SearchStore({1: [0.5]})
    _run(_matching(), FakeTools([1]), store)
    assert len(store.search_calls) == 2


def test_volunteers_are_sorted_by_average_score():
    # 1: one 0.9 entry; 2: five 0.8 entries; 3: 0.95 and 0.3
    store = SearchStore({1: [0.9], 2: [0.8] * 5, 3: [0.95, 0.3]})
    result = _run(_matching(), FakeTools([3, 2, 1]), store)
    assert [candidate["volunteer_id"] for candidate in result] == [1, 2, 3]


def test_average_of_a_volunteer_without_entries_is_zero():
    assert average_score([]) == 0.0


def test_schedule_is_checked_down_the_list_until_enough_pass():
    scores = {volunteer_id: [1.0 - volunteer_id / 100] for volunteer_id in range(1, 11)}
    tools = FakeTools(list(scores), unavailable={2})
    result = _run(_matching(), tools, SearchStore(scores))

    assert len(result) == LLM_CANDIDATES
    assert 2 not in [candidate["volunteer_id"] for candidate in result]
    assert [volunteer_id for volunteer_id, _ in tools.checked] == list(range(1, LLM_CANDIDATES + 2))
    assert tools.checked[0][1] == "10:00-12:00"


def test_volunteer_without_entries_is_skipped_while_others_are_enough():
    scores = {volunteer_id: [0.5] for volunteer_id in range(1, LLM_CANDIDATES + 1)}
    tools = FakeTools([99, *scores])
    result = _run(_matching(), tools, SearchStore(scores))

    assert 99 not in [volunteer_id for volunteer_id, _ in tools.checked]
    assert 99 not in [candidate["volunteer_id"] for candidate in result]


def test_volunteer_without_entries_is_checked_when_others_are_short():
    tools = FakeTools([99, 1, 2])
    result = _run(_matching(), tools, SearchStore({1: [0.5], 2: [0.4]}))

    assert [candidate["volunteer_id"] for candidate in result] == [1, 2, 99]
    assert result[-1]["average_score"] == 0.0
    assert result[-1]["best_matches"] == []


def test_without_a_date_google_is_not_called():
    tools = FakeTools([1, 2])
    result = _run(_matching(with_date=False), tools, SearchStore({1: [0.5], 2: [0.4]}))

    assert tools.checked == []
    assert [candidate["schedule"] for candidate in result] == [None, None]


def test_evidence_shows_the_best_entries_and_the_other_task_scores():
    store = SearchStore({1: [0.9, 0.8, 0.7, 0.6, 0.5]})
    candidate = _run(_matching(), FakeTools([1]), store)[0]

    assert len(candidate["best_matches"]) == EVIDENCE_PER_VOLUNTEER
    assert [match["score"] for match in candidate["best_matches"]] == [0.9, 0.8, 0.7]
    assert [item["score"] for item in candidate["other_completed_task_scores"]] == [0.6, 0.5]
    assert candidate["schedule"] == "checked 1"
    assert candidate["about_me"] == "About"


def test_timeslot_is_built_from_start_and_duration():
    assert timeslot_of(_matching()) == "10:00-12:00"
    assert timeslot_of(_matching(with_date=False)) is None
