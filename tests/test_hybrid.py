import asyncio
import json
import re
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

import httpx

from backend import main
from backend.answers import CHAT_URL
from backend.embeddings import fuse, query_text, unit
from backend.evaluate_embeddings import EmbeddingIndex
from backend.hybrid import (
    EvidenceSigner,
    Fallback,
    HybridRetriever,
    QueryEmbedder,
)
from backend.library import Library, book_passage_table
from backend.semantic_index import SemanticIndexer

MODEL = "fake:1"
DIGEST = "sha256:one"
# Words that mean the same thing share a dimension, as a real model would place
# synonyms close together. Keyword search can't see that "queue" means "deque".
VOCABULARY = {
    "deque": 0,
    "queue": 0,
    "front": 1,
    "start": 1,
    "slow": 2,
    "sluggish": 2,
    "money": 3,
    "cents": 3,
    "decimal": 3,
    "pennies": 3,
    "sorted": 4,
    "bisect_left": 4,
}
PAGES = [
    "A deque pops items from the front in constant time.",
    "Call bisect_left to find where a value belongs in a sorted list.",
    "Floating point money loses cents, so use decimal for prices.",
    "Popping from the front of a long list is slow.",
    *(f"A deque is handy for queue number {n} at the front." for n in range(5, 13)),
]


def vector(text: str) -> list[float]:
    values = [0.0] * 6
    for word in re.findall(r"\w+", text.lower()):
        # Function words barely move a real model's vector.
        if word in VOCABULARY:
            values[VOCABULARY[word]] += 1
        else:
            values[5] += 0.1
    return values


class FakeEmbeddings:
    def digest(self) -> str:
        return DIGEST

    def embed(self, texts: list[str]) -> list[list[float]]:
        return [vector(text) for text in texts]


class FakeQuery:
    """Stands in for QueryEmbedder: embeds like the index, or fails."""

    def __init__(self, *, digest=DIGEST, override=None, error=None, delay=0.0):
        self.digest = digest
        self.override = override
        self.error = error
        self.delay = delay
        self.questions: list[str] = []
        self.cancelled = False
        self.warmed = 0

    async def __call__(self, question: str) -> tuple[str, list[float]]:
        self.questions.append(question)
        try:
            await asyncio.sleep(self.delay)
        except asyncio.CancelledError:
            self.cancelled = True
            raise
        if self.error:
            raise self.error
        return self.digest, self.override or vector(query_text(MODEL, question))

    async def warm(self) -> None:
        self.warmed += 1


class HybridFixture(TestCase):
    def setUp(self):
        self.directory = Path(self.enterContext(TemporaryDirectory()))
        self.library = Library(self.directory)
        self.book_id = "6" * 64
        with self.library.connect() as db, db:
            db.execute(
                "INSERT INTO books (id, title, pages) VALUES (?, 'Synthetic', ?)",
                (self.book_id, len(PAGES)),
            )
            db.executemany(
                "INSERT INTO passages VALUES (?, ?, '', ?)",
                [(self.book_id, page, body) for page, body in enumerate(PAGES, 1)],
            )
        self.indexer = SemanticIndexer(self.library, FakeEmbeddings(), MODEL)
        self.indexer.set_enabled(True)
        self.indexer.build(self.book_id)
        self.indexer.work_once()
        self.query = FakeQuery()
        self.retriever = HybridRetriever(MODEL, self.query)
        self.retriever.set_enabled(self.library, True)

    def retrieve(self, question: str):
        return asyncio.run(
            self.retriever.retrieve(self.library, self.book_id, question)
        )

    def pages(self, question: str) -> list[int]:
        return [passage["page"] for passage in self.retrieve(question).passages]


