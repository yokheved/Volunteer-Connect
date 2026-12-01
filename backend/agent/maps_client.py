import asyncio
import json
import math
import os

import httpx2

from app.queries.check_volunteer_schedule import (
    TravelRouteMissing,
    TravelTimeUnavailable,
)

MAPS_MCP_URL = "https://mapstools.googleapis.com/mcp"
MISSING_TRAVEL = "Google Maps did not return a travel time."


def travel_minutes(origin_place_id: str, destination_place_id: str) -> int:
    """Minutes from one stored Place ID to another, using Google Maps MCP."""
    key = os.environ.get("GOOGLE_MAPS_MCP_API_KEY", "").strip()
    if not key:
        raise TravelTimeUnavailable("GOOGLE_MAPS_MCP_API_KEY is not set.")
    try:
        return asyncio.run(
            _travel_minutes(key, origin_place_id, destination_place_id)
        )
    except (TravelTimeUnavailable, TravelRouteMissing):
        raise
    except Exception as error:
        raise TravelTimeUnavailable("Google Maps could not be reached.") from error


def minutes_from_duration(value: object) -> int:
    """Whole minutes for a Google duration such as '90s', rounded up."""
    if not isinstance(value, str):
        raise TravelRouteMissing(MISSING_TRAVEL)
    text = value.strip()
    if len(text) < 2 or not text.endswith("s"):
        raise TravelRouteMissing(MISSING_TRAVEL)
    try:
        seconds = float(text[:-1])
    except ValueError as error:
        raise TravelRouteMissing(MISSING_TRAVEL) from error
    if not math.isfinite(seconds) or seconds < 0:
        raise TravelRouteMissing(MISSING_TRAVEL)
    return math.ceil(seconds / 60)


def minutes_from_payload(payload: object) -> int:
    if not isinstance(payload, dict):
        raise TravelRouteMissing(MISSING_TRAVEL)
    routes = payload.get("routes")
    route = routes[0] if isinstance(routes, list) and routes else payload
    if not isinstance(route, dict):
        raise TravelRouteMissing(MISSING_TRAVEL)
    return minutes_from_duration(route.get("duration"))


async def _travel_minutes(key: str, origin_place_id: str, destination_place_id: str) -> int:
    from mcp.client.session import ClientSession
    from mcp.client.streamable_http import streamable_http_client

    headers = {"X-Goog-Api-Key": key}
    async with httpx2.AsyncClient(headers=headers) as http_client:
        async with streamable_http_client(MAPS_MCP_URL, http_client=http_client) as (
            read,
            write,
        ):
            async with ClientSession(read, write) as session:
                await session.initialize()
                result = await session.call_tool(
                    "compute_routes",
                    {
                        "origin": {"place_id": origin_place_id},
                        "destination": {"place_id": destination_place_id},
                        "travel_mode": "DRIVE",
                    },
                )
    if result.is_error:
        raise TravelRouteMissing(MISSING_TRAVEL)
    if result.structured_content:
        return minutes_from_payload(result.structured_content)
    for block in result.content:
        text = getattr(block, "text", None)
        if not text:
            continue
        try:
            return minutes_from_payload(json.loads(text))
        except (json.JSONDecodeError, TravelRouteMissing):
            continue
    raise TravelRouteMissing(MISSING_TRAVEL)
