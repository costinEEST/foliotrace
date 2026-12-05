from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from backend.library import Library, page_passages


class PassageSearchTests(TestCase):
    def test_spoken_book_overview_uses_preface_instead_of_greeting_matches(self):
        with TemporaryDirectory() as directory:
            library = Library(Path(directory))
            with library.connect() as db, db:
                db.executemany(
                    "INSERT INTO passages VALUES (?, ?, ?, ?)",
                    [
                        (
                            "first",
                            3,
                            "Preface",
                            "This guide teaches practical Python techniques for building readable, "
                            "maintainable applications and tests.",
                        ),
                        ("first", 15, "Example", 'trace_dict = {"hi": 1}'),
                    ],
                )
            hits = library.search(
                "first", "Hi, what is this book about?", full_text=True
            )
            self.assertEqual(
                [(hit["page"], hit["section"]) for hit in hits], [(3, "Preface")]
            )

    def test_code_and_traceback_stay_together(self):
        page = (
            "The example compares iterators of different lengths.\n\n"
            "for value in zip(left, right, strict=True):\n"
            "    print(value)\n\n"
            ">>>\nTraceback ...\nValueError: length mismatch"
        )
        prose, example = page_passages(page)
        self.assertIn("different lengths", prose)
        self.assertIn("strict=True", example)
        self.assertIn("ValueError", example)

    def test_existing_pages_index_on_search_and_ranking_is_book_local(self):
        with TemporaryDirectory() as directory:
            library = Library(Path(directory))
            with library.connect() as db, db:
                db.executemany(
                    "INSERT INTO passages VALUES (?, ?, ?, ?)",
                    [
                        (
                            "first",
                            3,
                            "Search",
                            "A different way to search a collection.",
                        ),
                        (
                            "first",
                            7,
                            "Bisect",
                            "Other text on this page.\n\n"
                            "Use bisect_left to insert a value into a sorted sequence.",
                        ),
                    ],
                )

            query = "bisect_left sorted insertion"
            expected = library.search("first", query)
            self.assertEqual(expected[0]["page"], 7)
            self.assertEqual(expected[0]["section"], "Bisect")
            self.assertNotIn("Other text", expected[0]["excerpt"])

            with library.connect() as db, db:
                db.executemany(
                    "INSERT INTO passages VALUES (?, ?, ?, ?)",
                    [
                        ("second", page, "Other book", "bisect_left sorted insertion")
                        for page in range(1, 21)
                    ],
                )
            self.assertEqual(library.search("second", query)[0]["page"], 1)
            self.assertEqual(library.search("first", query), expected)
