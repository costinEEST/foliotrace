"""Opt-in hybrid retrieval for whole-book answers.

When the reader turns on "Use hybrid search for answers" and the book has a
complete, current semantic index, the question is embedded with the same model
and query template the retrieval evaluator uses. BM25 and semantic page
rankings are fused with reciprocal rank fusion (k=60), and each of the top five
pages keeps the passage that ranked it highest.

Anything short of that falls back to BM25 with a reason the reader can see:
hybrid search off, no index, an unfinished or stale index, Ollama offline, a
missing model, or a query embedding slower than QUERY_TIMEOUT.

Evidence is retrieved once per question. /ask returns the passages with an
HMAC token, and /answer accepts them back only with a valid token. Chrome AI and
Ollama then cite the same passages with the same IDs, also on a retry.
"""

import asyncio
import hashlib
import hmac
import json
import math
import os
import secrets
import threading
from array import array
from dataclasses import dataclass

import httpx
from starlette.concurrency import run_in_threadpool

from backend.embeddings import (
    OLLAMA_URL,
    book_passages,
    index_fingerprint,
    model_tag,
    query_text,
    unit,
)
from backend.library import (
    Library,
    StaleSemanticIndex,
    book_passage_table,
    completed_semantic_index,
    is_overview_question,
)

HYBRID_SETTING = "hybrid_answers"
# A warm query embedding takes about 0.6 s on a CPU-only Intel Mac. Anything much
# slower is a cold model load or a busy CPU, and BM25 answers at once.
QUERY_TIMEOUT = float(os.environ.get("FOLIOTRACE_QUERY_EMBED_TIMEOUT", "3"))
# Keep the small embedding model loaded between questions while hybrid is on.
KEEP_ALIVE = "15m"
# After a long answer on a machine short of memory, paging the embedding model
# back in took 1.8-2.9 s. Warming it in the background then may take longer
# than a question is allowed to wait.
WARM_TIMEOUT = 60.0

FALLBACK_REASONS = {
    "no_index": "This book has no semantic index yet.",
    "incomplete": "This book's semantic index isn't finished.",
    "stale": "This book's semantic index is out of date. Check it under the book in the library.",
    "other_model": "This book's semantic index was built with another model.",
    "offline": "Ollama isn't running.",
    "missing_model": "The embedding model isn't installed in Ollama.",
    "timeout": "Embedding the question took too long.",
    "indexing": "Ollama is busy building a semantic index.",
    "error": "Ollama couldn't embed the question.",
}


class Fallback(Exception):
    def __init__(self, reason: str) -> None:
        super().__init__(FALLBACK_REASONS[reason])
        self.reason = reason


@dataclass
class Retrieval:
    passages: list[dict]
    method: str  # "hybrid" or "bm25"
    fallback: str | None = None  # a FALLBACK_REASONS key

    def info(self) -> dict:
        return {
            "method": self.method,
            "fallback": self.fallback,
            "message": FALLBACK_REASONS.get(self.fallback or ""),
        }


@dataclass
class LoadedIndex:
    key: tuple
    rowids: list[int]
    vectors: list[array]