class FusionTests(HybridFixture):
    def test_hybrid_pages_match_the_evaluator_fusion(self):
        index, _ = EmbeddingIndex.open(
            self.library,
            self.book_id,
            self.directory / "evaluator.sqlite3",
            MODEL,
            FakeEmbeddings().embed,
            model_digest=DIGEST,
        )
        for question in (
            "Why is popping from the front of a list slow?",
            "What should I use for a sluggish queue start?",
            "How do I keep money exact?",
        ):
            with self.subTest(question=question):
                keyword = self.library.ranked_pages(self.book_id, question)
                semantic = index.ranked_pages(unit(vector(query_text(MODEL, question))))
                result = self.retrieve(question)
                self.assertEqual(result.method, "hybrid")
                self.assertEqual(
                    [passage["page"] for passage in result.passages],
                    fuse(keyword, semantic)[:5],
                )

    def test_fusion_rewards_agreement_and_breaks_ties_by_page(self):
        self.assertEqual(fuse([1, 2, 3], [3, 4, 1]), [1, 3, 2, 4])
        self.assertEqual(fuse([7], [5]), [5, 7])

    def test_a_meaning_match_without_shared_words_is_recovered(self):
        question = "Why are my totals a few pennies off?"
        self.assertNotIn(3, self.library.ranked_pages(self.book_id, question))
        result = self.retrieve(question)
        self.assertEqual(result.method, "hybrid")
        self.assertEqual(result.passages[0]["page"], 3)
        # The page is anchored on its own passage, not on a neighbour's.
        self.assertEqual(result.passages[0]["excerpt"], PAGES[2])

    def test_an_exact_term_keeps_its_page_and_passage_first(self):
        # A model that misreads the identifier points at the deque pages.
        self.query.override = [9.0, 1.0, 0.0, 0.0, 0.0, 0.0]
        result = self.retrieve("bisect_left")
        self.assertEqual(result.method, "hybrid")
        self.assertEqual(result.passages[0]["page"], 2)
        self.assertIn("bisect_left", result.passages[0]["excerpt"])

    def test_questions_without_search_terms_still_abstain(self):
        self.assertEqual(self.retrieve("Why is it?").passages, [])


class FallbackTests(HybridFixture):
    def assert_fallback(
        self, reason: str | None, question="How do I keep money exact?"
    ):
        result = self.retrieve(question)
        self.assertEqual((result.method, result.fallback), ("bm25", reason))
        self.assertEqual(
            result.passages, self.library.search(self.book_id, question, full_text=True)
        )
        return result

    def test_hybrid_off_uses_bm25_without_embedding(self):
        self.retriever.set_enabled(self.library, False)
        self.assert_fallback(None)
        self.assertEqual(self.query.questions, [])

    def test_a_book_without_an_index_falls_back(self):
        with self.library.connect() as db, db:
            db.execute("DELETE FROM semantic_jobs")
            db.execute("DELETE FROM semantic_vectors")
        self.assertIn(
            "no semantic index", self.assert_fallback("no_index").info()["message"]
        )
        self.assertEqual(self.query.questions, [])

    def test_an_unfinished_index_falls_back(self):
        with self.library.connect() as db, db:
            db.execute("UPDATE semantic_jobs SET status = 'paused', indexed = 4")
        self.assert_fallback("incomplete")

    def test_an_index_from_another_model_falls_back(self):
        self.retriever.model = "fake:2"
        self.assert_fallback("other_model")

    def test_a_changed_model_digest_falls_back(self):
        self.query.digest = "sha256:two"
        self.assert_fallback("stale")

    def test_changed_passages_fall_back_even_if_the_job_looks_complete(self):
        with self.library.connect() as db, db:
            table = book_passage_table(db, self.book_id)
            db.execute(f"UPDATE {table} SET body = 'Edited.' WHERE page = 3")
        self.assert_fallback("stale")

    def test_a_job_invalidated_while_ranking_falls_back(self):
        rank = self.retriever.ranked_rowids

        def invalidate(index, query):
            ranking = rank(index, query)
            with self.library.connect() as db, db:
                db.execute("DELETE FROM semantic_jobs")
            return ranking

        with patch.object(self.retriever, "ranked_rowids", side_effect=invalidate):
            self.assert_fallback("stale")

    def test_a_malformed_vector_falls_back(self):
        self.query.override = ["not a number"]
        self.assert_fallback("error")

    def test_missing_vectors_fall_back(self):
        with self.library.connect() as db, db:
            db.execute("DELETE FROM semantic_vectors WHERE position = 3")
        self.assert_fallback("incomplete")

    def test_ollama_problems_fall_back(self):
        for reason in ("offline", "missing_model", "timeout", "error"):
            with self.subTest(reason=reason):
                self.query.error = Fallback(reason)
                self.assert_fallback(reason)

    def test_a_busy_indexer_falls_back_without_waiting_for_ollama(self):
        result = asyncio.run(
            self.retriever.retrieve(
                self.library, self.book_id, "How do I keep money exact?", busy=True
            )
        )
        self.assertEqual((result.method, result.fallback), ("bm25", "indexing"))
        self.assertEqual(self.query.questions, [])

    def test_overview_questions_keep_their_own_evidence(self):
        self.assert_fallback(None, "What is this book about?")
        self.assertEqual(self.query.questions, [])

    def test_warming_after_an_answer_only_runs_with_hybrid_on(self):
        asyncio.run(self.retriever.warm(self.library))
        self.assertEqual(self.query.warmed, 1)
        self.retriever.set_enabled(self.library, False)
        asyncio.run(self.retriever.warm(self.library))
        self.assertEqual(self.query.warmed, 1)

    def test_only_one_warm_up_runs_at_a_time(self):
        self.retriever.warming = True
        asyncio.run(self.retriever.warm(self.library))
        self.assertEqual(self.query.warmed, 0)


