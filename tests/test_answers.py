import asyncio
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

import httpx

from backend.answers import (
    AnswerUnavailable,
    answer_author_question,
    answer_book,
    answer_document_question,
    answer_from_passages,
    final_claims,
    focus_exception_evidence,
    stream_from_passages,
    traceback_examples,
)
from backend.evaluate_answers import score
from backend.library import Library

PASSAGES = [
    {"page": 130, "section": "Iterators", "excerpt": "Example on another page."},
    {"page": 108, "section": "zip", "excerpt": "A length mismatch raises ValueError."},
]


def ollama_stream(content: str, size: int = 7) -> httpx.Response:
    """Ollama's streamed chat reply: one JSON line per token, then a final line."""
    lines = [
        json.dumps({"message": {"content": content[start : start + size]}})
        for start in range(0, len(content), size)
    ]
    lines.append(json.dumps({"message": {"content": ""}, "done": True}))
    return httpx.Response(
        200,
        request=httpx.Request("POST", "http://localhost/api/chat"),
        content="\n".join(lines).encode(),
    )


def model_response(claims: list[dict]) -> httpx.Response:
    return ollama_stream(json.dumps({"claims": claims}))


async def collect(events) -> list[dict]:
    return [event async for event in events]


class GroundedAnswerTests(TestCase):
    def test_passage_ids_resolve_to_physical_pages(self):
        reply = model_response(
            [{"text": "It raises ValueError.", "passage_ids": [2, 2]}]
        )
        with patch("backend.answers.httpx.AsyncClient.send", return_value=reply):
            self.assertEqual(
                asyncio.run(answer_from_passages("What happens?", PASSAGES)),
                [
                    {
                        "text": "It raises ValueError.",
                        "pages": [108],
                        "page_highlights": {108: [PASSAGES[1]["excerpt"]]},
                    }
                ],
            )

    def test_out_of_range_citation_is_rejected(self):
        reply = model_response([{"text": "It raises ValueError.", "passage_ids": [3]}])
        with (
            patch("backend.answers.httpx.AsyncClient.send", return_value=reply),
            self.assertRaises(AnswerUnavailable),
        ):
            asyncio.run(answer_from_passages("What happens?", PASSAGES))

    def test_model_can_abstain(self):
        with patch(
            "backend.answers.httpx.AsyncClient.send", return_value=model_response([])
        ):
            self.assertEqual(
                asyncio.run(answer_from_passages("Which web framework?", PASSAGES)), []
            )

    def test_empty_evidence_skips_ollama(self):
        with patch("backend.answers.httpx.AsyncClient.send") as chat:
            self.assertEqual(
                asyncio.run(answer_from_passages("Which web framework?", [])), []
            )
            chat.assert_not_called()

    def test_unavailable_model_returns_actionable_error(self):
        with (
            patch(
                "backend.answers.httpx.AsyncClient.send",
                side_effect=httpx.ConnectError("Connection refused"),
            ),
            self.assertRaisesRegex(AnswerUnavailable, "Check that Ollama is running"),
        ):
            asyncio.run(answer_from_passages("What happens?", PASSAGES))


class StreamedAnswerTests(TestCase):
    def test_text_streams_before_the_validated_answer(self):
        content = json.dumps(
            {"claims": [{"text": "It raises ValueError.", "passage_ids": [2]}]}
        )
        with patch(
            "backend.answers.httpx.AsyncClient.send",
            return_value=ollama_stream(content),
        ) as chat:
            events = asyncio.run(collect(stream_from_passages("Why?", PASSAGES)))
        self.assertTrue(json.loads(chat.call_args.kwargs["request"].content)["stream"])
        deltas = [event for event in events if event["type"] == "delta"]
        self.assertGreater(len(deltas), 1)
        self.assertEqual("".join(event["text"] for event in deltas), content)
        self.assertEqual(
            events[-1],
            {
                "type": "answer",
                "claims": [
                    {
                        "text": "It raises ValueError.",
                        "pages": [108],
                        "page_highlights": {108: [PASSAGES[1]["excerpt"]]},
                    }
                ],
            },
        )
        self.assertEqual([event["type"] for event in events].count("answer"), 1)

    def test_direct_answers_arrive_as_one_event(self):
        with patch("backend.answers.httpx.AsyncClient.send") as chat:
            events = asyncio.run(collect(stream_from_passages("Why?", [])))
        chat.assert_not_called()
        self.assertEqual(events, [{"type": "answer", "claims": []}])

    def test_unusable_streams_are_refused_after_their_drafts(self):
        cases = {
            "cut off mid-answer": ollama_stream('{"claims": [{"text": "It rai'),
            "valid JSON without a completion event": httpx.Response(
                200,
                request=httpx.Request("POST", "http://localhost/api/chat"),
                content=json.dumps({"message": {"content": '{"claims":[]}'}}),
            ),
            "an Ollama error": httpx.Response(
                200,
                request=httpx.Request("POST", "http://localhost/api/chat"),
                content=b'{"message": {"content": "{"}}\n{"error": "out of memory"}',
            ),
            "a line that is not JSON": httpx.Response(
                200,
                request=httpx.Request("POST", "http://localhost/api/chat"),
                content=b"not json",
            ),
            "an HTTP error": httpx.Response(
                404, request=httpx.Request("POST", "http://localhost/api/chat")
            ),
        }
        for name, reply in cases.items():
            with (
                self.subTest(name),
                patch("backend.answers.httpx.AsyncClient.send", return_value=reply),
                self.assertRaises(AnswerUnavailable),
            ):
                asyncio.run(collect(stream_from_passages("Why?", PASSAGES)))

    def test_a_stream_without_an_answer_is_unavailable(self):
        async def drafts_only():
            yield {"type": "delta", "text": "{"}

        with self.assertRaises(AnswerUnavailable):
            asyncio.run(final_claims(drafts_only()))


