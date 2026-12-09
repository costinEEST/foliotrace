import asyncio
import sqlite3
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

import httpx

from backend import main
from backend.library import Library


def request(method: str, url: str, **kwargs) -> httpx.Response:
    async def send() -> httpx.Response:
        transport = httpx.ASGITransport(app=main.app)
        async with httpx.AsyncClient(
            transport=transport, base_url="http://127.0.0.1:8000"
        ) as client:
            return await client.request(method, url, **kwargs)

    return asyncio.run(send())


class HighlightTests(TestCase):
    def setUp(self):
        self.directory = Path(self.enterContext(TemporaryDirectory()))
        self.library = Library(self.directory)
        self.pdf_id = "d" * 64
        self.epub_id = "e" * 64
        with self.library.connect() as db, db:
            db.execute(
                "INSERT INTO books (id, title, pages) VALUES (?, 'A PDF', 12)",
                (self.pdf_id,),
            )
            db.execute(
                "INSERT INTO books (id, title, pages, format) "
                "VALUES (?, 'An EPUB', 30, 'epub')",
                (self.epub_id,),
            )
        self.enterContext(patch("backend.main.library", self.library))
        self.url = f"/api/books/{self.pdf_id}/highlights"

    def save(self, url: str | None = None, **fields) -> httpx.Response:
        body = {"page": 3, "quote": "Decorators wrap functions."} | fields
        return request("POST", url or self.url, json=body)

    def test_a_highlight_is_saved_with_its_context_and_listed_in_reading_order(self):
        later = self.save(page=7, quote="Later text").json()
        response = self.save(
            quote="  Decorators wrap functions.  ",
            prefix="In Python, ",
            suffix=" They return",
            note="  Compare with chapter 2.  ",
        )
        self.assertEqual(response.status_code, 201)
        saved = response.json()
        self.assertEqual(
            {key: saved[key] for key in ("page", "quote", "prefix", "suffix", "note")},
            {
                "page": 3,
                "quote": "Decorators wrap functions.",
                "prefix": "In Python, ",
                "suffix": " They return",
                "note": "Compare with chapter 2.",
            },
        )
        self.assertIsNone(saved["block"])
        self.assertTrue(saved["created"])
        listed = request("GET", self.url).json()
        self.assertEqual([entry["id"] for entry in listed], [saved["id"], later["id"]])
        self.assertEqual(listed[0], saved)

    def test_the_note_can_be_edited_and_cleared(self):
        saved = self.save(note="First thought").json()
        url = f"{self.url}/{saved['id']}"
        response = request("PATCH", url, json={"note": "Second thought"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), saved | {"note": "Second thought"})
        self.assertEqual(request("PATCH", url, json={"note": "   "}).json()["note"], "")
        self.assertEqual(request("GET", self.url).json()[0]["note"], "")
        self.assertEqual(
            request("PATCH", url, json={"note": "x" * 5001}).status_code, 422
        )

    def test_a_highlight_can_be_deleted_once(self):
        saved = self.save().json()
        kept = self.save(quote="Kept text").json()
        url = f"{self.url}/{saved['id']}"
        self.assertEqual(request("DELETE", url).json(), {"deleted": saved["id"]})
        self.assertEqual(request("DELETE", url).status_code, 404)
        self.assertEqual(request("GET", self.url).json(), [kept])

    def test_highlights_belong_to_their_book(self):
        saved = self.save().json()
        other = f"/api/books/{self.epub_id}/highlights/{saved['id']}"
        self.assertEqual(request("PATCH", other, json={"note": "x"}).status_code, 404)
        self.assertEqual(request("DELETE", other).status_code, 404)
        self.assertEqual(
            request("GET", f"/api/books/{self.epub_id}/highlights").json(), []
        )
        self.assertEqual(len(request("GET", self.url).json()), 1)

    def test_pages_outside_the_book_are_refused(self):
        response = self.save(page=13)
        self.assertEqual(response.status_code, 422)
        self.assertEqual(response.json()["detail"], "PDF page is outside this book.")
        response = self.save(f"/api/books/{self.epub_id}/highlights", page=31)
        self.assertEqual(
            response.json()["detail"], "EPUB location is outside this book."
        )
        for page in (0, -1, "3", 2.5, None):
            with self.subTest(page=page):
                self.assertEqual(self.save(page=page).status_code, 422)
        self.assertEqual(request("GET", self.url).json(), [])

    def test_unusable_quotes_and_context_are_refused(self):
        for fields in (
            {"quote": ""},
            {"quote": "   "},
            {"quote": "x" * 2001},
            {"prefix": "x" * 201},
            {"suffix": "x" * 201},
            {"note": "x" * 5001},
            {"block": -1},
        ):
            with self.subTest(fields=fields):
                self.assertEqual(self.save(**fields).status_code, 422)

    def test_epubs_keep_the_block_and_pdfs_drop_it(self):
        epub = self.save(f"/api/books/{self.epub_id}/highlights", page=30, block=4)
        self.assertEqual(epub.json()["block"], 4)
        self.assertIsNone(self.save(block=4).json()["block"])

    def test_unknown_books_are_not_found(self):
        url = f"/api/books/{'f' * 64}/highlights"
        self.assertEqual(request("GET", url).status_code, 404)
        self.assertEqual(self.save(url).status_code, 404)
        self.assertEqual(request("DELETE", f"{url}/1").status_code, 404)

    def test_other_websites_cannot_change_highlights(self):
        headers = {"origin": "https://evil.example"}
        body = {"page": 3, "quote": "Decorators wrap functions."}
        self.assertEqual(
            request("POST", self.url, json=body, headers=headers).status_code, 403
        )
        saved = self.save().json()
        url = f"{self.url}/{saved['id']}"
        self.assertEqual(
            request("PATCH", url, json={"note": "x"}, headers=headers).status_code, 403
        )
        self.assertEqual(request("DELETE", url, headers=headers).status_code, 403)
        self.assertEqual(request("GET", self.url).json(), [saved])

    def test_highlights_are_removed_with_their_book(self):
        self.library.pdf_path(self.pdf_id).write_bytes(b"%PDF-1.7")
        self.save()
        epub = self.save(f"/api/books/{self.epub_id}/highlights").json()
        self.assertEqual(
            request("DELETE", f"/api/books/{self.pdf_id}").status_code, 200
        )
        with self.library.connect() as db:
            rows = db.execute("SELECT book_id FROM highlights").fetchall()
        self.assertEqual([row["book_id"] for row in rows], [self.epub_id])
        self.assertIsNone(
            self.library.save_highlight(self.pdf_id, {"page": 1, "quote": "x"})
        )
        self.assertEqual(self.library.highlights(self.epub_id), [epub])