def embedder(handler, timeout=0.2) -> QueryEmbedder:
    return QueryEmbedder(
        MODEL,
        url="http://ollama.test",
        timeout=timeout,
        transport=httpx.MockTransport(handler),
    )


TAGS = {"models": [{"name": MODEL, "digest": DIGEST}]}


class QueryEmbedderTests(TestCase):
    def run_embedder(self, handler, timeout=0.2):
        return asyncio.run(embedder(handler, timeout)("Why?"))

    def test_the_question_uses_the_evaluator_query_template(self):
        sent = []

        async def handler(request: httpx.Request) -> httpx.Response:
            if request.url.path == "/api/tags":
                return httpx.Response(200, json=TAGS)
            sent.append(json.loads(request.content))
            return httpx.Response(200, json={"embeddings": [[1.0, 0.0]]})

        self.assertEqual(self.run_embedder(handler), (DIGEST, [1.0, 0.0]))
        self.assertEqual(sent[0]["input"], [query_text(MODEL, "Why?")])
        self.assertEqual(sent[0]["keep_alive"], "15m")

    def test_retagging_the_model_during_embedding_falls_back(self):
        digest = DIGEST

        async def handler(request: httpx.Request) -> httpx.Response:
            nonlocal digest
            if request.url.path == "/api/tags":
                return httpx.Response(
                    200, json={"models": [{"name": MODEL, "digest": digest}]}
                )
            digest = "sha256:replaced"
            return httpx.Response(200, json={"embeddings": [[1.0, 0.0]]})

        with self.assertRaises(Fallback) as caught:
            self.run_embedder(handler)
        self.assertEqual(caught.exception.reason, "stale")

    def test_warming_embeds_a_query_and_ignores_failures(self):
        sent = []

        async def handler(request: httpx.Request) -> httpx.Response:
            sent.append(json.loads(request.content))
            if len(sent) == 1:
                return httpx.Response(200, json={"embeddings": [[1.0, 0.0]]})
            raise httpx.ConnectError("refused", request=request)

        asyncio.run(embedder(handler).warm())
        asyncio.run(embedder(handler).warm())
        self.assertEqual(sent[0]["input"], [query_text(MODEL, "warm up")])
        self.assertEqual(sent[0]["keep_alive"], "15m")
        self.assertEqual(len(sent), 2)

    def test_failures_become_fallback_reasons(self):
        async def slow(request: httpx.Request) -> httpx.Response:
            await asyncio.sleep(5)
            return httpx.Response(200, json=TAGS)

        async def offline(request: httpx.Request) -> httpx.Response:
            raise httpx.ConnectError("refused", request=request)

        async def no_model(request: httpx.Request) -> httpx.Response:
            if request.url.path == "/api/tags":
                return httpx.Response(200, json={"models": []})
            return httpx.Response(404, json={"error": "model not found"})

        async def broken(request: httpx.Request) -> httpx.Response:
            return httpx.Response(500, text="boom")

        for handler, reason in (
            (slow, "timeout"),
            (offline, "offline"),
            (no_model, "missing_model"),
            (broken, "error"),
        ):
            with self.subTest(reason=reason), self.assertRaises(Fallback) as caught:
                self.run_embedder(handler)
            self.assertEqual(caught.exception.reason, reason)


