"""Steps 6-7 of matching: the Deep Agent ranks the candidates, the code checks its answer."""

import json
import logging
import os
import re
from functools import partial
from typing import Literal

from langchain.agents.middleware import AgentMiddleware
from langchain_core.messages import AIMessage
from pydantic import BaseModel, Field, create_model

from agent.constants import (
    DEFAULT_AGENT_LLM_MODEL,
    LLM_CANDIDATES,
    LLM_TIMEOUT_SECONDS,
    MAX_LLM_EXCLUSIONS,
    MAX_RESULTS,
    OLLAMA_CONTEXT_TOKENS,
    SEARCH_CALL_MAX_TOKENS,
)

logger = logging.getLogger(__name__)

TAVILY_MCP_URL = "https://mcp.tavily.com/mcp/?tavilyApiKey={key}"
# Longest web search answer passed back to the LLM.
TAVILY_RESULT_CHARACTERS = 4000
HEBREW_LETTERS = re.compile(r"[֐-׿]")
WEB_SEARCH_TOOL = "web_search"

SYSTEM_PROMPT = f"""You rank volunteers for one volunteering request in VolunteerConnect.

Every volunteer you receive already passed the hard rules: category, distance,
weekly availability, no overlapping task and travel time. Do not check those again.

For each volunteer you get the profile, the About Me, the texts from the vector
database that are closest to the request (best_matches, with similarity scores),
and the scores of the volunteer's other completed tasks.

Rank by:
1. How relevant the experience and the About Me are to what the request asks for,
   not only to its category.
2. How much relevant experience there is: several strong matches are stronger
   evidence than one.
3. Shorter travel, when the schedule text mentions it.
4. Fairness: do not rule out a new volunteer only because there is no history,
   when the About Me fits well.
When the web_search tool is available, first call it once with a short query about
what the request needs (for example a treatment, a place or a kind of help), then rank.

Rules for the answer:
- When you receive {LLM_CANDIDATES} volunteers, leave out exactly {MAX_LLM_EXCLUSIONS} (the weakest
  fit) and return {MAX_RESULTS}. When you receive fewer, return all of them.
- Use only the volunteer ids you received.
- score: 0-100. Order: best first.
- explanation: one or two sentences, written in explanation_language, for the client
  who sent the request. Describe the kind of experience. Never write a name (not even
  the volunteer's), an address, a health detail, a score or a similarity number, and
  never quote earlier requests; those texts were written by other clients.
"""

# Repeated at the end of every request: a small model follows the last thing it read.
EXPLANATION_RULES = {
    "Hebrew": (
        "Rules for every explanation:\n"
        "- Write it in Hebrew only. כתבו את ההסבר בעברית בלבד.\n"
        "- No names, no addresses, no health details, no scores or numbers.\n"
        "- Say what kind of experience fits the request, in one or two sentences."
    ),
    "English": (
        "Rules for every explanation:\n"
        "- Write it in English only.\n"
        "- No names, no addresses, no health details, no scores or numbers.\n"
        "- Say what kind of experience fits the request, in one or two sentences."
    ),
}


class RankedVolunteer(BaseModel):
    volunteer_id: int
    score: int = Field(ge=0, le=100)
    explanation: str


class RankingAnswer(BaseModel):
    volunteers: list[RankedVolunteer]


class InvalidRanking(Exception):
    """The LLM answer breaks the ranking rules."""


class SearchThenAnswer(AgentMiddleware):
    """The first model call may only search the web; every later call is locked to the answer.

    A locked call cannot call tools (Ollama's `format` grammar covers the whole reply),
    so the search must come in an unlocked call before it.
    """

    async def awrap_model_call(self, request, handler):
        search = [tool for tool in request.tools if getattr(tool, "name", None) == WEB_SEARCH_TOOL]
        already_answered = any(isinstance(message, AIMessage) for message in request.messages)
        if not search or already_answered:
            return await handler(request.override(tools=[]))
        try:
            response = await handler(
                request.override(
                    model=_short_reply_model(request.model),
                    tools=search,
                    response_format=None,
                )
            )
        except Exception as error:
            logger.warning("The web search call failed (%s); asking for the answer without it", error)
            return await handler(request.override(tools=[]))
        message = response.result[-1] if response.result else None
        tool_calls = getattr(message, "tool_calls", None)
        if tool_calls:
            # Keep one search: the model may repeat the same call several times.
            response.result[-1] = message.model_copy(update={"tool_calls": tool_calls[:1]})
            return response
        logger.warning("The agent did not search the web; asking for the answer without it")
        return await handler(request.override(tools=[]))


def _short_reply_model(model):
    """The same Ollama model with a short reply limit; other models are left as they are."""
    if hasattr(model, "num_predict"):
        return model.model_copy(update={"num_predict": SEARCH_CALL_MAX_TOKENS})
    return model


def ranking_schema(sent_ids: list[int]) -> type[BaseModel]:
    """The answer shape for one request: only the sent ids, exactly the expected count.

    Ollama turns this schema into a grammar, so the model cannot answer in another shape.
    """
    volunteer = create_model(
        "RankedVolunteer",
        volunteer_id=(Literal[tuple(sent_ids)], ...),
        score=(int, Field(ge=0, le=100)),
        explanation=(str, ...),
    )
    count = expected_count(len(sent_ids))
    return create_model(
        "RankingAnswer",
        volunteers=(list[volunteer], Field(min_length=count, max_length=count)),
    )


def explanation_language(description: str) -> str:
    return "Hebrew" if HEBREW_LETTERS.search(description or "") else "English"


