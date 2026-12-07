import json
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from backend import evaluate_retrieval
from backend.evaluate_retrieval import (
    WORDING_CASES,
    Retrieval,
    measure,
    report_wording,
    summarize,
)
from backend.library import Library

FILLER = "Values and records appear in lists of values and more values."


def retrieval(rank: int | None, distinctive: list[str], wording="reader"):
    return Retrieval(1, wording, "Why?", 1, 1, rank, [], distinctive)


class RetrievalMissTests(TestCase):
    def setUp(self):
        self.directory = Path(self.enterContext(TemporaryDirectory()))
        self.library = Library(self.directory)
        self.book_id = "9" * 64
        pages = [
            (1, "Use zip to pair values from parallel iterators."),
            (2, "Sorting with a key function orders records."),
            *((page, FILLER) for page in range(3, 11)),
        ]
        with self.library.connect() as db, db:
            db.execute(
                "INSERT INTO books (id, title, pages) VALUES (?, 'Sample', 10)",
                (self.book_id,),
            )
            db.executemany(
                "INSERT INTO passages VALUES (?, ?, '', ?)",
                [(self.book_id, page, body) for page, body in pages],
            )

    def test_ranked_pages_extend_the_top_five_that_search_returns(self):
        question = "values records lists"
        ranked = self.library.ranked_pages(self.book_id, question)
        self.assertEqual(len(ranked), len(set(ranked)))
        self.assertGreater(len(ranked), 5)
        self.assertEqual(
            [hit["page"] for hit in self.library.search(self.book_id, question)],
            ranked[:5],
        )
        self.assertEqual(self.library.ranked_pages(self.book_id, "the a ?"), [])

    def test_term_lookups_cover_page_ranges_and_book_frequency(self):
        self.assertEqual(
            self.library.pages_with_terms(self.book_id, ["zip", "values", "key"], 1, 1),
            ["zip", "values"],
        )
        self.assertEqual(
            self.library.page_frequencies(self.book_id, ["zip", "values", "absent"]),
            (10, {"zip": 1, "values": 9, "absent": 0}),
        )

    def test_misses_are_split_by_whether_a_distinctive_word_is_shared(self):
        self.assertEqual(retrieval(5, []).outcome, "found")
        self.assertEqual(retrieval(6, ["cents"]).outcome, "ranking miss")
        self.assertEqual(retrieval(6, []).outcome, "vocabulary gap")
        self.assertEqual(retrieval(None, []).outcome, "vocabulary gap")

    def test_measure_ranks_each_wording_against_the_item_pages(self):
        cases = (
            (
                1,
                1,
                1,
                "How do I use zip with parallel iterators?",
                "How do I combine values and records from lists?",
            ),
        )
        with (
            patch.object(evaluate_retrieval, "WORDING_CASES", cases),
            patch.object(evaluate_retrieval, "DISTINCTIVE_SHARE", 0.1),
        ):
            book, reader = measure(self.library, self.book_id)
        self.assertEqual((book.rank, book.outcome), (1, "found"))
        self.assertEqual(book.best_page, 1)
        self.assertEqual(book.distinctive_terms, ["zip", "parallel", "iterators"])
        # Only common words reach page 1, so fillers outrank it.
        self.assertEqual(reader.distinctive_terms, [])
        self.assertGreater(reader.rank, 5)
        self.assertEqual(reader.outcome, "vocabulary gap")

    def test_summary_counts_outcomes_and_mean_reciprocal_rank(self):
        results = [
            retrieval(1, [], "book"),
            retrieval(2, [], "book"),
            retrieval(8, ["cents"]),
            retrieval(None, []),
        ]
        self.assertEqual(
            summarize(results),
            {
                "book": {
                    "questions": 2,
                    "found_first": 1,
                    "found_top_five": 2,
                    "mrr": 0.75,
                    "ranking_misses": 0,
                    "vocabulary_gaps": 0,
                },
                "reader": {
                    "questions": 2,
                    "found_first": 0,
                    "found_top_five": 0,
                    "mrr": 0.062,
                    "ranking_misses": 1,
                    "vocabulary_gaps": 1,
                },
            },
        )

    def test_report_saves_results_for_comparing_runs(self):
        output = self.directory / "run.json"
        with redirect_stdout(StringIO()) as printed:
            report_wording([retrieval(1, [], "book"), retrieval(8, ["cents"])], output)
        self.assertIn("RANKING MISS reader", printed.getvalue())
        saved = json.loads(output.read_text())
        self.assertEqual(saved["summary"]["reader"]["ranking_misses"], 1)
        self.assertEqual(saved["schema_version"], 1)
        self.assertEqual(saved["pdf_sha256"], evaluate_retrieval.SAMPLE_SHA256)
        self.assertEqual(saved["top_k"], 5)
        self.assertEqual(saved["results"][1]["outcome"], "ranking miss")
        self.assertEqual(saved["results"][1]["distinctive_terms"], ["cents"])


class WordingCaseTests(TestCase):
    def test_cases_name_distinct_items_with_valid_page_ranges(self):
        items = [case[0] for case in WORDING_CASES]
        self.assertEqual(len(items), len(set(items)))
        ranges = sorted((first, last) for _, first, last, *_ in WORDING_CASES)
        for (first, last), following in zip(
            ranges, [*ranges[1:], (671, 671)], strict=True
        ):
            self.assertTrue(1 <= first <= last < following[0] <= 671)

    def test_reader_wording_avoids_the_book_wording(self):
        for item, _, _, book, reader in WORDING_CASES:
            with self.subTest(item=item):
                self.assertNotEqual(book, reader)
