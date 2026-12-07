import asyncio
import threading
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

import httpx
from pypdf import PdfWriter

from backend import main
from backend.library import Library
from backend.ocr import OcrPage
from backend.semantic_index import (
    BATCH_SIZE,
    OllamaEmbeddings,
    SemanticIndexer,
)

PAGES = 30  # one passage per page: three full batches and a partial one


class Crash(BaseException):
    """Stands in for the app being killed in the middle of a batch."""


class FakeEmbeddings:
    def __init__(self, digest: str = "sha256:one", on_call=None) -> None:
        self.model_digest = digest
        self.on_call = on_call
        self.calls: list[list[str]] = []

    def digest(self) -> str:
        return self.model_digest

    def embed(self, texts: list[str]) -> list[list[float]]:
        self.calls.append(texts)
        if self.on_call:
            self.on_call(len(self.calls))
        return [[1.0, float(len(text)), 0.5] for text in texts]

    def embedded(self) -> list[str]:
        return [text for call in self.calls for text in call]


def request(method: str, url: str, **kwargs) -> httpx.Response:
    async def send() -> httpx.Response:
        transport = httpx.ASGITransport(app=main.app)
        async with httpx.AsyncClient(
            transport=transport, base_url="http://127.0.0.1:8000"
        ) as client:
            return await client.request(method, url, **kwargs)

    return asyncio.run(send())


class SemanticFixture(TestCase):
    def setUp(self):
        self.directory = Path(self.enterContext(TemporaryDirectory()))
        self.library = Library(self.directory)
        self.book_id = "3" * 64
        self.add_book(self.book_id)

    def add_book(self, book_id: str) -> None:
        with self.library.connect() as db, db:
            db.execute(
                "INSERT INTO books (id, title, pages) VALUES (?, 'Synthetic', ?)",
                (book_id, PAGES),
            )
            db.executemany(
                "INSERT INTO passages VALUES (?, ?, 'Chapter', ?)",
                [(book_id, page, f"Passage on page {page}.") for page in range(1, 31)],
            )

    def indexer(self, embeddings, model: str = "fake:1") -> SemanticIndexer:
        indexer = SemanticIndexer(self.library, embeddings, model)
        indexer.set_enabled(True)
        return indexer

    def status(self) -> dict:
        status = SemanticIndexer(self.library, None, "unused").status(self.book_id)
        assert status is not None
        return status

    def vector_rows(self, book_id: str | None = None) -> int:
        with self.library.connect() as db:
            return db.execute(
                "SELECT count(*) FROM semantic_vectors WHERE book_id = ?",
                (book_id or self.book_id,),
            ).fetchone()[0]