class HighlightUpgradeTests(TestCase):
    def test_an_older_library_gains_highlights_without_losing_data(self):
        directory = Path(self.enterContext(TemporaryDirectory()))
        book_id = "a" * 64
        # A library from before highlights and related passages existed.
        with sqlite3.connect(directory / "library.sqlite3") as db:
            db.executescript("""
                CREATE TABLE books (
                    id TEXT PRIMARY KEY, title TEXT NOT NULL, pages INTEGER NOT NULL
                );
                CREATE TABLE question_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT, book_id TEXT NOT NULL,
                    question TEXT NOT NULL, page INTEGER, engine TEXT NOT NULL,
                    claims TEXT NOT NULL
                );
                CREATE TABLE reading_positions (
                    book_id TEXT PRIMARY KEY, page INTEGER NOT NULL
                );
            """)
            db.execute("INSERT INTO books VALUES (?, 'Old', 5)", (book_id,))
            db.execute(
                "INSERT INTO question_history (book_id, question, engine, claims) "
                "VALUES (?, 'Why?', 'PDF', '[]')",
                (book_id,),
            )
            db.execute("INSERT INTO reading_positions VALUES (?, 4)", (book_id,))
        db.close()
        library = Library(directory)
        self.assertEqual(library.highlights(book_id), [])
        saved = library.save_highlight(book_id, {"page": 2, "quote": "Old text"})
        assert saved is not None
        self.assertEqual(
            {key: saved[key] for key in ("page", "quote", "prefix", "suffix", "note")},
            {"page": 2, "quote": "Old text", "prefix": "", "suffix": "", "note": ""},
        )
        self.assertEqual(library.books()[0]["last_page"], 4)
        self.assertEqual(library.question_history(book_id)[0]["question"], "Why?")
        # Opening it again finds everything in place.
        self.assertEqual(Library(directory).highlights(book_id), [saved])


