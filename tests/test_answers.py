import json
from io import BytesIO
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch
from urllib.error import URLError

from backend.answers import (
    AnswerUnavailable,
    answer_author_question,
    answer_book,
    answer_document_question,
    answer_from_passages,
    focus_exception_evidence,
    traceback_examples,
)
from backend.evaluate_answers import score
from backend.library import Library

PASSAGES = [
    {"page": 130, "section": "Iterators", "excerpt": "Example on another page."},
    {"page": 108, "section": "zip", "excerpt": "A length mismatch raises ValueError."},
]


def model_response(claims: list[dict]) -> BytesIO:
    return BytesIO(
        json.dumps({"message": {"content": json.dumps({"claims": claims})}}).encode()
    )


class GroundedAnswerTests(TestCase):
    def test_passage_ids_resolve_to_physical_pages(self):
        reply = model_response(
            [{"text": "It raises ValueError.", "passage_ids": [2, 2]}]
        )
        with patch("backend.answers.urlopen", return_value=reply):
            self.assertEqual(
                answer_from_passages("What happens?", PASSAGES),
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
            patch("backend.answers.urlopen", return_value=reply),
            self.assertRaises(AnswerUnavailable),
        ):
            answer_from_passages("What happens?", PASSAGES)

    def test_model_can_abstain(self):
        with patch("backend.answers.urlopen", return_value=model_response([])):
            self.assertEqual(answer_from_passages("Which web framework?", PASSAGES), [])

    def test_empty_evidence_skips_ollama(self):
        with patch("backend.answers.urlopen") as chat:
            self.assertEqual(answer_from_passages("Which web framework?", []), [])
            chat.assert_not_called()

    def test_unavailable_model_returns_actionable_error(self):
        with (
            patch(
                "backend.answers.urlopen", side_effect=URLError("Connection refused")
            ),
            self.assertRaisesRegex(AnswerUnavailable, "Check that Ollama is running"),
        ):
            answer_from_passages("What happens?", PASSAGES)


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
        with patch("backend.answers.urlopen") as chat:
            answer = answer_from_passages(question, [passage])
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
            patch.object(library, "book", return_value={"pages": 332}),
            patch.object(library, "search") as search,
            patch("backend.answers.urlopen") as chat,
        ):
            expected = [{"text": "This PDF has 332 physical pages.", "pages": []}]
            for question in (
                "how many pages does the pdf have ?",
                "How many pages are there in this book?",
                "What is the page count of the PDF?",
            ):
                with self.subTest(question=question):
                    self.assertEqual(answer_book(library, "book", question), expected)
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
        with patch.object(
            Library, "author_evidence", return_value=("Baldurs L.", None)
        ):
            self.assertEqual(
                answer_author_question(
                    Library(Path(".")), "book", "Who is the author(s) ?"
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
