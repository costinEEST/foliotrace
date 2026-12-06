"""Opt-in, resumable background embedding of each book's passages.

A prototype: vectors are built and stored, but answers still use BM25.

Jobs and vectors live in the library database next to the book they belong
to. Each batch of vectors is saved in one transaction together with the job's
progress, and only while the job row still exists. Deleting a book removes the
job row in its own transaction, so a batch that finishes afterwards is
discarded instead of recreating the book's data.

One worker thread runs one job at a time, and it waits between batches while
an answer is being generated, so reading, search and answers stay usable on a
CPU-only machine.
"""

import logging
import os
import threading
from collections.abc import Generator
from contextlib import contextmanager
from dataclasses import dataclass

import httpx

from backend.embeddings import (
    DEFAULT_MODEL,
    OLLAMA_URL,
    book_passages,
    index_fingerprint,
    installed_model,
    model_tag,
    passage_text,
    unit,
)
from backend.library import Library, book_passage_table

# Small batches keep a pause, a shutdown and an answer's wait short: on a
# CPU-only Intel Mac one passage takes about a second to embed.
BATCH_SIZE = 8
SETTING = "semantic_indexing"
STATUSES = ("queued", "running", "paused", "failed", "complete")
logger = logging.getLogger(__name__)


def embedding_model() -> str:
    return os.environ.get("FOLIOTRACE_EMBEDDING_MODEL", DEFAULT_MODEL)


class EmbeddingUnavailable(Exception):
    """Ollama can't embed right now. The message says how to fix it."""


class OllamaEmbeddings:
    """The embedding model as the indexer sees it: a digest and an embedder."""

    def __init__(self, model: str, url: str = OLLAMA_URL, timeout: float = 600):
        self.model = model
        self.client = httpx.Client(base_url=url, timeout=timeout, trust_env=False)

    def offline(self) -> EmbeddingUnavailable:
        return EmbeddingUnavailable(
            f"Ollama is not running at {self.client.base_url}. Open the Ollama app "
            "or run: ollama serve. Then resume indexing."
        )

    def missing(self) -> EmbeddingUnavailable:
        name = model_tag(self.model)
        return EmbeddingUnavailable(
            f"The embedding model {name} is not installed. Run: ollama pull {name}. "
            "Then resume indexing."
        )

    def digest(self) -> str:
        try:
            return installed_model(self.client, self.model)[0]
        except ValueError as error:
            raise self.missing() from error
        except (httpx.ConnectError, httpx.TimeoutException) as error:
            raise self.offline() from error
        except httpx.HTTPError as error:
            raise EmbeddingUnavailable(f"Ollama returned an error: {error}") from error

    def embed(self, texts: list[str]) -> list[list[float]]:
        try:
            response = self.client.post(
                "/api/embed",
                json={"model": self.model, "input": texts, "truncate": False},
            )
        except (httpx.ConnectError, httpx.TimeoutException) as error:
            raise self.offline() from error
        except httpx.HTTPError as error:
            raise EmbeddingUnavailable(f"Ollama returned an error: {error}") from error
        if response.status_code == 404:
            raise self.missing()
        if response.is_error:
            detail = response.text[:200]
            with_detail = f": {detail}" if detail else "."
            raise EmbeddingUnavailable(
                f"Ollama could not embed the passages (HTTP {response.status_code}){with_detail}"
            )
        try:
            vectors = response.json()["embeddings"]
        except (ValueError, KeyError, TypeError) as error:
            raise EmbeddingUnavailable(
                "Ollama returned an unreadable response."
            ) from error
        if not isinstance(vectors, list) or len(vectors) != len(texts):
            raise EmbeddingUnavailable("Ollama returned the wrong number of vectors.")
        return vectors


@dataclass
class Job:
    id: int
    book_id: str