class SemanticIndexTests(SemanticFixture):
    def test_a_build_saves_every_passage_in_batches(self):
        embeddings = FakeEmbeddings()
        indexer = self.indexer(embeddings)
        self.assertEqual(indexer.build(self.book_id)["status"], "queued")
        self.assertTrue(indexer.work_once())
        self.assertFalse(indexer.work_once())
        self.assertEqual(
            [len(call) for call in embeddings.calls], [BATCH_SIZE] * 3 + [PAGES % 8]
        )
        self.assertEqual(
            self.status() | {"working": False},
            {
                "status": "complete",
                "indexed": PAGES,
                "total": PAGES,
                "model": "fake:1",
                "error": None,
                "working": False,
            },
        )
        self.assertEqual(self.vector_rows(), PAGES)
        self.assertEqual(embeddings.calls[0][0], "Chapter\nPassage on page 1.")

    def test_an_interrupted_build_resumes_after_the_last_saved_batch(self):
        def crash_on_third_batch(call: int) -> None:
            if call == 3:
                raise Crash

        first = self.indexer(FakeEmbeddings(on_call=crash_on_third_batch))
        first.build(self.book_id)
        with self.assertRaises(Crash):
            first.work_once()
        self.assertEqual(self.status()["status"], "running")
        self.assertEqual(self.status()["indexed"], 2 * BATCH_SIZE)

        # A new process: nothing is running any more.
        embeddings = FakeEmbeddings()
        restarted = self.indexer(embeddings)
        restarted.recover()
        self.assertEqual(self.status()["status"], "queued")
        self.assertTrue(restarted.work_once())
        self.assertEqual(
            embeddings.embedded(),
            [f"Chapter\nPassage on page {page}." for page in range(17, 31)],
        )
        self.assertEqual(self.status()["status"], "complete")
        self.assertEqual(self.vector_rows(), PAGES)

    def test_an_unchanged_index_is_not_embedded_again(self):
        self.indexer(FakeEmbeddings()).build(self.book_id)
        self.indexer(FakeEmbeddings()).work_once()
        embeddings = FakeEmbeddings()
        indexer = self.indexer(embeddings)
        indexer.build(self.book_id)
        indexer.work_once()
        self.assertEqual(embeddings.calls, [])
        self.assertEqual(self.status()["status"], "complete")

    def test_a_new_model_digest_or_tag_rebuilds_from_the_start(self):
        indexer = self.indexer(FakeEmbeddings())
        indexer.build(self.book_id)
        indexer.work_once()
        for embeddings, model in (
            (FakeEmbeddings(digest="sha256:two"), "fake:1"),
            (FakeEmbeddings(digest="sha256:two"), "fake:2"),
        ):
            with self.subTest(model=model):
                rebuilt = self.indexer(embeddings, model)
                rebuilt.build(self.book_id)
                rebuilt.work_once()
                self.assertEqual(len(embeddings.embedded()), PAGES)
                self.assertEqual(self.status()["model"], model)
                self.assertEqual(self.vector_rows(), PAGES)

    def test_changed_passage_text_discards_a_partial_build(self):
        def pause_after_second_batch(call: int) -> None:
            if call == 2:
                indexer.pause(self.book_id)

        indexer = self.indexer(FakeEmbeddings(on_call=pause_after_second_batch))
        indexer.build(self.book_id)
        indexer.work_once()
        self.assertEqual(self.status()["indexed"], 2 * BATCH_SIZE)
        with self.library.connect() as db, db:
            table = db.execute(
                "SELECT name FROM sqlite_schema WHERE name LIKE 'book_passages_v%'"
            ).fetchone()[0]
            db.execute(f"UPDATE {table} SET body = 'Corrected text.' WHERE page = 1")
        embeddings = FakeEmbeddings()
        resumed = self.indexer(embeddings)
        resumed.build(self.book_id)
        resumed.work_once()
        self.assertEqual(len(embeddings.embedded()), PAGES)
        self.assertEqual(embeddings.calls[0][0], "Chapter\nCorrected text.")

    def test_reimport_replaces_the_running_job_when_ocr_text_changes(self):
        source = BytesIO()
        writer = PdfWriter()
        writer.add_blank_page(width=400, height=600)
        writer.write(source)
        pdf = source.getvalue()
        with (
            patch("backend.library.which", return_value="/bin/tesseract"),
            patch("backend.library.PdfOcr") as ocr,
            patch.dict("os.environ", {"FOLIOTRACE_OCR_LANGUAGE": "eng"}),
        ):
            ocr.return_value.read_page.return_value = OcrPage(
                "Original OCR passage.", []
            )
            book_id = self.library.import_pdf(BytesIO(pdf), "book.pdf")["id"]

            def reimport(_call: int) -> None:
                ocr.return_value.read_page.return_value = OcrPage(
                    "Refreshed OCR passage.", []
                )
                with patch.dict("os.environ", {"FOLIOTRACE_OCR_LANGUAGE": "deu"}):
                    self.library.import_pdf(BytesIO(pdf), "book.pdf")

            embeddings = FakeEmbeddings(on_call=reimport)
            indexer = self.indexer(embeddings)
            indexer.build(book_id)
            indexer.work_once()
            self.assertEqual(indexer.status(book_id)["status"], "queued")
            self.assertEqual(self.vector_rows(book_id), 0)
            embeddings.on_call = None
            indexer.work_once()
            self.assertEqual(
                embeddings.embedded(),
                ["Original OCR passage.", "Refreshed OCR passage."],
            )
            self.assertEqual(self.vector_rows(book_id), 1)

    def test_retag_during_an_embedding_request_rejects_that_batch(self):
        def retag(call: int) -> None:
            if call == 2:
                embeddings.model_digest = "sha256:replaced"

        embeddings = FakeEmbeddings(on_call=retag)
        indexer = self.indexer(embeddings)
        indexer.build(self.book_id)
        indexer.work_once()
        self.assertEqual(
            (self.status()["status"], self.vector_rows()), ("failed", BATCH_SIZE)
        )
        self.assertIn("model changed", self.status()["error"])
        embeddings.calls.clear()
        embeddings.on_call = None
        indexer.build(self.book_id)
        indexer.work_once()
        self.assertEqual(self.vector_rows(), PAGES)
        self.assertEqual(len(embeddings.embedded()), PAGES)

    def test_shutdown_discards_the_in_flight_batch(self):
        def shutdown(call: int) -> None:
            if call == 2:
                indexer.stop()

        indexer = self.indexer(FakeEmbeddings(on_call=shutdown))
        indexer.build(self.book_id)
        indexer.work_once()
        self.assertEqual(self.vector_rows(), BATCH_SIZE)
        self.assertEqual(self.status()["status"], "running")

    def test_pause_keeps_the_finished_batch_and_resume_continues(self):
        def pause_during_second_batch(call: int) -> None:
            if call == 2:
                indexer.pause(self.book_id)

        indexer = self.indexer(FakeEmbeddings(on_call=pause_during_second_batch))
        indexer.build(self.book_id)
        self.assertTrue(indexer.work_once())
        self.assertEqual(
            (self.status()["status"], self.status()["indexed"]),
            ("paused", 2 * BATCH_SIZE),
        )
        self.assertFalse(indexer.work_once())  # a paused job is not picked up

        embeddings = FakeEmbeddings()
        resumed = self.indexer(embeddings)
        self.assertEqual(resumed.build(self.book_id)["status"], "queued")
        resumed.work_once()
        self.assertEqual(len(embeddings.embedded()), PAGES - 2 * BATCH_SIZE)
        self.assertEqual(self.status()["status"], "complete")

    def test_building_twice_keeps_one_job_and_its_progress(self):
        def queue_again(call: int) -> None:
            if call == 2:
                self.assertEqual(indexer.build(self.book_id)["status"], "running")

        indexer = self.indexer(FakeEmbeddings(on_call=queue_again))
        indexer.build(self.book_id)
        indexer.build(self.book_id)
        indexer.work_once()
        with self.library.connect() as db:
            self.assertEqual(
                db.execute("SELECT count(*) FROM semantic_jobs").fetchone()[0], 1
            )
        self.assertEqual(self.vector_rows(), PAGES)

    def test_deleting_the_book_during_a_build_leaves_nothing_behind(self):
        def delete_during_second_batch(call: int) -> None:
            if call == 2:
                self.assertTrue(self.library.delete_book(self.book_id))

        embeddings = FakeEmbeddings(on_call=delete_during_second_batch)
        indexer = self.indexer(embeddings)
        indexer.build(self.book_id)
        self.assertTrue(indexer.work_once())
        self.assertEqual(len(embeddings.calls), 2)  # stopped after the deletion
        with self.library.connect() as db:
            for table in ("semantic_jobs", "semantic_vectors", "books"):
                self.assertEqual(
                    db.execute(
                        f"SELECT count(*) FROM {table} WHERE "
                        f"{'id' if table == 'books' else 'book_id'} = ?",
                        (self.book_id,),
                    ).fetchone()[0],
                    0,
                    table,
                )
        self.assertIsNone(indexer.build(self.book_id))

    def test_a_reimported_book_does_not_receive_the_old_jobs_batch(self):
        def delete_and_reimport(call: int) -> None:
            if call == 2:
                self.library.delete_book(self.book_id)
                self.add_book(self.book_id)
                indexer.build(self.book_id)

        indexer = self.indexer(FakeEmbeddings(on_call=delete_and_reimport))
        indexer.build(self.book_id)
        indexer.work_once()
        # The new job starts from nothing, not from the old job's batches.
        self.assertEqual(
            (self.status()["status"], self.status()["indexed"]), ("queued", 0)
        )
        self.assertEqual(self.vector_rows(), 0)

    def test_switching_indexing_off_requeues_the_job_after_its_batch(self):
        def switch_off(call: int) -> None:
            if call == 1:
                indexer.set_enabled(False)

        indexer = self.indexer(FakeEmbeddings(on_call=switch_off))
        indexer.build(self.book_id)
        indexer.work_once()
        self.assertEqual(
            (self.status()["status"], self.status()["indexed"]), ("queued", BATCH_SIZE)
        )
        self.assertFalse(indexer.work_once())
        indexer.set_enabled(True)
        self.assertTrue(indexer.work_once())
        self.assertEqual(self.status()["status"], "complete")

    def test_batches_wait_while_an_answer_is_generated(self):
        embeddings = FakeEmbeddings()
        indexer = self.indexer(embeddings)
        indexer.build(self.book_id)
        with indexer.answering():
            worker = threading.Thread(target=indexer.work_once)
            worker.start()
            worker.join(timeout=1.5)
            self.assertTrue(worker.is_alive())
            self.assertEqual(embeddings.calls, [])
            self.assertTrue(indexer.status(self.book_id)["working"])
        worker.join(timeout=5)
        self.assertFalse(worker.is_alive())
        self.assertEqual(self.status()["status"], "complete")


