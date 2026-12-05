import asyncio
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

import httpx
from fastapi import HTTPException, Request

from backend.library import Library
from backend.main import (
    HistoryEntry,
    Question,
    answer,
    ask,
    delete_history,
    generate_answer,
    get_history,
    save_history,
)


class PageScopeTests(TestCase):
    def setUp(self):
        directory = self.enterContext(TemporaryDirectory())
        library = Library(Path(directory))
        self.book_id = "a" * 64
        with library.connect() as db, db:
            db.execute(
                "INSERT INTO books VALUES (?, 'Example book', 3)", (self.book_id,)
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
        reply = httpx.Response(
            200,
            request=httpx.Request("POST", "http://localhost/api/chat"),
            json={"message": {"content": json.dumps({"claims": [model_claim]})}},
        )
        with patch(
            "backend.answers.httpx.AsyncClient.post", return_value=reply
        ) as chat:
            result = asyncio.run(generate_answer(self.book_id, query))
        request = chat.call_args.kwargs["json"]
        evidence = json.loads(request["messages"][1]["content"])["passages"]
        self.assertEqual(
            [p["text"] for p in evidence], ["This sundial has Roman numerals."]
        )
        self.assertEqual(result["claims"][0]["pages"], [2])

    def test_scoped_question_falls_back_to_page_text_without_matching_terms(self):
        query = Question(text="Explain this example", page=2)
        passages = ask(self.book_id, query)["passages"]
        self.assertEqual(
            [p["excerpt"] for p in passages], ["This sundial has Roman numerals."]
        )

    def test_browser_prompt_uses_scoped_evidence_without_calling_ollama(self):
        query = Question(text="Explain this sundial", page=2)
        with patch("backend.answers.httpx.AsyncClient.post") as chat:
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
        with patch("backend.answers.httpx.AsyncClient.post") as chat:
            self.assertEqual(
                asyncio.run(generate_answer(self.book_id, query)), {"claims": []}
            )
        chat.assert_not_called()

    def test_page_outside_book_is_rejected_by_both_routes(self):
        query = Question(text="Explain this example", page=4)
        with self.assertRaises(HTTPException) as error:
            ask(self.book_id, query)
        self.assertEqual(error.exception.status_code, 422)
        with self.assertRaises(HTTPException) as error:
            asyncio.run(generate_answer(self.book_id, query))
        self.assertEqual(error.exception.status_code, 422)

    def test_disconnect_cancels_the_in_flight_ollama_request(self):
        async def run():
            started = asyncio.Event()
            cancelled = asyncio.Event()

            async def post(*args, **kwargs):
                started.set()
                try:
                    await asyncio.Future()
                finally:
                    cancelled.set()

            async def receive():
                await started.wait()
                return {"type": "http.disconnect"}

            request = Request({"type": "http"}, receive)
            with (
                patch("backend.answers.httpx.AsyncClient.post", side_effect=post),
                self.assertRaises(HTTPException) as error,
            ):
                await asyncio.wait_for(
                    answer(
                        self.book_id,
                        Question(text="Explain this sundial", page=2),
                        request,
                    ),
                    timeout=2,
                )
            self.assertEqual(error.exception.status_code, 499)
            self.assertTrue(cancelled.is_set())

        asyncio.run(run())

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