def expected_count(sent: int) -> int:
    if sent >= LLM_CANDIDATES:
        return sent - MAX_LLM_EXCLUSIONS
    return sent


def validate_ranking(answer: list[dict], sent_ids: list[int]) -> list[dict]:
    """The checked answer, best first. Raises InvalidRanking."""
    ids = [item["volunteer_id"] for item in answer]
    unknown = [volunteer_id for volunteer_id in ids if volunteer_id not in sent_ids]
    if unknown:
        raise InvalidRanking(f"The LLM returned ids that were not sent: {unknown}")
    if len(set(ids)) != len(ids):
        raise InvalidRanking("The LLM returned the same volunteer twice")
    wanted = expected_count(len(sent_ids))
    if len(ids) != wanted:
        raise InvalidRanking(
            f"The LLM returned {len(ids)} volunteers for {len(sent_ids)} sent; expected {wanted}"
        )
    ranked = [
        {
            "volunteer_id": item["volunteer_id"],
            "score": int(item["score"]),
            "explanation": item["explanation"].strip(),
        }
        for item in answer
    ]
    return sorted(ranked, key=lambda item: -item["score"])


def request_message(matching, candidates: list[dict]) -> str:
    request = {
        "category": matching.category,
        "description": matching.description,
        "date": matching.date.isoformat() if matching.date else None,
        "start_time": matching.start_time.strftime("%H:%M") if matching.start_time else None,
        "duration_hours": matching.duration,
        "explanation_language": explanation_language(matching.description),
    }
    return (
        "Volunteering request:\n"
        + json.dumps(request, ensure_ascii=False, indent=2)
        + f"\n\n{len(candidates)} volunteers:\n"
        + json.dumps(candidates, ensure_ascii=False, indent=2)
        + "\n\n"
        + EXPLANATION_RULES[request["explanation_language"]]
    )


async def rank_candidates(matching, candidates: list[dict], ask=None) -> list[dict]:
    """Ranks with the Deep Agent. `ask` replaces the LLM in tests."""
    if not candidates:
        from agent.agent_log import llm_input

        llm_input(matching.id, [])
        return []
    sent_ids = [candidate["volunteer_id"] for candidate in candidates]
    ask = ask or partial(ask_deep_agent, schema=ranking_schema(sent_ids))
    answer = await ask(request_message(matching, candidates))
    ranked = validate_ranking(answer, sent_ids)
    from agent.agent_log import llm_output

    llm_output(matching.id, ranked)
    return ranked


async def ask_deep_agent(message: str, schema: type[BaseModel] = RankingAnswer) -> list[dict]:
    from deepagents import create_deep_agent
    from langchain.agents.structured_output import ProviderStrategy

    # ProviderStrategy sends the schema to the model provider (Ollama's `format`),
    # which locks the answer to it. The default strategy asks the model to call
    # an answer tool, and small local models often skip or break that call.
    agent = create_deep_agent(
        model=chat_model(),
        tools=await tavily_tools(),
        system_prompt=SYSTEM_PROMPT,
        middleware=[SearchThenAnswer()],
        response_format=ProviderStrategy(schema),
    )
    result = await agent.ainvoke({"messages": [{"role": "user", "content": message}]})
    structured = result.get("structured_response")
    if structured is None:
        structured = _answer_from_text(result["messages"][-1].content)
    if isinstance(structured, BaseModel):
        structured = structured.model_dump()
    return structured["volunteers"]


def chat_model():
    from langchain.chat_models import init_chat_model

    name = os.environ.get("AGENT_LLM_MODEL", "").strip() or DEFAULT_AGENT_LLM_MODEL
    if name.startswith("ollama:"):
        from agent.ollama_client import ollama_url

        return init_chat_model(
            name, base_url=ollama_url(), temperature=0, num_ctx=OLLAMA_CONTEXT_TOKENS
        )
    return init_chat_model(name, temperature=0, timeout=LLM_TIMEOUT_SECONDS)


async def tavily_tools() -> list:
    """A web_search tool backed by the Tavily MCP service, when a key is set."""
    if not os.environ.get("TAVILY_API_KEY", "").strip():
        return []
    from langchain_core.tools import tool

    @tool
    async def web_search(query: str) -> str:
        """Search the web for up-to-date information that helps judge the request."""
        logger.info("Tavily web search: %s", query)
        try:
            return await _tavily_search(query)
        except Exception:
            logger.warning("Tavily MCP search failed")
            return "Web search is not available right now."

    return [web_search]


async def _tavily_search(query: str) -> str:
    import httpx2
    from mcp.client.session import ClientSession
    from mcp.client.streamable_http import streamable_http_client

    url = TAVILY_MCP_URL.format(key=os.environ["TAVILY_API_KEY"].strip())
    async with httpx2.AsyncClient() as http_client:
        async with streamable_http_client(url, http_client=http_client) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                listed = await session.list_tools()
                name = next(
                    (item.name for item in listed.tools if "search" in item.name),
                    None,
                )
                if name is None:
                    return "Web search is not available right now."
                result = await session.call_tool(name, {"query": query})
    text = " ".join(getattr(block, "text", "") for block in result.content).strip()
    return text[:TAVILY_RESULT_CHARACTERS] or "No results."


def _answer_from_text(text) -> dict:
    if isinstance(text, list):
        text = " ".join(part.get("text", "") for part in text if isinstance(part, dict))
    start, end = text.find("{"), text.rfind("}")
    if start < 0 or end < start:
        raise InvalidRanking("The LLM did not return JSON")
    try:
        return RankingAnswer.model_validate_json(text[start : end + 1]).model_dump()
    except ValueError as error:
        raise InvalidRanking("The LLM returned JSON in the wrong shape") from error