def ollama(handler) -> OllamaEmbeddings:
    embeddings = OllamaEmbeddings("qwen3-embedding:0.6b")
    embeddings.client = httpx.Client(
        base_url="http://127.0.0.1:11434", transport=httpx.MockTransport(handler)
    )
    return embeddings


TAGS = {"models": [{"name": "qwen3-embedding:0.6b", "digest": "abc", "size": 1}]}


class OllamaFailureTests(SemanticFixture):
    def run_with(self, handler) -> dict:
        indexer = self.indexer(ollama(handler), "qwen3-embedding:0.6b")
        indexer.build(self.book_id)
        indexer.work_once()
        return self.status()

    def test_offline_ollama_fails_with_a_way_to_fix_it(self):
        def refuse(request: httpx.Request) -> httpx.Response:
            raise httpx.ConnectError("Connection refused", request=request)

        status = self.run_with(refuse)
        self.assertEqual(status["status"], "failed")
        self.assertIn("Ollama is not running", status["error"])
        self.assertIn("ollama serve", status["error"])

    def test_a_missing_model_names_the_pull_command(self):
        def no_models(request: httpx.Request) -> httpx.Response:
            return httpx.Response(200, json={"models": []})

        status = self.run_with(no_models)
        self.assertEqual(status["status"], "failed")
        self.assertIn("ollama pull qwen3-embedding:0.6b", status["error"])

    def test_ollama_stopping_mid_build_keeps_progress_for_a_resume(self):
        batches = 0

        def stop_after_two_batches(request: httpx.Request) -> httpx.Response:
            nonlocal batches
            if request.url.path == "/api/tags":
                return httpx.Response(200, json=TAGS)
            batches += 1
            if batches > 2:
                raise httpx.ConnectError("Connection refused", request=request)
            count = len(httpx.Response(200, content=request.content).json()["input"])
            return httpx.Response(200, json={"embeddings": [[1.0, 2.0, 0.5]] * count})

        status = self.run_with(stop_after_two_batches)
        self.assertEqual(
            (status["status"], status["indexed"]), ("failed", 2 * BATCH_SIZE)
        )
        self.assertIn("Ollama is not running", status["error"])

        embeddings = FakeEmbeddings(digest="abc")
        resumed = self.indexer(embeddings, "qwen3-embedding:0.6b")
        resumed.build(self.book_id)
        self.assertIsNone(self.status()["error"])
        resumed.work_once()
        self.assertEqual(len(embeddings.embedded()), PAGES - 2 * BATCH_SIZE)

    def test_a_model_removed_mid_build_is_reported_as_missing(self):
        def missing_on_embed(request: httpx.Request) -> httpx.Response:
            if request.url.path == "/api/tags":
                return httpx.Response(200, json=TAGS)
            return httpx.Response(404, json={"error": "model not found"})

        self.assertIn("ollama pull", self.run_with(missing_on_embed)["error"])


