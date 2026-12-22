import os
import sys
from contextlib import asynccontextmanager
from pathlib import Path

AGENT_DIR = Path(__file__).resolve().parent
MCP_SERVER = AGENT_DIR / "mcp_server.py"


class ToolCallFailed(Exception):
    """An MCP tool returned an error."""


class McpTools:
    """The two custom tools, called through the volunteer-connect MCP server."""

    def __init__(self, session):
        self.session = session

    async def search_volunteers(self, **arguments) -> list[dict]:
        result = await self._call("search_volunteers", arguments)
        return result.get("volunteers", [])

    async def check_volunteer_schedule(
        self, date: str, timeslot: str, client_id: int, volunteer_id: int
    ) -> dict:
        return await self._call(
            "check_volunteer_schedule",
            {
                "date": date,
                "timeslot": timeslot,
                "client_id": client_id,
                "volunteer_id": volunteer_id,
            },
        )

    async def _call(self, name: str, arguments: dict) -> dict:
        result = await self.session.call_tool(name, arguments)
        if result.is_error:
            text = " ".join(
                getattr(block, "text", "") for block in result.content
            ).strip()
            raise ToolCallFailed(f"{name}: {text or 'the tool failed'}")
        return result.structured_content or {}


@asynccontextmanager
async def open_mcp_tools():
    """Starts the local MCP server over stdio for one matching request."""
    from mcp.client.session import ClientSession
    from mcp.client.stdio import StdioServerParameters, stdio_client

    server = StdioServerParameters(
        command=sys.executable,
        args=[str(MCP_SERVER)],
        cwd=str(AGENT_DIR.parent),
        env=dict(os.environ),
    )
    async with stdio_client(server) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            yield McpTools(session)
