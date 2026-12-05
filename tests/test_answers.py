import json
from io import BytesIO
from unittest import TestCase
from unittest.mock import patch
from urllib.error import URLError

from backend.answers import AnswerUnavailable, answer_from_passages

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
                [{"text": "It raises ValueError.", "pages": [108]}],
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