class QueryEmbedder:
    """Embeds one question through Ollama with a short, explicit timeout."""

    def __init__(
        self,
        model: str,
        url: str = OLLAMA_URL,
        timeout: float = QUERY_TIMEOUT,
        transport: httpx.AsyncBaseTransport | None = None,
    ):
        self.model = model
        self.url = url
        self.timeout = timeout
        self.transport = transport

    async def digest(self, client: httpx.AsyncClient) -> str:
        response = await client.get("/api/tags")
        response.raise_for_status()
        name = model_tag(self.model)
        for entry in response.json().get("models", []):
            if entry.get("name") == name:
                return entry["digest"]
        raise Fallback("missing_model")

    async def embed(self, client: httpx.AsyncClient, question: str) -> list[float]:
        response = await client.post(
            "/api/embed",
            json={
                "model": self.model,
                "input": [query_text(self.model, question)],
                "truncate": False,
                "keep_alive": KEEP_ALIVE,
            },
        )
        if response.status_code == 404:
            raise Fallback("missing_model")
        response.raise_for_status()
        return response.json()["embeddings"][0]

    async def warm(self) -> None:
        """Embed a throwaway query so the model is in memory for the next
        question. Failures don't matter here: the question will report them."""
        try:
            async with httpx.AsyncClient(
                base_url=self.url,
                timeout=WARM_TIMEOUT,
                trust_env=False,
                transport=self.transport,
            ) as client:
                await self.embed(client, "warm up")
        except Fallback, httpx.HTTPError, ValueError, KeyError, IndexError, TypeError:
            pass

    async def __call__(self, question: str) -> tuple[str, list[float]]:
        """The installed model's digest and the question's vector."""
        try:
            async with (
                asyncio.timeout(self.timeout),
                httpx.AsyncClient(
                    base_url=self.url,
                    timeout=self.timeout,
                    trust_env=False,
                    transport=self.transport,
                ) as client,
            ):
                digest = await self.digest(client)
                vector = await self.embed(client, question)
                if await self.digest(client) != digest:
                    raise Fallback("stale")
                return digest, vector
        except TimeoutError as error:
            raise Fallback("timeout") from error
        except httpx.TimeoutException as error:
            raise Fallback("timeout") from error
        except httpx.ConnectError as error:
            raise Fallback("offline") from error
        except (httpx.HTTPError, ValueError, KeyError, IndexError, TypeError) as error:
            raise Fallback("error") from error


