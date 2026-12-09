import asyncio
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

import httpx
from fastapi import HTTPException
from pydantic import ValidationError

from backend import main
from backend.answers import CHAT_URL
from backend.library import Library
from backend.main import (
    HistoryEntry,
    Question,
    delete_history,
    get_history,
    save_history,
)


class Connected:
    """A request whose browser stays connected."""

    async def receive(self) -> dict:
        await asyncio.Event().wait()
        return {"type": "http.disconnect"}


def ask(book_id: str, query: Question, *, browser: bool = False) -> dict:
    return asyncio.run(main.ask(book_id, query, Connected(), browser))  # ty: ignore[invalid-argument-type]


def ollama_stream(content: str) -> httpx.Response:
    lines = [json.dumps({"message": {"content": token}}) for token in content.split()]
    lines.append(json.dumps({"message": {"content": ""}, "done": True}))
    return httpx.Response(
        200,
        request=httpx.Request("POST", "http://localhost/api/chat"),
        content="\n".join(lines).encode(),
    )


def answer_events(
    book_id: str, body: dict, ollama: httpx.Response | Exception | None = None
) -> tuple[int, list[dict], list[dict]]:
    """Post a question and return the status, the NDJSON events and the
    requests that reached Ollama, which replies with `ollama`."""
    sent_to_ollama = []
    original = httpx.AsyncClient.send

    async def send(client: httpx.AsyncClient, request: httpx.Request, **kwargs):
        if request.url != CHAT_URL:
            return await original(client, request, **kwargs)
        sent_to_ollama.append(json.loads(request.content))
        if isinstance(ollama, Exception):
            raise ollama
        assert ollama is not None, "Ollama was not expected to be called."
        return ollama

    async def post() -> httpx.Response:
        transport = httpx.ASGITransport(app=main.app)
        async with httpx.AsyncClient(
            transport=transport, base_url="http://127.0.0.1:8000"
        ) as client:
            return await client.post(f"/api/books/{book_id}/answer", json=body)

    with patch.object(httpx.AsyncClient, "send", send):
        response = asyncio.run(post())
    if response.headers["content-type"] != "application/x-ndjson":
        return response.status_code, [response.json()], sent_to_ollama
    events = [json.loads(line) for line in response.text.splitlines() if line]
    return response.status_code, events, sent_to_ollama


