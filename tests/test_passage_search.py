from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from backend import library as library_module
from backend.library import (
    Library,
    book_passage_table,
    book_query,
    page_passages,
    passage_table_name,
)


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
            # Short prose blocks merge into one passage so search results
            # carry enough context for an answer.
            self.assertIn("bisect_left", expected[0]["excerpt"])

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

    def test_running_heads_and_page_numbers_are_not_passages(self):
        for page in (
            "218 Chapter 7   Classes and Interfaces\n\nDataclasses reduce boilerplate.",
            "Item 56: Prefer dataclasses     259\n\nDataclasses reduce boilerplate.\n\n42",
        ):
            self.assertEqual(page_passages(page), ["Dataclasses reduce boilerplate."])

    def test_decorated_code_joins_its_import(self):
        page = (
            "from dataclasses import dataclass\n\n@dataclass\nclass Point:\n    x: int"
        )
        self.assertEqual(len(page_passages(page)), 1)

    def test_short_hit_includes_neighbouring_context_but_anchors_the_hit(self):
        with TemporaryDirectory() as directory:
            library = Library(Path(directory))
            lead = "To use the dataclass decorator, annotate each field. " * 6
            code = "from dataclasses import dataclass"
            follow = "The generated class compares fields in order. " * 6
            with library.connect() as db, db:
                db.execute(
                    "INSERT INTO passages VALUES ('first', 5, 'Item 51', ?)",
                    (f"{lead}\n\n{code}\n\nx = 1\n\n{follow}",),
                )
            [hit] = library.search("first", "from dataclasses import dataclass")
            self.assertIn(lead.strip(), hit["excerpt"])
            self.assertIn(code, hit["excerpt"])
            self.assertEqual(hit["anchors"], [f"{code}\n\nx = 1"])

    def test_old_passage_tables_are_replaced(self):
        with TemporaryDirectory() as directory:
            library = Library(Path(directory))
            old = passage_table_name("first", 1)
            with library.connect() as db, db:
                db.execute(f"CREATE VIRTUAL TABLE {old} USING fts5(body)")
                db.execute(
                    "INSERT INTO passages VALUES ('first', 1, '', 'Bisect helps.')"
                )
            self.assertEqual(library.search("first", "bisect")[0]["page"], 1)
            with library.connect() as db:
                exists = "SELECT 1 FROM sqlite_schema WHERE name = ?"
                self.assertIsNone(db.execute(exists, (old,)).fetchone())


class AccidentalPhraseTests(TestCase):
    QUESTION = "Removing items from the front of a long list is slow."

    def library_with(self, pages: list[str]) -> tuple[Library, str]:
        library = Library(Path(self.enterContext(TemporaryDirectory())))
        book_id = "8" * 64
        with library.connect() as db, db:
            db.execute(
                "INSERT INTO books (id, title, pages) VALUES (?, 'Synthetic', ?)",
                (book_id, len(pages)),
            )
            db.executemany(
                "INSERT INTO passages VALUES (?, ?, '', ?)",
                [(book_id, page, body) for page, body in enumerate(pages, start=1)],
            )
        return library, book_id

    def test_a_word_pair_the_book_uses_once_does_not_outrank_the_answer(self):
        library, book_id = self.library_with(
            [
                # "long list" appears once, next to nothing the question asks.
                "Build a long list.",
                "Use a deque when removing items from the front of a queue.",
                *["A list holds items in order."] * 6,
            ]
        )
        # Keeping every pair, as before, ranks the accidental match first.
        with patch.object(library_module, "MIN_PHRASE_PASSAGES", 1):
            self.assertEqual(library.ranked_pages(book_id, self.QUESTION)[0], 1)
        self.assertEqual(library.ranked_pages(book_id, self.QUESTION)[0], 2)
        self.assertEqual(
            [hit["page"] for hit in library.search(book_id, self.QUESTION)][:2],
            [2, 1],
        )

    def test_word_pairs_the_book_repeats_stay_in_the_query(self):
        library, book_id = self.library_with(
            [
                "Removing items from a list shifts the rest.",
                "Removing items from the front is slow.",
                "Build a long list.",
            ]
        )
        with library.connect() as db:
            table = book_passage_table(db, book_id)
            assert table is not None
            query = book_query(db, table, self.QUESTION)
        # Single words stay; of the two pairs only the repeated one is kept.
        self.assertEqual(
            query,
            '"removing" OR "items" OR "front" OR "long" OR "list" OR "slow" '
            'OR "removing items"',
        )

    def test_repeated_section_titles_do_not_make_a_pair_frequent(self):
        library, book_id = self.library_with(
            ["Build a long list.", "Each entry contains a name."]
        )
        with library.connect() as db, db:
            db.execute(
                "UPDATE passages SET section = 'Long List' WHERE book_id = ?",
                (book_id,),
            )
        with library.connect() as db:
            table = book_passage_table(db, book_id)
            assert table is not None
            query = book_query(db, table, "long list")
        self.assertEqual(query, '"long" OR "list"')