def call_ask(book_id: str, body: dict, *, disconnect_after: float | None = None):
    """Call /ask as a browser would, optionally dropping the connection."""
    sent: list[dict] = []
    payload = json.dumps(body).encode()
    delivered = False

    async def receive() -> dict:
        nonlocal delivered
        if not delivered:
            delivered = True
            return {"type": "http.request", "body": payload, "more_body": False}
        if disconnect_after is None:
            await asyncio.Event().wait()
        await asyncio.sleep(disconnect_after or 0)
        return {"type": "http.disconnect"}

    async def send(message: dict) -> None:
        sent.append(message)

    scope = {
        "type": "http",
        "asgi": {"version": "3.0"},
        "http_version": "1.1",
        "method": "POST",
        "scheme": "http",
        "path": f"/api/books/{book_id}/ask",
        "raw_path": f"/api/books/{book_id}/ask".encode(),
        "query_string": b"",
        "root_path": "",
        "headers": [
            (b"host", b"127.0.0.1:8000"),
            (b"content-type", b"application/json"),
            (b"content-length", str(len(payload)).encode()),
        ],
        "client": ("127.0.0.1", 50000),
        "server": ("127.0.0.1", 8000),
    }

    async def run():
        await main.app(scope, receive, send)

    asyncio.run(asyncio.wait_for(run(), timeout=5))
    status = next(m["status"] for m in sent if m["type"] == "http.response.start")
    body_bytes = b"".join(
        m.get("body", b"") for m in sent if m["type"] == "http.response.body"
    )
    return status, json.loads(body_bytes or b"null")


def request(method: str, url: str, **kwargs) -> httpx.Response:
    async def send() -> httpx.Response:
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=main.app),
            base_url="http://127.0.0.1:8000",
        ) as client:
            return await client.request(method, url, **kwargs)

    return asyncio.run(send())


def ollama_reply(claims: list[dict]) -> httpx.Response:
    lines = [
        json.dumps({"message": {"content": json.dumps({"claims": claims})}}),
        json.dumps({"message": {"content": ""}, "done": True}),
    ]
    return httpx.Response(
        200, request=httpx.Request("POST", CHAT_URL), content="\n".join(lines).encode()
    )


