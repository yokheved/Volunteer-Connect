"""Steps 1-5 of matching: deterministic code, no LLM.

1. search_volunteers (MCP) applies the hard rules.
2. Semantic rounds over the candidates' vector entries, sorted by average score.
3-4. check_volunteer_schedule (MCP, Google Maps) down the sorted list until
     LLM_CANDIDATES pass. Volunteers with no found entry are checked only when
     the others are not enough.
5. The evidence the LLM gets for each selected volunteer.
"""

from datetime import datetime, timedelta

from agent.agent_log import hard_filter, llm_input, schedule, semantic
from agent.constants import (
    EVIDENCE_PER_VOLUNTEER,
    LLM_CANDIDATES,
    NO_VECTORS_AVERAGE,
    SEMANTIC_ROUNDS,
    VECTORS_PER_ROUND,
)

COMPLETED_TASK = "completed_task"


async def select_candidates(matching, tools, store, embed) -> list[dict]:
    """The volunteers to send to the LLM, best first, with their evidence."""
    volunteers = await tools.search_volunteers(**_search_arguments(matching))
    if not volunteers:
        hard_filter(matching.id, [])
        return []
    profiles = {volunteer["id"]: volunteer for volunteer in volunteers}
    candidate_ids = list(profiles)
    hard_filter(matching.id, candidate_ids)

    query_vector = embed([matching.description])[0]
    found = _semantic_rounds(store, query_vector, candidate_ids)
    ranked = sorted(
        candidate_ids,
        key=lambda volunteer_id: -average_score(found[volunteer_id]),
    )
    semantic(matching.id, found, ranked, average_score)

    schedules = await _passing_schedule(matching, tools, ranked, found)
    if not schedules:
        return []

    selected = list(schedules)
    llm_input(
        matching.id,
        [
            {
                "volunteer_id": volunteer_id,
                "best_entries": sorted(
                    found[volunteer_id], key=lambda entry: -entry["score"]
                )[:EVIDENCE_PER_VOLUNTEER],
            }
            for volunteer_id in selected
        ],
    )
    all_scores = store.scores_for(query_vector, selected)
    return [
        _evidence(profiles[volunteer_id], found[volunteer_id], all_scores, schedules[volunteer_id])
        for volunteer_id in selected
    ]


def average_score(entries: list[dict]) -> float:
    if not entries:
        return NO_VECTORS_AVERAGE
    return sum(entry["score"] for entry in entries) / len(entries)


def timeslot_of(matching) -> str | None:
    if matching.date is None:
        return None
    start = datetime.combine(matching.date, matching.start_time)
    end = start + timedelta(hours=matching.duration)
    return f"{start.strftime('%H:%M')}-{end.strftime('%H:%M')}"


def _search_arguments(matching) -> dict:
    arguments = {"client_id": matching.client_id, "category": matching.category}
    if matching.date is not None:
        arguments["date"] = matching.date.isoformat()
        arguments["timeslot"] = timeslot_of(matching)
    if matching.radius_km is not None:
        arguments["radius_km"] = matching.radius_km
    return arguments


def _semantic_rounds(store, query_vector, candidate_ids) -> dict[int, list[dict]]:
    found: dict[int, list[dict]] = {volunteer_id: [] for volunteer_id in candidate_ids}
    seen: list[str] = []
    #agent loop to search for the best matches
    for _ in range(SEMANTIC_ROUNDS):
        rows = store.search(query_vector, candidate_ids, seen, VECTORS_PER_ROUND)
        if not rows:
            break
        for row in rows:
            seen.append(row["id"])
            found[row["volunteer_id"]].append(row)
    return found


async def _passing_schedule(matching, tools, ranked, found) -> dict[int, str | None]:
    """volunteer id → schedule explanation, in ranked order, at most LLM_CANDIDATES."""
    with_entries = [volunteer_id for volunteer_id in ranked if found[volunteer_id]]
    without_entries = [volunteer_id for volunteer_id in ranked if not found[volunteer_id]]
    timeslot = timeslot_of(matching)

    passed: dict[int, str | None] = {}
    checks: list[tuple[int, bool]] = []
    for volunteer_id in with_entries + without_entries:
        if len(passed) == LLM_CANDIDATES:
            break
        if timeslot is None:
            passed[volunteer_id] = None
            continue
        #using mcp tool we created in the tools.py file
        check = await tools.check_volunteer_schedule(
            date=matching.date.isoformat(),
            timeslot=timeslot,
            client_id=matching.client_id,
            volunteer_id=volunteer_id,
        )
        available = bool(check.get("available"))
        checks.append((volunteer_id, available))
        if available:
            passed[volunteer_id] = check.get("explanation")
    schedule(matching.id, timeslot is None, checks)
    return passed


def _evidence(profile, entries, all_scores, schedule) -> dict:
    best = sorted(entries, key=lambda entry: -entry["score"])[:EVIDENCE_PER_VOLUNTEER]
    shown = {entry["id"] for entry in best}
    other_tasks = [
        {"category": entry["category"], "score": round(entry["score"], 3)}
        for entry in all_scores
        if entry["volunteer_id"] == profile["id"]
        and entry["type"] == COMPLETED_TASK
        and entry["id"] not in shown
    ]
    return {
        "volunteer_id": profile["id"],
        "name": profile.get("name"),
        "address": profile.get("address"),
        "categories": profile.get("categories", []),
        "about_me": profile.get("about_me"),
        "schedule": schedule,
        "average_score": round(average_score(entries), 3),
        "best_matches": [
            {
                "type": entry["type"],
                "category": entry["category"],
                "text": entry["content"],
                "score": round(entry["score"], 3),
            }
            for entry in best
        ],
        "other_completed_task_scores": other_tasks,
    }
