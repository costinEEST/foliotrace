import asyncio
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

import httpx

from backend import library as library_module
from backend import main
from backend.library import MATCH_END, MATCH_START, Library, find_query


def request(method: str, url: str, **kwargs) -> httpx.Response:
    async def send() -> httpx.Response:
        transport = httpx.ASGITransport(app=main.app)
        async with httpx.AsyncClient(
            transport=transport, base_url="http://127.0.0.1:8000"
        ) as client:
            return await client.request(method, url, **kwargs)

    return asyncio.run(send())


def marked(snippet: str) -> list[str]:
    return [part.split(MATCH_END)[0] for part in snippet.split(MATCH_START)[1:]]


class FindQueryTests(TestCase):
    def test_words_become_one_phrase_with_an_unfinished_last_word(self):
        self.assertEqual(
            find_query("List Compre"),
            'body : ("list compre" OR "list compre" *)',
        )

    def test_query_syntax_cannot_reach_fts(self):
        self.assertEqual(
            find_query('" OR body:* NEAR(x'),
            'body : ("or body near x" OR "or body near x" *)',
        )
        self.assertEqual(find_query("  … ?! "), "")

    def test_long_phrases_keep_every_word(self):
        phrase = "a " * 16 + "target"
        self.assertIn(f'"{phrase}"', find_query(phrase))

    def test_unicode_letters_are_preserved_for_the_index_tokenizer(self):
        self.assertIn('"straße"', find_query("Straße"))


class FindTests(TestCase):
    def setUp(self):
        directory = self.enterContext(TemporaryDirectory())
        self.library = Library(Path(directory))
        self.book_id = "e" * 64
        self.other_id = "f" * 64
        pages = [
            (self.book_id, 1, "Basics", "A decorator wraps a function."),
            (
                self.book_id,
                2,
                "Decorators",
                "Class decorators also exist.\n\nNothing here.",
            ),
            (self.book_id, 3, "Data", "Use a list comprehension to build lists."),
            (self.other_id, 1, "Elsewhere", "Another decorator in another book."),
        ]
        with self.library.connect() as db, db:
            db.execute(
                "INSERT INTO books (id, title, pages) VALUES (?, 'Find book', 3)",
                (self.book_id,),
            )
            db.execute(
                "INSERT INTO books (id, title, pages) VALUES (?, 'Other book', 1)",
                (self.other_id,),
            )
            db.executemany("INSERT INTO passages VALUES (?, ?, ?, ?)", pages)
        self.enterContext(patch("backend.main.library", self.library))

    def test_matches_are_listed_in_reading_order_with_marked_words(self):
        found = self.library.find(self.book_id, "decorator")
        self.assertEqual(found["total"], 2)
        self.assertEqual([hit["page"] for hit in found["results"]], [1, 2])
        self.assertEqual(found["results"][1]["section"], "Decorators")
        self.assertIn("Class decorators also exist.", found["results"][1]["passage"])
        self.assertEqual(
            [marked(hit["snippet"]) for hit in found["results"]],
            [["decorator"], ["decorators"]],
        )

    def test_section_titles_alone_do_not_match(self):
        self.assertEqual(self.library.find(self.book_id, "basics")["total"], 0)

    def test_phrases_and_prefixes_match(self):
        found = self.library.find(self.book_id, "list compre")
        self.assertEqual([hit["page"] for hit in found["results"]], [3])
        self.assertEqual(marked(found["results"][0]["snippet"]), ["list comprehension"])
        self.assertEqual(
            self.library.find(self.book_id, "comprehension list")["total"], 0
        )

    def test_results_are_capped_but_counted(self):
        with patch.object(library_module, "FIND_LIMIT", 1):
            found = self.library.find(self.book_id, "decorator")
        self.assertEqual(found["total"], 2)
        self.assertEqual(len(found["results"]), 1)

    def test_endpoint_searches_only_the_requested_book(self):
        response = request(
            "GET", f"/api/books/{self.other_id}/find", params={"q": "decorator"}
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual([hit["page"] for hit in response.json()["results"]], [1])
        self.assertEqual(response.json()["total"], 1)

    def test_endpoint_validates_the_query_and_book(self):
        url = f"/api/books/{self.book_id}/find"
        self.assertEqual(request("GET", url).status_code, 422)
        self.assertEqual(request("GET", url, params={"q": ""}).status_code, 422)
        self.assertEqual(request("GET", url, params={"q": "x" * 201}).status_code, 422)
        self.assertEqual(
            request("GET", url, params={"q": "?!"}).json(), {"total": 0, "results": []}
        )
        missing = request(
            "GET", f"/api/books/{'0' * 64}/find", params={"q": "decorator"}
        )
        self.assertEqual(missing.status_code, 404)