class HighlightSearchTests(TestCase):
    def setUp(self):
        self.directory = Path(self.enterContext(TemporaryDirectory()))
        self.library = Library(self.directory)
        self.pdf_id = "1" * 64
        self.epub_id = "2" * 64
        with self.library.connect() as db, db:
            db.execute(
                "INSERT INTO books (id, title, pages) VALUES (?, 'Zebra PDF', 9)",
                (self.pdf_id,),
            )
            db.executemany(
                "INSERT INTO pages VALUES (?, ?, ?)",
                [(self.pdf_id, page, str(page - 2)) for page in range(1, 10)],
            )
            db.execute(
                "INSERT INTO books (id, title, pages, format) "
                "VALUES (?, 'Alpha EPUB', 5, 'epub')",
                (self.epub_id,),
            )
        self.enterContext(patch("backend.main.library", self.library))
        self.pdf_quote = self.library.save_highlight(
            self.pdf_id,
            {"page": 4, "quote": "Closures keep their scope alive.", "note": ""},
        )
        self.pdf_note = self.library.save_highlight(
            self.pdf_id,
            {"page": 2, "quote": "A plain sentence.", "note": "Remember CLOSURES here"},
        )
        self.epub_both = self.library.save_highlight(
            self.epub_id,
            {
                "page": 3,
                "quote": "“Closures” in Python",
                "note": "About closures too",
                "block": 2,
            },
        )
        self.library.save_highlight(
            self.epub_id, {"page": 1, "quote": "Unrelated text.", "note": "Nothing"}
        )

    def search(self, query: str) -> dict:
        response = request("GET", "/api/highlights", params={"q": query})
        self.assertEqual(response.status_code, 200)
        return response.json()

    def test_quotes_and_notes_match_across_books_in_title_then_reading_order(self):
        found = self.search("closures")
        self.assertEqual(found["total"], 3)
        assert self.pdf_quote and self.pdf_note and self.epub_both
        self.assertEqual(
            [(hit["id"], hit["matched"]) for hit in found["results"]],
            [
                (self.epub_both["id"], ["quote", "note"]),
                (self.pdf_note["id"], ["note"]),
                (self.pdf_quote["id"], ["quote"]),
            ],
        )
        epub, note_only, quote_only = found["results"]
        self.assertEqual(
            {key: epub[key] for key in ("book_id", "title", "format", "page", "block")},
            {
                "book_id": self.epub_id,
                "title": "Alpha EPUB",
                "format": "epub",
                "page": 3,
                "block": 2,
            },
        )
        self.assertIsNone(epub["label"])
        # Enough to place the quote again when it repeats on its page.
        self.assertEqual((epub["prefix"], epub["suffix"]), ("", ""))
        self.assertEqual(
            (note_only["label"], note_only["quote"]), ("0", "A plain sentence.")
        )
        self.assertEqual((quote_only["format"], quote_only["note"]), ("pdf", ""))

    def test_a_query_matches_only_where_it_occurs(self):
        quote_only = self.search("keep their scope")["results"]
        self.assertEqual([hit["matched"] for hit in quote_only], [["quote"]])
        note_only = self.search("remember")["results"]
        self.assertEqual([hit["matched"] for hit in note_only], [["note"]])
        self.assertEqual(self.search("not anywhere"), {"results": [], "total": 0})

    def test_case_spacing_quotes_and_width_are_ignored(self):
        self.assertEqual(self.search("  KEEP   their\nSCOPE ")["total"], 1)
        self.assertEqual(self.search('"closures" in')["total"], 1)
        self.assertEqual(
            self.search("".join(chr(ord(c) + 0xFEE0) for c in "closures"))["total"], 3
        )
        self.assertEqual(self.search("   ")["total"], 0)

    def test_renamed_books_show_their_new_title(self):
        self.library.rename_book(self.pdf_id, "Renamed")
        titles = {hit["title"] for hit in self.search("closures")["results"]}
        self.assertEqual(titles, {"Alpha EPUB", "Renamed"})

    def test_deleted_books_leave_no_results(self):
        self.library.delete_book(self.epub_id)
        found = self.search("closures")
        self.assertEqual(found["total"], 2)
        self.assertEqual({hit["book_id"] for hit in found["results"]}, {self.pdf_id})

    def test_results_are_capped_but_counted(self):
        for number in range(5):
            self.library.save_highlight(
                self.pdf_id, {"page": 5, "quote": f"Closures again {number}"}
            )
        with patch("backend.main.HIGHLIGHT_SEARCH_LIMIT", 4):
            found = self.search("closures")
        self.assertEqual((len(found["results"]), found["total"]), (4, 8))

    def test_unusable_queries_are_refused(self):
        self.assertEqual(request("GET", "/api/highlights").status_code, 422)
        for query in ("", "x" * 201):
            with self.subTest(query=query):
                response = request("GET", "/api/highlights", params={"q": query})
                self.assertEqual(response.status_code, 422)