class AnswerEvaluationTests(TestCase):
    def test_exception_question_prefers_a_matching_traceback_over_a_summary(self):
        question = "How do I catch it when iterators have different lengths?"
        passages = [
            {"page": 109, "excerpt": "Iterators of different lengths raise an error."},
            {
                "page": 108,
                "excerpt": "Iterators of different lengths.\nTraceback ...\nValueError: length mismatch",
            },
            {"page": 101, "excerpt": "Traceback ...\nSyntaxError: invalid syntax"},
        ]
        self.assertEqual(focus_exception_evidence(question, passages), [passages[1]])
        self.assertEqual(
            focus_exception_evidence("How do I use zip?", passages), passages
        )

    def test_traceback_example_keeps_exact_code_and_exception(self):
        source = (
            "Example\n\n"
            "for value in zip(left, right, strict=True):\n"
            "    print(value)\n\n"
            ">>>\n"
            "Traceback ...\n"
            "ValueError: zip() argument 2 is shorter than argument 1\n"
        )
        self.assertEqual(
            traceback_examples(source),
            [
                {
                    "example": "for value in zip(left, right, strict=True):\n    print(value)",
                    "exception": "ValueError",
                }
            ],
        )

    def test_exact_traceback_answer_preserves_the_physical_citation(self):
        question = "How do I catch it when iterators have different lengths?"
        passage = {
            "page": 108,
            "section": "zip",
            "excerpt": (
                "Iterators have different lengths.\n\n"
                "zip(left, right, strict=True)\n\n"
                ">>>\n"
                "Traceback ...\n"
                "ValueError: length mismatch"
            ),
        }
        with patch("backend.answers.httpx.AsyncClient.send") as chat:
            answer = asyncio.run(answer_from_passages(question, [passage]))
            self.assertEqual(score(answer, 108, (r"strict=True", r"ValueError")), "")
            chat.assert_not_called()

    def test_correct_words_on_another_page_do_not_pass(self):
        claims = [
            {"text": "Use zip with strict=True.", "pages": [108]},
            {"text": "It raises ValueError.", "pages": [130]},
        ]
        self.assertIn("ValueError", score(claims, 108, (r"\bValueError\b",)))

    def test_unsupported_question_requires_abstention(self):
        self.assertEqual(score([], None, ()), "")
        self.assertNotEqual(score([{"text": "Yes.", "pages": [108]}], None, ()), "")


class DocumentAnswerTests(TestCase):
    def test_pdf_page_count_uses_import_metadata_without_search_or_ollama(self):
        library = Library(Path("."))
        with (
            patch.object(library, "book", return_value={"pages": 332, "format": "pdf"}),
            patch.object(library, "search") as search,
            patch("backend.answers.httpx.AsyncClient.send") as chat,
        ):
            expected = [{"text": "This PDF has 332 physical pages.", "pages": []}]
            for question in (
                "how many pages does the pdf have ?",
                "How many pages are there in this book?",
                "What is the page count of the PDF?",
            ):
                with self.subTest(question=question):
                    self.assertEqual(
                        asyncio.run(answer_book(library, "book", question)), expected
                    )
            search.assert_not_called()
            chat.assert_not_called()

    def test_question_about_chapter_length_is_not_a_pdf_page_count(self):
        library = Library(Path("."))
        with patch.object(library, "book") as book:
            self.assertIsNone(
                answer_document_question(
                    library, "book", "How many pages does this chapter have?"
                )
            )
            book.assert_not_called()

    def test_metadata_answer_does_not_invent_a_page(self):
        # The answer names the book's format, so the library is opened.
        directory = self.enterContext(TemporaryDirectory())
        with patch.object(
            Library, "author_evidence", return_value=("Baldurs L.", None)
        ):
            self.assertEqual(
                answer_author_question(
                    Library(Path(directory)), "book", "Who is the author(s) ?"
                ),
                [
                    {
                        "text": "The PDF lists Baldurs L. in its author metadata.",
                        "pages": [],
                    }
                ],
            )

    def test_authors_of_other_works_still_use_passage_search(self):
        with patch.object(Library, "author_evidence") as evidence:
            answer = answer_author_question(
                Library(Path(".")),
                "book",
                "Who is the author of the Python standard library?",
            )
        self.assertIsNone(answer)
        evidence.assert_not_called()


class EvidenceBudgetTests(TestCase):
    def test_evidence_fits_the_model_context(self):
        from backend.answers import EVIDENCE_CHARS, prepare_generation

        passages = [
            {"page": page, "section": "", "excerpt": "word " * 2000}
            for page in range(1, 6)
        ]
        _, payload, _ = prepare_generation("What?", passages)
        total = sum(len(source["text"]) for source in payload["passages"])
        self.assertLessEqual(total, EVIDENCE_CHARS)