class SemanticIndexer:
    def __init__(self, library: Library, embeddings, model: str) -> None:
        self.library = library
        self.embeddings = embeddings
        self.model = model
        self.wake = threading.Event()
        self.stopping = threading.Event()
        self.answers_idle = threading.Event()
        self.answers_idle.set()
        self.answers = 0
        self.lock = threading.Lock()
        self.thread: threading.Thread | None = None
        # The job the worker is embedding right now, if any.
        self.active: int | None = None

    # Settings and status -------------------------------------------------

    def enabled(self) -> bool:
        with self.library.connect() as db:
            row = db.execute(
                "SELECT value FROM app_settings WHERE key = ?", (SETTING,)
            ).fetchone()
        return row is not None and row[0] == "on"

    def set_enabled(self, enabled: bool) -> None:
        with self.library.connect() as db, db:
            db.execute(
                "INSERT OR REPLACE INTO app_settings VALUES (?, ?)",
                (SETTING, "on" if enabled else "off"),
            )
            if not enabled:
                db.execute(
                    "UPDATE semantic_jobs SET status = 'queued' WHERE status = 'running'"
                )
        self.wake.set()

    def statuses(self) -> dict[str, dict]:
        with self.library.connect() as db:
            rows = db.execute(
                "SELECT id, book_id, status, indexed, total, model, error "
                "FROM semantic_jobs"
            ).fetchall()
        return {
            row["book_id"]: {
                "status": row["status"],
                "indexed": row["indexed"],
                "total": row["total"],
                "model": row["model"],
                "error": row["error"],
                # A paused or failed job may still be finishing its last batch.
                "working": row["id"] == self.active,
            }
            for row in rows
        }

    def status(self, book_id: str) -> dict | None:
        return self.statuses().get(book_id)

    # Commands --------------------------------------------------------------

    def build(self, book_id: str) -> dict | None:
        """Queue a book, or resume its paused, failed or finished job.

        A queued or running job is left alone, so there is never more than
        one job per book. Returns None if the book doesn't exist.
        """
        with self.library.connect() as db:
            table = book_passage_table(db, book_id)
            total = (
                db.execute(f"SELECT count(*) FROM {table}").fetchone()[0]
                if table
                else 0
            )
            with db:
                db.execute("BEGIN IMMEDIATE")
                if not db.execute(
                    "SELECT 1 FROM books WHERE id = ?", (book_id,)
                ).fetchone():
                    return None
                db.execute(
                    "INSERT INTO semantic_jobs (book_id, status, total, model) "
                    "VALUES (?, 'queued', ?, ?) "
                    "ON CONFLICT (book_id) DO UPDATE SET status = 'queued', error = NULL "
                    "WHERE status IN ('paused', 'failed', 'complete')",
                    (book_id, total, self.model),
                )
        self.wake.set()
        return self.status(book_id)

    def pause(self, book_id: str) -> dict | None:
        with self.library.connect() as db, db:
            db.execute(
                "UPDATE semantic_jobs SET status = 'paused' "
                "WHERE book_id = ? AND status IN ('queued', 'running')",
                (book_id,),
            )
        return self.status(book_id)

    @contextmanager
    def answering(self) -> Generator[None]:
        """Hold back new batches while an answer is being generated."""
        with self.lock:
            self.answers += 1
            self.answers_idle.clear()
        try:
            yield
        finally:
            with self.lock:
                self.answers -= 1
                if not self.answers:
                    self.answers_idle.set()

    # Worker ----------------------------------------------------------------

    def recover(self) -> None:
        """Requeue jobs that were running when the app stopped."""
        with self.library.connect() as db, db:
            db.execute(
                "UPDATE semantic_jobs SET status = 'queued' WHERE status = 'running'"
            )

    def start(self) -> None:
        if self.thread is not None and self.thread.is_alive():
            return
        self.recover()
        self.stopping.clear()
        self.thread = threading.Thread(
            target=self.run, name="semantic-indexer", daemon=True
        )
        self.thread.start()

    def stop(self) -> None:
        # The batch in flight is dropped; the job resumes from the last saved
        # batch on the next start.
        self.stopping.set()
        self.wake.set()

    def run(self) -> None:
        while not self.stopping.is_set():
            self.wake.clear()
            try:
                worked = self.work_once()
            except Exception:
                logger.exception("Semantic indexing failed")
                worked = False
            if not worked:
                self.wake.wait(timeout=60)

    def next_job(self) -> Job | None:
        if not self.enabled():
            return None
        with self.library.connect() as db, db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute(
                "SELECT id, book_id FROM semantic_jobs WHERE status = 'queued' "
                "AND EXISTS (SELECT 1 FROM app_settings WHERE key = ? AND value = 'on') "
                "ORDER BY id LIMIT 1",
                (SETTING,),
            ).fetchone()
            if row is None:
                return None
            db.execute(
                "UPDATE semantic_jobs SET status = 'running', error = NULL WHERE id = ?",
                (row["id"],),
            )
        return Job(row["id"], row["book_id"])

    def work_once(self) -> bool:
        """Run the next queued job until it ends, pauses or fails.

        Returns False when there was nothing to do.
        """
        job = self.next_job()
        if job is None:
            return False
        self.active = job.id
        try:
            self.index(job)
        except EmbeddingUnavailable as error:
            self.fail(job, str(error))
        except ValueError as error:
            self.fail(job, f"Semantic indexing stopped: {error}")
        except Exception:
            self.fail(
                job, "Semantic indexing failed. Check the server log, then resume."
            )
            raise
        finally:
            self.active = None
        return True

    def fail(self, job: Job, message: str) -> None:
        with self.library.connect() as db, db:
            db.execute(
                "UPDATE semantic_jobs SET status = 'failed', error = ? "
                "WHERE id = ? AND status = 'running'",
                (message, job.id),
            )

    def claim_resumed_job(self, job: Job) -> bool:
        with self.library.connect() as db, db:
            changed = db.execute(
                "UPDATE semantic_jobs SET status = 'running' WHERE id = ? AND status = 'queued' "
                "AND EXISTS (SELECT 1 FROM app_settings WHERE key = ? AND value = 'on')",
                (job.id, SETTING),
            )
            return changed.rowcount > 0

    def current_status(self, job: Job) -> str | None:
        with self.library.connect() as db:
            row = db.execute(
                "SELECT status FROM semantic_jobs WHERE id = ?", (job.id,)
            ).fetchone()
        return row[0] if row else None

    def should_continue(self, job: Job) -> bool:
        """Between batches: wait for answers to finish, and stop when paused,
        deleted, switched off or shutting down."""
        while True:
            if self.stopping.is_set():
                return False
            status = self.current_status(job)
            if status not in ("running", "queued"):
                return False
            if not self.enabled():
                return False
            if status == "queued" and not self.claim_resumed_job(job):
                # Resumed while the last batch was finishing.
                return False
            with self.lock:
                if self.answers == 0:
                    return True
            self.answers_idle.wait(timeout=1)

    def index(self, job: Job) -> None:
        if not self.should_continue(job):
            return
        with self.library.connect() as db:
            table = book_passage_table(db, job.book_id)
            if table is None:
                raise ValueError("this book has no text to index.")
            passages = book_passages(db, table)
        digest = self.embeddings.digest()
        fingerprint = index_fingerprint(passages, job.book_id, self.model, digest)
        start = self.resume_point(job, fingerprint, len(passages))
        if start is None:
            return
        dimensions = self.saved_dimensions(job)
        for first in range(start, len(passages), BATCH_SIZE):
            if not self.should_continue(job):
                return
            batch = passages[first : first + BATCH_SIZE]
            vectors = self.embeddings.embed(
                [passage_text(self.model, row["section"], row["body"]) for row in batch]
            )
            if self.stopping.is_set():
                return
            if self.embeddings.digest() != digest:
                raise EmbeddingUnavailable(
                    "The embedding model changed during indexing. Resume to rebuild with the new model."
                )
            if len(vectors) != len(batch):
                raise ValueError("the model returned the wrong number of vectors.")
            normalized = [unit(vector) for vector in vectors]
            for vector in normalized:
                dimensions = dimensions or len(vector)
                if len(vector) != dimensions:
                    raise ValueError("the model changed vector dimensions.")
            if not self.save_batch(job, fingerprint, first, batch, normalized):
                return
        with self.library.connect() as db, db:
            db.execute(
                "UPDATE semantic_jobs SET status = 'complete' WHERE id = ? AND indexed = total",
                (job.id,),
            )

    def resume_point(self, job: Job, fingerprint: str, total: int) -> int | None:
        """Where to start: after the saved batches if they still match the
        book's passages and model, or at zero after clearing stale vectors."""
        with self.library.connect() as db, db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute(
                "SELECT fingerprint, indexed FROM semantic_jobs WHERE id = ?",
                (job.id,),
            ).fetchone()
            if row is None:
                return None
            saved = db.execute(
                "SELECT count(*) FROM semantic_vectors WHERE book_id = ?",
                (job.book_id,),
            ).fetchone()[0]
            if row["fingerprint"] == fingerprint and saved == row["indexed"] <= total:
                db.execute(
                    "UPDATE semantic_jobs SET total = ? WHERE id = ?", (total, job.id)
                )
                return row["indexed"]
            db.execute("DELETE FROM semantic_vectors WHERE book_id = ?", (job.book_id,))
            db.execute(
                "UPDATE semantic_jobs SET fingerprint = ?, model = ?, indexed = 0, "
                "total = ? WHERE id = ?",
                (fingerprint, self.model, total, job.id),
            )
            return 0

    def saved_dimensions(self, job: Job) -> int | None:
        with self.library.connect() as db:
            row = db.execute(
                "SELECT length(vector) FROM semantic_vectors WHERE book_id = ? LIMIT 1",
                (job.book_id,),
            ).fetchone()
        return row[0] // 4 if row else None

    def save_batch(
        self, job: Job, fingerprint: str, first: int, batch: list, vectors: list
    ) -> bool:
        with self.library.connect() as db, db:
            db.execute("BEGIN IMMEDIATE")
            if self.stopping.is_set():
                return False
            # Deleting the book removed the job, and a rebuild after a change
            # gave it a new fingerprint: either way this batch is stale.
            if not db.execute(
                "SELECT 1 FROM semantic_jobs WHERE id = ? AND fingerprint = ? "
                "AND indexed = ?",
                (job.id, fingerprint, first),
            ).fetchone():
                return False
            db.executemany(
                "INSERT INTO semantic_vectors VALUES (?, ?, ?, ?)",
                [
                    (job.book_id, first + offset, row["page"], vector.tobytes())
                    for offset, (row, vector) in enumerate(
                        zip(batch, vectors, strict=True)
                    )
                ],
            )
            db.execute(
                "UPDATE semantic_jobs SET indexed = ? WHERE id = ?",
                (first + len(batch), job.id),
            )
        return True


def ollama_indexer(library: Library) -> SemanticIndexer:
    model = embedding_model()
    return SemanticIndexer(library, OllamaEmbeddings(model), model)
