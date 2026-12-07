import asyncio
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


class ReadingPositionTests(TestCase):
    def setUp(self):
        directory = self.enterContext(TemporaryDirectory())
        self.library = Library(Path(directory))
        self.book_id = "b" * 64
        self.other_id = "c" * 64
        with self.library.connect() as db, db:
            db.execute(
                "INSERT INTO books (id, title, pages) VALUES (?, 'Reading book', 40)",
                (self.book_id,),
            )
            db.execute(
                "INSERT INTO books (id, title, pages) VALUES (?, 'Another book', 9)",
                (self.other_id,),
            )
        self.enterContext(patch("backend.main.library", self.library))

    def test_new_books_have_no_reading_position(self):
        self.assertIsNone(self.library.book(self.book_id)["last_page"])
        self.assertEqual(
            {book["id"]: book["last_page"] for book in self.library.books()},
            {self.book_id: None, self.other_id: None},
        )

    def test_position_is_saved_per_book_and_replaced(self):
        url = f"/api/books/{self.book_id}/position"
        self.assertEqual(request("PUT", url, json={"page": 12}).json(), {"page": 12})
        self.assertEqual(request("PUT", url, json={"page": 30}).status_code, 200)

        self.assertEqual(
            request("GET", f"/api/books/{self.book_id}").json()["last_page"], 30
        )
        listed = {
            book["id"]: book["last_page"]
            for book in request("GET", "/api/books").json()
        }
        self.assertEqual(listed, {self.book_id: 30, self.other_id: None})

    def test_invalid_positions_are_refused(self):
        url = f"/api/books/{self.book_id}/position"
        for page in (0, -1, 41, "two", "5", True, 2.5):
            with self.subTest(page=page):
                self.assertEqual(
                    request("PUT", url, json={"page": page}).status_code, 422
                )
        self.assertIsNone(self.library.book(self.book_id)["last_page"])

    def test_unknown_books_are_not_found(self):
        response = request("PUT", f"/api/books/{'d' * 64}/position", json={"page": 1})
        self.assertEqual(response.status_code, 404)

    def test_other_websites_cannot_move_the_position(self):
        response = request(
            "PUT",
            f"/api/books/{self.book_id}/position",
            json={"page": 5},
            headers={"origin": "https://evil.example"},
        )
        self.assertEqual(response.status_code, 403)
        self.assertIsNone(self.library.book(self.book_id)["last_page"])