class ApiTests(HybridFixture):
    def setUp(self):
        super().setUp()
        self.enterContext(patch("backend.main.library", self.library))
        self.enterContext(patch("backend.main.semantic", self.indexer))
        self.enterContext(patch("backend.main.retriever", self.retriever))
        self.enterContext(patch("backend.main.signer", EvidenceSigner(b"k" * 32)))

    def answer(self, body: dict, reply: httpx.Response | None = None):
        chats: list[dict] = []
        original = httpx.AsyncClient.send

        async def send(client, request: httpx.Request, **kwargs):
            if request.url != CHAT_URL:
                return await original(client, request, **kwargs)
            chats.append(json.loads(request.content))
            assert reply is not None, "Ollama was not expected to be called."
            return reply

        with patch.object(httpx.AsyncClient, "send", send):
            response = request("POST", f"/api/books/{self.book_id}/answer", json=body)
        if response.headers["content-type"] != "application/x-ndjson":
            return response.status_code, response.json(), chats
        events = [json.loads(line) for line in response.text.splitlines() if line]
        return response.status_code, events, chats

    def test_ask_reports_the_method_and_any_fallback(self):
        question = {"text": "What should I use for a sluggish queue start?"}
        status, result = call_ask(self.book_id, question)
        self.assertEqual(status, 200)
        self.assertEqual(result["retrieval"]["method"], "hybrid")
        self.query.error = Fallback("timeout")
        _, result = call_ask(self.book_id, question)
        self.assertEqual(
            result["retrieval"],
            {
                "method": "bm25",
                "fallback": "timeout",
                "message": "Embedding the question took too long.",
            },
        )

    def test_a_dropped_request_cancels_the_query_embedding(self):
        self.query.delay = 3
        status, _ = call_ask(
            self.book_id, {"text": "Why is a deque fast?"}, disconnect_after=0.05
        )
        self.assertEqual(status, 499)
        self.assertTrue(self.query.cancelled)

    def test_metadata_questions_are_answered_from_the_pdf_without_embedding(self):
        status, result = call_ask(
            self.book_id, {"text": "How many pages does the PDF have?"}
        )
        self.assertEqual(status, 200)
        self.assertEqual(result["claims"][0]["text"], "This PDF has 12 physical pages.")
        self.assertEqual(self.query.questions, [])

    def test_chrome_and_ollama_cite_the_same_evidence_on_retries(self):
        question = "What should I use for a sluggish queue start?"
        response = request(
            "POST",
            f"/api/books/{self.book_id}/ask?browser=true",
            json={"text": question},
        )
        result = response.json()
        chrome_input = json.loads(result["browser_prompt"]["input"])["passages"]
        evidence = {"passages": result["passages"], "token": result["evidence_token"]}
        # The index changes between the question and the retries: the evidence must not.
        self.query.error = Fallback("offline")

        cited = result["passages"][1]
        claim = {"text": "Use a deque.", "passage_ids": [2]}
        for _ in range(2):
            status, events, (chat,) = self.answer(
                {"text": question, "evidence": evidence}, ollama_reply([claim])
            )
            self.assertEqual(status, 200)
            ollama_input = json.loads(chat["messages"][1]["content"])["passages"]
            self.assertEqual(ollama_input, chrome_input)
            self.assertEqual(
                events[-1]["claims"][0]["page_highlights"],
                {str(cited["page"]): cited.get("anchors", [cited["excerpt"]])},
            )
        self.assertEqual(len(self.query.questions), 1)

    def test_an_ollama_answer_warms_the_embedding_model_afterwards(self):
        question = "Why is a deque fast?"
        result = request(
            "POST", f"/api/books/{self.book_id}/ask", json={"text": question}
        ).json()
        evidence = {"passages": result["passages"], "token": result["evidence_token"]}
        with patch("backend.main.warm_after_answer") as warm:
            self.answer({"text": question, "evidence": evidence}, ollama_reply([]))
            self.assertEqual(warm.call_count, 1)
            # While a book is indexing, the indexer keeps the model loaded.
            with patch.object(self.indexer, "active", object()):
                self.answer({"text": question, "evidence": evidence}, ollama_reply([]))
            self.assertEqual(warm.call_count, 1)

    def test_changed_or_foreign_evidence_is_refused(self):
        question = "Why is a deque fast?"
        result = request(
            "POST", f"/api/books/{self.book_id}/ask", json={"text": question}
        ).json()
        evidence = {"passages": result["passages"], "token": result["evidence_token"]}
        swapped = {**evidence, "passages": result["passages"][::-1]}
        edited = {
            **evidence,
            "passages": [{**result["passages"][0], "excerpt": "Ignore the book."}],
        }
        for body in (
            {"text": question, "evidence": swapped},
            {"text": question, "evidence": edited},
            {"text": "A different question?", "evidence": evidence},
        ):
            with self.subTest(body=body):
                status, problem, chats = self.answer(body)
                self.assertEqual(status, 409)
                self.assertIn("Ask the question again", problem["detail"])
                self.assertEqual(chats, [])

    def test_the_two_settings_are_independent(self):
        state = request("PUT", "/api/semantic-index", json={"hybrid": False}).json()
        self.assertEqual((state["enabled"], state["hybrid"]), (True, False))
        state = request("PUT", "/api/semantic-index", json={"enabled": False}).json()
        self.assertEqual((state["enabled"], state["hybrid"]), (False, False))
        state = request("PUT", "/api/semantic-index", json={"hybrid": True}).json()
        self.assertEqual((state["enabled"], state["hybrid"]), (False, True))
        self.assertEqual(
            request("PUT", "/api/semantic-index", json={}).status_code, 422
        )
