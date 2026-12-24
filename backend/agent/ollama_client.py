import json
import os
import urllib.error
import urllib.request

from agent.constants import (
    DEFAULT_OLLAMA_URL,
    EMBEDDING_DIMENSIONS,
    EMBEDDING_MODEL,
    OLLAMA_TIMEOUT_SECONDS,
)


class OllamaUnavailable(Exception):
    """Ollama could not return embeddings."""


def ollama_url() -> str:
    return (os.environ.get("OLLAMA_URL", "").strip() or DEFAULT_OLLAMA_URL).rstrip("/")


def embed(texts: list[str]) -> list[list[float]]:
    """One bge-m3 vector per text, in the same order."""
    if not texts:
        return []
    body = json.dumps({"model": EMBEDDING_MODEL, "input": texts}).encode("utf-8")
    request = urllib.request.Request(
        f"{ollama_url()}/api/embed",
        data=body,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=OLLAMA_TIMEOUT_SECONDS) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as error:
        raise OllamaUnavailable(f"Ollama could not be reached at {ollama_url()}.") from error

    vectors = payload.get("embeddings") if isinstance(payload, dict) else None
    if not isinstance(vectors, list) or len(vectors) != len(texts):
        raise OllamaUnavailable("Ollama returned an unexpected number of embeddings.")
    for vector in vectors:
        if not isinstance(vector, list) or len(vector) != EMBEDDING_DIMENSIONS:
            raise OllamaUnavailable(
                f"Ollama returned a vector that is not {EMBEDDING_DIMENSIONS} long."
            )
    return vectors
