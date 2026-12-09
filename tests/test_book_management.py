import asyncio
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

import httpx

from backend import library as library_module
from backend import main
from backend.library import (
    BOOK_TABLES,
    DELETED_SUFFIX,
    Library,
    passage_table_name,
)


def request(method: str, url: str, **kwargs) -> httpx.Response:
    async def send() -> httpx.Response:
        transport = httpx.ASGITransport(app=main.app)
        async with httpx.AsyncClient(
            transport=transport, base_url="http://127.0.0.1:8000"
        ) as client:
            return await client.request(method, url, **kwargs)

    return asyncio.run(send())


class BookManagementTests(TestCase):
    def setUp(self):
        self.directory = Path(self.enterContext(TemporaryDirectory()))
        self.library = Library(self.directory)
        self.book_id = "1" * 64
        self.other_id = "2" * 64
        for book_id, title in ((self.book_id, "Old title"), (self.other_id, "Kept")):
            self.add_book(book_id, title)
        self.enterContext(patch("backend.main.library", self.library))

    def add_book(self, book_id: str, title: str) -> None:
        with self.library.connect() as db, db:
            db.execute(
                "INSERT INTO books (id, title, pages) VALUES (?, ?, 2)",
                (book_id, title),
            )
            db.executemany(
                "INSERT INTO pages VALUES (?, ?, NULL)", [(book_id, 1), (book_id, 2)]
            )
            db.execute("INSERT INTO book_ocr VALUES (?, 'eng', 1)", (book_id,))
            db.execute("INSERT INTO ocr_pages VALUES (?, 1, '[]')", (book_id,))
            db.execute(
                "INSERT INTO question_history (book_id, question, page, engine, claims) "
                "VALUES (?, 'Why?', NULL, 'PDF', '[]')",
                (book_id,),
            )
            db.execute("INSERT INTO reading_positions VALUES (?, 2)", (book_id,))
            db.execute(
                "INSERT INTO highlights (book_id, page, quote, note) "
                "VALUES (?, 1, 'Decorators wrap functions.', 'Key idea')",
                (book_id,),
            )
            db.execute(
                "INSERT INTO passages VALUES (?, 1, 'Intro', 'Decorators wrap functions.')",
                (book_id,),
            )
        self.library.pdf_path(book_id).write_bytes(b"%PDF-1.7 " + book_id.encode())
        # Build the per-book search index, as the first search does.
        self.library.find(book_id, "decorators")

    def rows(self, book_id: str) -> dict[str, int]:
        with self.library.connect() as db:
            counts = {
                table: db.execute(
                    f"SELECT count(*) FROM {table} WHERE book_id = ?", (book_id,)
                ).fetchone()[0]
                for table in BOOK_TABLES
            }
            counts["books"] = db.execute(
                "SELECT count(*) FROM books WHERE id = ?", (book_id,)
            ).fetchone()[0]
            counts["index"] = db.execute(
                "SELECT count(*) FROM sqlite_schema WHERE name = ?",
                (passage_table_name(book_id),),
            ).fetchone()[0]
            return counts

    def assert_whole(self, book_id: str) -> None:
        self.assertTrue(all(self.rows(book_id).values()), self.rows(book_id))
        self.assertTrue(self.library.pdf_path(book_id).exists())

    def leftovers(self) -> list[Path]:
        return list(self.directory.glob(f"*{DELETED_SUFFIX}"))

    def test_rename_trims_and_persists_the_title(self):
        response = request(
            "PATCH", f"/api/books/{self.book_id}", json={"title": "  New title  "}
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["title"], "New title")
        titles = {book["id"]: book["title"] for book in self.library.books()}
        self.assertEqual(titles, {self.book_id: "New title", self.other_id: "Kept"})

    def test_rename_refuses_unusable_titles(self):
        url = f"/api/books/{self.book_id}"
        for title in ("", "   ", "x" * 201, "Two\nlines", "Tab\there", 5):
            with self.subTest(title=title):
                response = request("PATCH", url, json={"title": title})
                self.assertEqual(response.status_code, 422)
        self.assertEqual(self.library.book(self.book_id)["title"], "Old title")

    def test_rename_unknown_book_is_not_found(self):
        response = request("PATCH", f"/api/books/{'3' * 64}", json={"title": "New"})
        self.assertEqual(response.status_code, 404)

    def test_other_websites_cannot_rename_or_delete(self):
        headers = {"origin": "https://evil.example"}
        url = f"/api/books/{self.book_id}"
        self.assertEqual(
            request("PATCH", url, json={"title": "X"}, headers=headers).status_code, 403
        )
        self.assertEqual(request("DELETE", url, headers=headers).status_code, 403)
        self.assert_whole(self.book_id)

    def test_delete_removes_every_trace_and_keeps_other_books(self):
        response = request("DELETE", f"/api/books/{self.book_id}")
        self.assertEqual(response.json(), {"deleted": self.book_id})
        self.assertFalse(any(self.rows(self.book_id).values()), self.rows(self.book_id))
        self.assertFalse(self.library.pdf_path(self.book_id).exists())
        self.assertEqual(self.leftovers(), [])
        self.assert_whole(self.other_id)
        self.assertEqual(request("GET", f"/api/books/{self.book_id}").status_code, 404)

    def test_deleting_an_unknown_book_is_not_found(self):
        self.assertEqual(request("DELETE", f"/api/books/{'3' * 64}").status_code, 404)

    def test_a_pdf_in_use_leaves_the_book_untouched(self):
        original = Path.replace

        def locked(path: Path, target):
            if path == self.library.pdf_path(self.book_id):
                raise PermissionError("The file is open in another program.")
            return original(path, target)

        with (
            patch.object(Path, "replace", locked),
            self.assertLogs("backend.main", "WARNING"),
        ):
            response = request("DELETE", f"/api/books/{self.book_id}")
        self.assertEqual(response.status_code, 409)
        self.assertIn("another program", response.json()["detail"])
        self.assert_whole(self.book_id)

    def test_a_database_failure_puts_the_pdf_back(self):
        with (
            patch.object(library_module, "BOOK_TABLES", (*BOOK_TABLES, "missing")),
            self.assertLogs("backend.main", "WARNING"),
        ):
            response = request("DELETE", f"/api/books/{self.book_id}")
        self.assertEqual(response.status_code, 503)
        self.assert_whole(self.book_id)
        self.assertEqual(self.leftovers(), [])

    def test_a_leftover_pdf_is_removed_on_the_next_start(self):
        with (
            patch.object(Path, "unlink", side_effect=PermissionError("in use")),
            self.assertLogs("backend.library", "WARNING") as logs,
        ):
            response = request("DELETE", f"/api/books/{self.book_id}")
        self.assertIn("recovery will retry on restart", logs.output[0])
        self.assertEqual(response.status_code, 200)
        self.assertIsNone(self.library.book(self.book_id))
        self.assertEqual(len(self.leftovers()), 1)

        self.library.remove_deleted_files()
        self.assertEqual(self.leftovers(), [])
        self.assertFalse(self.library.pdf_path(self.book_id).exists())

    def test_startup_restores_a_pdf_whose_rollback_was_interrupted(self):
        pdf = self.library.pdf_path(self.book_id)
        pdf.replace(self.directory / f"{self.book_id}{DELETED_SUFFIX}")

        self.library.remove_deleted_files()
        self.assert_whole(self.book_id)
        self.assertEqual(self.leftovers(), [])

    def test_cleanup_ignores_files_that_do_not_name_a_book_id(self):
        unrelated = self.directory / "my-notes.pdf.deleted"
        unrelated.write_bytes(b"keep")
        self.library.remove_deleted_files()
        self.assertEqual(unrelated.read_bytes(), b"keep")

    def test_writes_after_deletion_do_not_recreate_book_data(self):
        self.library.delete_book(self.book_id)
        self.assertEqual(self.library.find(self.book_id, "decorators")["total"], 0)
        self.assertFalse(self.library.save_position(self.book_id, 2))
        self.assertIsNone(
            self.library.save_question(
                self.book_id,
                {
                    "question": "Why?",
                    "page": None,
                    "engine": "PDF",
                    "claims": [],
                },
            )
        )
        self.assertFalse(any(self.rows(self.book_id).values()))

    def test_a_deleted_pdf_can_be_imported_again_without_old_data(self):
        request("DELETE", f"/api/books/{self.book_id}")
        self.add_book(self.book_id, "Again")
        self.assert_whole(self.book_id)
        # Exactly the new rows: nothing from the first copy survived.
        self.assertEqual(
            self.rows(self.book_id),
            {
                "pages": 2,
                "book_ocr": 1,
                "ocr_pages": 1,
                "question_history": 1,
                "reading_positions": 1,
                "highlights": 1,
                "passages": 1,
                "books": 1,
                "index": 1,
            },
        )