class PageScopeTests(TestCase):
    def setUp(self):
        directory = self.enterContext(TemporaryDirectory())
        library = Library(Path(directory))
        self.book_id = "a" * 64
        with library.connect() as db, db:
            db.execute(
                "INSERT INTO books (id, title, pages) VALUES (?, 'Example book', 3)",
                (self.book_id,),
            )
            db.executemany(
                "INSERT INTO passages VALUES (?, ?, '', ?)",
                [
                    (self.book_id, 1, "The sundial uses a shadow to show the hour."),
                    (self.book_id, 2, "This sundial has Roman numerals."),
                ],
            )
        self.enterContext(patch("backend.main.library", library))

    def test_scoped_question_only_sends_selected_page_to_ollama(self):
        query = Question(text="How does this sundial work?", page=2)
        self.assertEqual([p["page"] for p in ask(self.book_id, query)["passages"]], [2])
        whole_book = ask(self.book_id, Question(text=query.text))
        self.assertEqual({p["page"] for p in whole_book["passages"]}, {1, 2})

        model_claim = {"text": "The sundial has Roman numerals.", "passage_ids": [1]}
        reply = ollama_stream(json.dumps({"claims": [model_claim]}))
        status, events, (request,) = answer_events(
            self.book_id, query.model_dump(), reply
        )
        self.assertEqual(status, 200)
        evidence = json.loads(request["messages"][1]["content"])["passages"]
        self.assertEqual(
            [p["text"] for p in evidence], ["This sundial has Roman numerals."]
        )
        self.assertEqual({event["type"] for event in events[:-1]}, {"delta"})
        self.assertEqual(events[-1]["type"], "answer")
        self.assertEqual(events[-1]["claims"][0]["pages"], [2])
        self.assertEqual(
            events[-1]["claims"][0]["page_highlights"],
            {"2": ["This sundial has Roman numerals."]},
        )

    def test_scoped_question_falls_back_to_page_text_without_matching_terms(self):
        query = Question(text="Explain this example", page=2)
        passages = ask(self.book_id, query)["passages"]
        self.assertEqual(
            [p["excerpt"] for p in passages], ["This sundial has Roman numerals."]
        )

    def test_browser_prompt_uses_scoped_evidence_without_calling_ollama(self):
        query = Question(text="Explain this sundial", page=2)
        with patch("backend.answers.httpx.AsyncClient.send") as chat:
            result = ask(self.book_id, query, browser=True)
        chat.assert_not_called()
        self.assertEqual([p["page"] for p in result["passages"]], [2])
        prompt = result["browser_prompt"]
        self.assertEqual(
            json.loads(prompt["input"])["passages"],
            [{"id": 1, "section": "", "text": "This sundial has Roman numerals."}],
        )
        self.assertEqual(
            prompt["schema"]["properties"]["claims"]["items"]["properties"][
                "passage_ids"
            ]["items"]["enum"],
            [1],
        )

    def test_blank_page_does_not_use_document_metadata_or_call_ollama(self):
        query = Question(text="How many pages does the PDF have?", page=3)
        self.assertEqual(ask(self.book_id, query), {"passages": []})
        self.assertEqual(
            answer_events(self.book_id, query.model_dump()),
            (200, [{"type": "answer", "claims": []}], []),
        )

    def test_page_outside_book_is_rejected_by_both_routes(self):
        query = Question(text="Explain this example", page=4)
        with self.assertRaises(HTTPException) as error:
            ask(self.book_id, query)
        self.assertEqual(error.exception.status_code, 422)
        self.assertEqual(answer_events(self.book_id, query.model_dump())[0], 422)

    def test_unknown_book_fails_before_the_stream_starts(self):
        self.assertEqual(answer_events("b" * 64, {"text": "Explain this"})[0], 404)

    def test_unavailable_ollama_ends_the_stream_with_an_error(self):
        status, events, _ = answer_events(
            self.book_id,
            {"text": "Explain this sundial", "page": 2},
            httpx.ConnectError("Connection refused"),
        )
        self.assertEqual(status, 200)
        self.assertEqual(events[-1]["type"], "error")
        self.assertIn("Check that Ollama is running", events[-1]["message"])

    def test_unexpected_failures_end_the_stream_without_details(self):
        with (
            patch.object(main.library, "search_page", side_effect=RuntimeError("x")),
            self.assertLogs("backend.main", "ERROR"),
        ):
            status, events, _ = answer_events(
                self.book_id, {"text": "Explain this sundial", "page": 2}
            )
        self.assertEqual(
            (status, events), (200, [{"type": "error", "message": "Answer failed."}])
        )

    def test_disconnect_cancels_the_in_flight_ollama_request(self):
        async def run(disconnect_before_token: bool):
            upstream_started = asyncio.Event()
            first_token = asyncio.Event()
            closed = asyncio.Event()

            class Tokens(httpx.AsyncByteStream):
                async def __aiter__(self):
                    upstream_started.set()
                    if disconnect_before_token:
                        await asyncio.Future()
                    yield b'{"message": {"content": "{"}}\n'
                    await asyncio.Future()  # Ollama is still writing.

                async def aclose(self):
                    closed.set()

            reply = httpx.Response(
                200,
                request=httpx.Request("POST", "http://localhost/api/chat"),
                stream=Tokens(),
            )
            body = json.dumps({"text": "Explain this sundial", "page": 2}).encode()
            requested = False

            async def receive():
                nonlocal requested
                if not requested:
                    requested = True
                    return {"type": "http.request", "body": body}
                await (
                    upstream_started if disconnect_before_token else first_token
                ).wait()
                return {"type": "http.disconnect"}

            async def send(message):
                if message["type"] == "http.response.body" and b"delta" in message.get(
                    "body", b""
                ):
                    first_token.set()
                    await asyncio.Future()  # The network write is still pending.

            scope = {
                "type": "http",
                "asgi": {"version": "3.0", "spec_version": "2.4"},
                "http_version": "1.1",
                "method": "POST",
                "scheme": "http",
                "path": f"/api/books/{self.book_id}/answer",
                "raw_path": f"/api/books/{self.book_id}/answer".encode(),
                "query_string": b"",
                "root_path": "",
                "headers": [
                    (b"host", b"127.0.0.1:8000"),
                    (b"content-type", b"application/json"),
                    (b"content-length", str(len(body)).encode()),
                ],
                "client": ("127.0.0.1", 50000),
                "server": ("127.0.0.1", 8000),
            }
            with patch("backend.answers.httpx.AsyncClient.send", return_value=reply):
                await asyncio.wait_for(main.app(scope, receive, send), timeout=2)
            self.assertEqual(first_token.is_set(), not disconnect_before_token)
            self.assertTrue(closed.is_set())

        for disconnect_before_token in (True, False):
            with self.subTest(disconnect_before_token=disconnect_before_token):
                asyncio.run(run(disconnect_before_token))

    def test_history_keeps_related_passages_only_with_an_abstention(self):
        related = [
            {
                "page": 2,
                "section": "Sundials",
                "excerpt": "A long excerpt " * 40,
                "anchors": ["first anchor", "second anchor"],
            },
            {"page": 2, "section": "", "excerpt": "Another passage."},
        ]
        abstention = save_history(
            self.book_id,
            HistoryEntry.model_validate(
                {
                    "question": "Who built it?",
                    "page": 2,
                    "engine": "Ollama",
                    "claims": [],
                    "related": related,
                }
            ),
        )
        answer = save_history(
            self.book_id,
            HistoryEntry.model_validate(
                {
                    "question": "What does it show?",
                    "engine": "Ollama",
                    "claims": [{"text": "Roman numerals.", "pages": [2]}],
                }
            ),
        )
        saved = {entry["id"]: entry for entry in get_history(self.book_id)}
        # The full excerpt and anchors survive; nothing is shortened.
        self.assertEqual(saved[abstention["id"]]["related"], related)
        self.assertNotIn("related", saved[answer["id"]])

        rejected = (
            {
                "claims": [{"text": "Roman numerals.", "pages": [2]}],
                "related": related[:1],
            },
            {"claims": [], "related": [{**related[0], "page": 3}]},
        )
        for change in rejected:
            with self.subTest(change=change), self.assertRaises(HTTPException) as error:
                save_history(
                    self.book_id,
                    HistoryEntry.model_validate(
                        {"question": "Q?", "page": 2, "engine": "Ollama"} | change
                    ),
                )
            self.assertEqual(error.exception.status_code, 422)
        with self.assertRaises(ValidationError):
            HistoryEntry.model_validate(
                {
                    "question": "Q?",
                    "engine": "Ollama",
                    "claims": [],
                    "related": related * 2,
                }
            )

    def test_history_preserves_original_evidence_and_scopes_deletion_to_the_book(self):
        question = HistoryEntry.model_validate(
            {
                "question": "Explain this example",
                "page": 2,
                "engine": "Chrome AI",
                "claims": [
                    {
                        "text": "The sundial has Roman numerals.",
                        "pages": [2],
                        "page_highlights": {2: ["Roman numerals"]},
                    }
                ],
            }
        )
        cited = save_history(self.book_id, question)
        metadata = save_history(
            self.book_id,
            HistoryEntry.model_validate(
                {
                    "question": "How many pages does this PDF have?",
                    "engine": "PDF",
                    "claims": [{"text": "The PDF has 3 pages.", "pages": []}],
                }
            ),
        )
        self.assertEqual(
            [entry["id"] for entry in get_history(self.book_id)],
            [metadata["id"], cited["id"]],
        )
        self.assertEqual(
            get_history(self.book_id)[1]["claims"][0]["page_highlights"],
            {"2": ["Roman numerals"]},
        )
        with self.assertRaises(HTTPException) as error:
            delete_history("b" * 64, cited["id"])
        self.assertEqual(error.exception.status_code, 404)
        delete_history(self.book_id, cited["id"])
        self.assertEqual(get_history(self.book_id), [metadata])