class SemanticIndexApiTests(TestCase):
    def setUp(self):
        self.directory = Path(self.enterContext(TemporaryDirectory()))
        self.library = Library(self.directory)
        self.book_id = "4" * 64
        with self.library.connect() as db, db:
            db.execute(
                "INSERT INTO books (id, title, pages) VALUES (?, 'Synthetic', 1)",
                (self.book_id,),
            )
            db.execute(
                "INSERT INTO passages VALUES (?, 1, '', 'Some text.')", (self.book_id,)
            )
        self.indexer = SemanticIndexer(self.library, FakeEmbeddings(), "fake:1")
        self.enterContext(patch("backend.main.library", self.library))
        self.enterContext(patch("backend.main.semantic", self.indexer))

    def test_indexing_is_off_until_switched_on(self):
        state = request("GET", "/api/semantic-index").json()
        self.assertEqual((state["enabled"], state["books"]), (False, {}))
        refused = request("POST", f"/api/books/{self.book_id}/semantic-index")
        self.assertEqual(refused.status_code, 409)
        self.assertIn("Settings", refused.json()["detail"])

        switched = request("PUT", "/api/semantic-index", json={"enabled": True})
        self.assertTrue(switched.json()["enabled"])
        queued = request("POST", f"/api/books/{self.book_id}/semantic-index").json()
        self.assertEqual((queued["status"], queued["total"]), ("queued", 1))
        paused = request("POST", f"/api/books/{self.book_id}/semantic-index/pause")
        self.assertEqual(paused.json()["status"], "paused")
        books = request("GET", "/api/semantic-index").json()["books"]
        self.assertEqual(books[self.book_id]["status"], "paused")

    def test_unknown_books_and_other_websites_are_refused(self):
        request("PUT", "/api/semantic-index", json={"enabled": True})
        missing = "5" * 64
        self.assertEqual(
            request("POST", f"/api/books/{missing}/semantic-index").status_code, 404
        )
        self.assertEqual(
            request("POST", f"/api/books/{missing}/semantic-index/pause").status_code,
            404,
        )
        other_site = request(
            "PUT",
            "/api/semantic-index",
            json={"enabled": False},
            headers={"Origin": "https://example.com"},
        )
        self.assertEqual(other_site.status_code, 403)
        self.assertTrue(self.indexer.enabled())
