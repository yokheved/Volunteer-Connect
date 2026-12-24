"""The agent process. Run from backend:  .venv\\Scripts\\python.exe agent\\worker.py

Every round: index new domain events into the vector database, then take the
oldest QUEUED matching request, match it and store the result.
"""

import asyncio
import logging
import os
import sys
import time
from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from agent.agent_log import claimed, failed, finished, received
from agent.constants import WORKER_POLL_SECONDS
from agent.matching.pipeline import select_candidates
from agent.matching.ranker import rank_candidates
from agent.rag.indexer import index_new_events
from app.commands.matching_status import (
    ClaimNextMatchingRequest,
    CompleteMatchingRequest,
    FailMatchingRequest,
)

logger = logging.getLogger("agent.worker")

# Environment values that must never appear in a stored error message.
SECRET_VARIABLES = (
    "TAVILY_API_KEY",
    "ANTHROPIC_API_KEY",
    "GOOGLE_MAPS_MCP_API_KEY",
    "vectorDBPassword",
    "vectorDBConnectionString",
    "loginPassword",
)


def safe_error(error: Exception) -> str:
    message = f"{type(error).__name__}: {error}"
    for name in SECRET_VARIABLES:
        value = os.environ.get(name, "").strip().strip('"')
        if value:
            message = message.replace(value, "<hidden>")
    return message


def run_once(store, embed, open_tools, ask=None) -> bool:
    """One round. Returns True when a matching request was handled."""
    try:
        index_new_events(store, embed)
    except Exception as error:
        logger.warning("Indexing failed, retrying next round: %s", safe_error(error))

    matching = ClaimNextMatchingRequest().execute()
    if matching is None:
        return False
    received(matching)
    claimed(matching.id)
    try:
        volunteers = asyncio.run(_match(matching, store, embed, open_tools, ask))
    except Exception as error:
        logger.exception("Matching %s failed", matching.id)
        message = safe_error(error)
        failed(matching.id, message)
        FailMatchingRequest().execute(matching.id, message)
        return True
    CompleteMatchingRequest().execute(matching.id, volunteers)
    finished(matching.id, [item["volunteer_id"] for item in volunteers])
    return True


def reopen_if_closed(store, connect) -> None:
    """Opens a new vector database connection when the network dropped the old one."""
    if store.connection.closed:
        store.connection = connect()
        logger.info("Reconnected to the vector database")


async def _match(matching, store, embed, open_tools, ask) -> list[dict]:
    async with open_tools() as tools:
        candidates = await select_candidates(matching, tools, store, embed)
    return await rank_candidates(matching, candidates, ask=ask)


def main() -> None:
    from agent.mcp_client import open_mcp_tools
    from agent.ollama_client import embed
    from agent.rag.schema import connect, ensure_vector_schema
    from agent.rag.vector_store import VectorStore
    from app import create_app
    from app.extensions import db

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    # httpx and httpx2 (used by the Tavily MCP client) log every request URL,
    # and the Tavily MCP URL holds the API key.
    for name in ("httpx", "httpx2"):
        logging.getLogger(name).setLevel(logging.WARNING)
    application = create_app()
    connection = connect()
    ensure_vector_schema(connection)
    connection.commit()
    store = VectorStore(connection)
    logger.info("Agent worker started")

    try:
        while True:
            # A network drop must not stop the worker: log it, drop the broken
            # connections and try again next round.
            try:
                reopen_if_closed(store, connect)
                with application.app_context():
                    handled = run_once(store, embed, open_mcp_tools)
            except Exception as error:
                logger.warning("Round failed, retrying next round: %s", safe_error(error))
                with application.app_context():
                    db.session.remove()
                handled = False
            if not handled:
                time.sleep(WORKER_POLL_SECONDS)
    except KeyboardInterrupt:
        logger.info("Agent worker stopped")
    finally:
        store.connection.close()


if __name__ == "__main__":
    main()