class HybridRetriever:
    def __init__(self, model: str, embed_query) -> None:
        self.model = model
        self.embed_query = embed_query
        self.lock = threading.Lock()
        # The most recently used book's vectors, checked against its passages.
        self.loaded: LoadedIndex | None = None
        self.warming = False

    # Setting ---------------------------------------------------------------

    @staticmethod
    def enabled(library: Library) -> bool:
        with library.connect() as db:
            row = db.execute(
                "SELECT value FROM app_settings WHERE key = ?", (HYBRID_SETTING,)
            ).fetchone()
        return row is not None and row[0] == "on"

    @staticmethod
    def set_enabled(library: Library, enabled: bool) -> None:
        with library.connect() as db, db:
            db.execute(
                "INSERT OR REPLACE INTO app_settings VALUES (?, ?)",
                (HYBRID_SETTING, "on" if enabled else "off"),
            )

    # Index -----------------------------------------------------------------

    def ready_job(self, library: Library, book_id: str) -> dict:
        """The book's finished job for this model, or Fallback explaining why not."""
        with library.connect() as db:
            job = db.execute(
                "SELECT id, status, indexed, total, model, fingerprint "
                "FROM semantic_jobs WHERE book_id = ?",
                (book_id,),
            ).fetchone()
        if job is None:
            raise Fallback("no_index")
        if job["model"] != self.model:
            raise Fallback("other_model")
        if job["status"] != "complete" or job["indexed"] != job["total"]:
            raise Fallback("incomplete")
        return dict(job)

    def load(
        self, library: Library, book_id: str, job: dict, digest: str
    ) -> LoadedIndex:
        """Vectors in rowid order, once their fingerprint matches the book's
        current passages and the installed model's digest."""
        key = (book_id, job["id"], job["fingerprint"], digest)
        with self.lock:
            if self.loaded is not None and self.loaded.key == key:
                return self.loaded
        with library.connect() as db:
            table = book_passage_table(db, book_id)
            if table is None:
                raise Fallback("no_index")
            db.execute("BEGIN")
            if completed_semantic_index(db, book_id) != (job["id"], job["fingerprint"]):
                raise Fallback("stale")
            passages = book_passages(db, table)
            if (
                index_fingerprint(passages, book_id, self.model, digest)
                != job["fingerprint"]
            ):
                raise Fallback("stale")
            rows = db.execute(
                "SELECT position, vector FROM semantic_vectors WHERE book_id = ? "
                "ORDER BY position",
                (book_id,),
            ).fetchall()
        if [row["position"] for row in rows] != list(range(len(passages))):
            raise Fallback("incomplete")
        try:
            vectors = [array("f", row["vector"]) for row in rows]
        except (ValueError, TypeError) as error:
            raise Fallback("stale") from error
        if (
            not vectors
            or not vectors[0]
            or any(
                len(vector) != len(vectors[0]) or not math.isfinite(math.hypot(*vector))
                for vector in vectors
            )
        ):
            raise Fallback("stale")
        loaded = LoadedIndex(key, [row["rowid"] for row in passages], vectors)
        with self.lock:
            self.loaded = loaded
        return loaded

    @staticmethod
    def ranked_rowids(index: LoadedIndex, query: array) -> list[int]:
        if len(query) != len(index.vectors[0]):
            raise Fallback("stale")
        scores = sorted(
            (-math.sumprod(query, vector), position)
            for position, vector in enumerate(index.vectors)
        )
        return [index.rowids[position] for _, position in scores]

    async def warm(self, library: Library) -> None:
        """Page the embedding model back in, when hybrid answers are on.

        A long answer from the chat model can push the embedding model out of
        memory. The next question would then spend its whole timeout loading
        it and fall back to BM25.
        """
        warm = getattr(self.embed_query, "warm", None)
        if warm is None or self.warming:
            return
        self.warming = True
        try:
            if await run_in_threadpool(self.enabled, library):
                await warm()
        finally:
            self.warming = False

    # Retrieval ---------------------------------------------------------------

    async def semantic_ranking(
        self, library: Library, book_id: str, question: str, *, busy: bool = False
    ) -> tuple[list[int], tuple[int, str]]:
        job = await run_in_threadpool(self.ready_job, library, book_id)
        if busy:
            # An embedding batch in flight holds Ollama for several seconds,
            # so the question would wait out the whole timeout.
            raise Fallback("indexing")
        digest, vector = await self.embed_query(question)
        try:
            query = unit(vector)
        except (ValueError, TypeError, OverflowError) as error:
            raise Fallback("error") from error
        index = await run_in_threadpool(self.load, library, book_id, job, digest)
        ranking = await run_in_threadpool(self.ranked_rowids, index, query)
        return ranking, (job["id"], job["fingerprint"])

    async def retrieve(
        self, library: Library, book_id: str, question: str, *, busy: bool = False
    ) -> Retrieval:
        """Whole-book evidence: hybrid when possible, BM25 otherwise.

        `busy` says the semantic indexer is embedding a batch right now.
        """

        def keyword(fallback: str | None = None) -> Retrieval:
            passages = library.search(book_id, question, full_text=True)
            return Retrieval(passages, "bm25", fallback)

        if not await run_in_threadpool(self.enabled, library) or is_overview_question(
            question
        ):
            return await run_in_threadpool(keyword)
        try:
            semantic = await self.semantic_ranking(
                library, book_id, question, busy=busy
            )
            passages = await run_in_threadpool(
                library.search, book_id, question, full_text=True, semantic=semantic
            )
        except Fallback as fallback:
            return await run_in_threadpool(keyword, fallback.reason)
        except StaleSemanticIndex:
            return await run_in_threadpool(keyword, "stale")
        return Retrieval(passages, "hybrid")


def ollama_retriever(model: str) -> HybridRetriever:
    return HybridRetriever(model, QueryEmbedder(model))


class EvidenceSigner:
    """Signs retrieved evidence so a later /answer can trust it unchanged.

    The key lives only in this process: after a restart, old tokens fail and
    the reader asks again.
    """

    def __init__(self, key: bytes | None = None) -> None:
        self.key = key or secrets.token_bytes(32)

    def sign(self, book_id: str, question: str, passages: list[dict]) -> str:
        message = json.dumps(
            [book_id, question, passages],
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
        ).encode("utf-8")
        return hmac.new(self.key, message, hashlib.sha256).hexdigest()

    def verify(
        self, book_id: str, question: str, passages: list[dict], token: str
    ) -> bool:
        return hmac.compare_digest(self.sign(book_id, question, passages), token)
