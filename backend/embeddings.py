"""Shared pieces for local passage embeddings via Ollama.

The retrieval experiment (backend/evaluate_embeddings.py) and the app's
background semantic index (backend/semantic_index.py) embed the same passages
with the same text and the same cache identity, so their vectors agree.
"""

import hashlib
import json
import math
import sqlite3
from array import array
from collections.abc import Callable
from sys import byteorder

import httpx

from backend.library import PASSAGE_TABLE_VERSION

OLLAMA_URL = "http://127.0.0.1:11434"
DEFAULT_MODEL = "qwen3-embedding:0.6b"
# Models are trained with task prefixes; using the documented ones matters.
QUERY_TEMPLATES = {
    "qwen3-embedding": (
        "Instruct: Given a question about a book, retrieve the passages "
        "that answer it\nQuery: {}"
    ),
    "embeddinggemma": "task: search result | query: {}",
    "nomic-embed-text": "search_query: {}",
}
DOCUMENT_TEMPLATES = {
    "embeddinggemma": "title: none | text: {}",
    "nomic-embed-text": "search_document: {}",
}

# The usual reciprocal rank fusion constant. It is not tuned on the benchmark.
RRF_K = 60

Embedder = Callable[[list[str]], list[list[float]]]


def template(templates: dict[str, str], model: str) -> str:
    family = model.split(":")[0]
    return templates.get(family, "{}")


def passage_text(model: str, section: str, body: str) -> str:
    """The text embedded for one passage: its section title, then its body."""
    return template(DOCUMENT_TEMPLATES, model).format(
        f"{section}\n{body}" if section.strip() else body
    )


def query_text(model: str, question: str) -> str:
    """The text embedded for a reader's question."""
    return template(QUERY_TEMPLATES, model).format(question)


def fuse(*rankings: list[int], k: int = RRF_K) -> list[int]:
    """Reciprocal rank fusion: pages high in either ranking rise.

    Ties keep the lower page number first, so the order is deterministic.
    """
    scores: dict[int, float] = {}
    for ranking in rankings:
        for rank, page in enumerate(dict.fromkeys(ranking), start=1):
            scores[page] = scores.get(page, 0.0) + 1 / (k + rank)
    return sorted(scores, key=lambda page: (-scores[page], page))


def book_passages(db: sqlite3.Connection, table: str) -> list[sqlite3.Row]:
    """Every passage of a book's search index, in a stable order."""
    return db.execute(
        f"SELECT rowid, page, section, body FROM {table} ORDER BY rowid"
    ).fetchall()


def ollama_embedder(client: httpx.Client, model: str) -> Embedder:
    def embed(texts: list[str]) -> list[list[float]]:
        response = client.post(
            "/api/embed", json={"model": model, "input": texts, "truncate": False}
        )
        response.raise_for_status()
        return response.json()["embeddings"]

    return embed


def unit(vector: list[float]) -> array:
    norm = math.sqrt(math.sumprod(vector, vector))
    if not norm or not math.isfinite(norm):
        raise ValueError("The embedding model returned a zero or non-finite vector.")
    return array("f", (value / norm for value in vector))


def index_fingerprint(
    passages: list[sqlite3.Row], book_id: str, model: str, model_digest: str | None
) -> str:
    """Identity of a vector index: any change to the passages, the model tag,
    the model's digest or the embedded text format gives a new fingerprint."""
    digest = hashlib.sha256()
    for row in passages:
        digest.update(json.dumps(tuple(row), ensure_ascii=False).encode("utf-8"))
        digest.update(b"\n")
    return json.dumps(
        [
            model,
            model_digest,
            book_id,
            PASSAGE_TABLE_VERSION,
            template(DOCUMENT_TEMPLATES, model),
            byteorder,
            digest.hexdigest(),
        ]
    )


def model_tag(model: str) -> str:
    return model if ":" in model.rsplit("/", 1)[-1] else f"{model}:latest"


def installed_model(client: httpx.Client, model: str) -> tuple[str, int]:
    """The installed model's digest and size. Raises ValueError if missing."""
    response = client.get("/api/tags", timeout=10)
    response.raise_for_status()
    name = model_tag(model)
    for entry in response.json().get("models", []):
        if entry["name"] == name:
            return entry["digest"], entry["size"]
    raise ValueError(f"Ollama model {name} is missing. Run: ollama pull {name}")
