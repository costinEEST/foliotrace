import asyncio
import json
import logging
import os
import re
import sqlite3
from collections.abc import AsyncGenerator, Awaitable, Iterator
from contextlib import aclosing, asynccontextmanager, suppress
from pathlib import Path
from typing import Annotated, Literal

from fastapi import FastAPI, File, HTTPException, Query, Request, UploadFile
from fastapi.responses import FileResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, StringConstraints
from pypdf.errors import PdfReadError
from starlette.concurrency import run_in_threadpool
from starlette.types import Receive, Scope, Send

from backend.answers import (
    AnswerUnavailable,
    answer_document_question,
    direct_passage_answer,
    ollama_model,
    prepare_generation,
    stream_book,
    stream_from_passages,
)
from backend.epub import MAX_LOCATIONS
from backend.hybrid import EvidenceSigner, Retrieval, ollama_retriever
from backend.library import Library
from backend.ocr import OcrWord
from backend.security import (
    MAX_JSON_BYTES,
    MEGABYTE,
    MULTIPART_OVERHEAD,
    LocalOnlyMiddleware,
    extra_hosts,
    max_upload_mb,
)
from backend.semantic_index import BATCH_SIZE, ollama_indexer

ROOT = Path(__file__).resolve().parents[1]

MAX_UPLOAD_MB = max_upload_mb()
UPLOAD_BODY_BYTES = MAX_UPLOAD_MB * MEGABYTE + MULTIPART_OVERHEAD

# Limits sit on each route, inside LocalOnlyMiddleware, so a request from
# another site is refused as such before its size is checked.
library = Library(Path(os.environ.get("FOLIOTRACE_DATA", ROOT / ".foliotrace")))
semantic = ollama_indexer(library)
retriever = ollama_retriever(semantic.model)
signer = EvidenceSigner()


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncGenerator[None]:
    library.remove_deleted_files()
    semantic.start()
    try:
        yield
    finally:
        tasks = tuple(warming)
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
        semantic.stop()


app = FastAPI(title="Foliotrace", lifespan=lifespan)
app.add_middleware(LocalOnlyMiddleware, allowed_hosts=extra_hosts())
BookId = Annotated[str, StringConstraints(pattern=r"^[a-f0-9]{64}$")]
logger = logging.getLogger(__name__)


QuestionText = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)
]


class EvidencePassage(BaseModel):
    page: Annotated[int, Field(strict=True, ge=1)]
    section: str
    excerpt: str
    anchors: list[str] | None = None


class Evidence(BaseModel):
    """Passages returned by /ask, sent back so every engine cites the same ones."""

    passages: list[EvidencePassage] = Field(max_length=5)
    token: Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{64}$")]


class Question(BaseModel):
    text: QuestionText
    page: Annotated[int, Field(strict=True, ge=1)] | None = None
    evidence: Evidence | None = None


class HistoryClaim(BaseModel):
    text: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
    pages: list[Annotated[int, Field(strict=True, ge=1)]]
    highlight_terms: list[str] | None = None
    page_highlights: dict[int, list[str]] | None = None


class HistoryEntry(BaseModel):
    question: QuestionText
    page: Annotated[int, Field(strict=True, ge=1)] | None = None
    # "PDF" and "EPUB" mark answers read directly from the book.
    engine: Literal["Chrome AI", "Ollama", "PDF", "EPUB"]
    claims: list[HistoryClaim]
    # Up to three of the original ranked passages, saved with an abstention so
    # reopening it shows the same evidence without searching again.
    related: list[EvidencePassage] | None = Field(default=None, max_length=3)


@app.get("/api/settings")
def settings() -> dict[str, str | int]:
    return {"ollama_model": ollama_model(), "max_upload_mb": MAX_UPLOAD_MB}


class SemanticSetting(BaseModel):
    enabled: Annotated[bool, Field(strict=True)] | None = None
    hybrid: Annotated[bool, Field(strict=True)] | None = None


def semantic_state() -> dict:
    return {
        "enabled": semantic.enabled(),
        "hybrid": retriever.enabled(library),
        "model": semantic.model,
        "batch_size": BATCH_SIZE,
        "books": semantic.statuses(),
    }


@app.get("/api/semantic-index")
def semantic_index() -> dict:
    return semantic_state()


@app.put("/api/semantic-index", max_body_size=MAX_JSON_BYTES)
def set_semantic_indexing(setting: SemanticSetting) -> dict:
    """Change "Build semantic indexes" (enabled), "Use hybrid search for
    answers" (hybrid), or both. Each is independent of the other."""
    if setting.enabled is None and setting.hybrid is None:
        raise HTTPException(422, "Send enabled, hybrid or both.")
    if setting.enabled is not None:
        semantic.set_enabled(setting.enabled)
    if setting.hybrid is not None:
        retriever.set_enabled(library, setting.hybrid)
    return semantic_state()


@app.get("/api/books")
def list_books() -> list[dict]:
    return library.books()


def check_upload_size(file: UploadFile) -> None:
    if file.size is not None and file.size > MAX_UPLOAD_MB * MEGABYTE:
        raise HTTPException(
            413, f"The file is larger than the {MAX_UPLOAD_MB} MB import limit."
        )


# The format is detected from the upload's bytes on both import routes.
EPUB_IMPORT = True


@app.post("/api/books", max_body_size=UPLOAD_BODY_BYTES)
def import_book(file: Annotated[UploadFile, File()]) -> dict:
    check_upload_size(file)
    try:
        return library.import_book(
            file.file, file.filename or "Book", allow_epub=EPUB_IMPORT
        )
    except (PdfReadError, ValueError) as error:
        raise HTTPException(422, str(error)) from error


@app.post("/api/books/import", max_body_size=UPLOAD_BODY_BYTES)
def import_book_with_progress(file: Annotated[UploadFile, File()]) -> StreamingResponse:
    check_upload_size(file)

    def events() -> Iterator[str]:
        try:
            for event in library.import_book_events(
                file.file, file.filename or "Book", allow_epub=EPUB_IMPORT
            ):
                yield json.dumps(event) + "\n"
        except (PdfReadError, ValueError) as error:
            yield json.dumps({"type": "error", "message": str(error)}) + "\n"
        except Exception:
            logger.exception("Book import failed")
            yield json.dumps({"type": "error", "message": "Import failed."}) + "\n"

    return StreamingResponse(events(), media_type="application/x-ndjson")


@app.get("/api/books/{book_id}")
def get_book(book_id: BookId) -> dict:
    if book := library.book(book_id):
        return book
    raise HTTPException(404, "Book not found.")


def outside_book(book: dict) -> str:
    """The error for a page or location number the book doesn't have."""
    if book["format"] == "epub":
        return "EPUB location is outside this book."
    return "PDF page is outside this book."


class BookChange(BaseModel):
    title: Annotated[
        str,
        StringConstraints(
            strip_whitespace=True,
            min_length=1,
            max_length=200,
            pattern=r"^[^\x00-\x1f\x7f]+$",
        ),
    ]


@app.patch("/api/books/{book_id}", max_body_size=MAX_JSON_BYTES)
def rename_book(book_id: BookId, change: BookChange) -> dict:
    if not library.rename_book(book_id, change.title):
        raise HTTPException(404, "Book not found.")
    return get_book(book_id)


@app.delete("/api/books/{book_id}")
def delete_book(book_id: BookId) -> dict:
    try:
        deleted = library.delete_book(book_id)
    except OSError as error:
        logger.warning("Could not delete book %s: %s", book_id, error)
        raise HTTPException(
            409,
            "The book file could not be removed because another program is using it. "
            "Close it and try again.",
        ) from error
    except sqlite3.OperationalError as error:
        logger.warning("Could not delete book %s: %s", book_id, error)
        raise HTTPException(
            503, "The library is busy. Wait for the import to finish and try again."
        ) from error
    if not deleted:
        raise HTTPException(404, "Book not found.")
    return {"deleted": book_id}


class ReadingPosition(BaseModel):
    page: Annotated[int, Field(strict=True, ge=1, le=2**31 - 1)]


@app.put("/api/books/{book_id}/position", max_body_size=MAX_JSON_BYTES)
def save_position(book_id: BookId, position: ReadingPosition) -> dict:
    if position.page > (book := get_book(book_id))["pages"]:
        raise HTTPException(422, outside_book(book))
    if not library.save_position(book_id, position.page):
        raise HTTPException(404, "Book not found.")
    return {"page": position.page}


@app.get("/api/books/{book_id}/find")
def find_in_book(
    book_id: BookId, q: Annotated[str, Query(min_length=1, max_length=200)]
) -> dict:
    get_book(book_id)
    return library.find(book_id, q)


@app.get("/api/books/{book_id}/pdf")
def get_pdf(book_id: BookId) -> FileResponse:
    if get_book(book_id)["format"] != "pdf":
        raise HTTPException(404, "This book is not a PDF.")
    return FileResponse(library.pdf_path(book_id), media_type="application/pdf")


def attachment_name(title: str, extension: str) -> str:
    """A download name from the book title, safe in a header and a file system."""
    stem = re.sub(r'[\x00-\x1f\x7f/\\:*?"<>|]+', " ", title)
    stem = " ".join(stem.split()).strip(" .")[:120] or "Book"
    return f"{stem}.{extension}"


@app.get("/api/books/{book_id}/epub")
def get_epub(book_id: BookId) -> FileResponse:
    """The original EPUB, offered as a download rather than shown inline."""
    book = get_book(book_id)
    if book["format"] != "epub":
        raise HTTPException(404, "This book is not an EPUB.")
    return FileResponse(
        library.book_path(book_id, "epub"),
        media_type="application/epub+zip",
        filename=attachment_name(book["title"], "epub"),
        content_disposition_type="attachment",
        headers={"Cache-Control": "private, no-cache"},
    )


@app.get("/api/books/{book_id}/epub/locations/{location}")
def get_epub_location(book_id: BookId, location: int) -> dict:
    if not 1 <= location <= MAX_LOCATIONS or not (
        content := library.epub_location(book_id, location)
    ):
        raise HTTPException(404, "Location not found.")
    return content


EPUB_RESOURCE_HEADERS = {
    # The original archive can change on disk, so re-check it on later loads.
    "Cache-Control": "private, no-cache",
    "Content-Security-Policy": "default-src 'none'; sandbox",
    "Cross-Origin-Resource-Policy": "same-origin",
}


@app.get("/api/books/{book_id}/epub/resources/{resource}")
def get_epub_resource(book_id: BookId, resource: str) -> Response:
    if (image := library.epub_resource(book_id, resource)) is None:
        raise HTTPException(404, "Image not found.")
    data, media_type = image
    return Response(data, media_type=media_type, headers=EPUB_RESOURCE_HEADERS)


@app.get("/api/books/{book_id}/history")
def get_history(book_id: BookId) -> list[dict]:
    get_book(book_id)
    return library.question_history(book_id)


@app.post("/api/books/{book_id}/history", status_code=201, max_body_size=MAX_JSON_BYTES)
def save_history(book_id: BookId, entry: HistoryEntry) -> dict:
    page_count = get_book(book_id)["pages"]
    if (entry.page is not None and entry.page > page_count) or any(
        page > page_count or (entry.page is not None and page != entry.page)
        for claim in entry.claims
        for page in claim.pages
    ):
        raise HTTPException(
            422, "Citation or question page is outside its search scope."
        )
    if entry.related is not None:
        if entry.claims:
            raise HTTPException(
                422, "Only an answer without claims keeps related passages."
            )
        if any(
            passage.page > page_count
            or (entry.page is not None and passage.page != entry.page)
            for passage in entry.related
        ):
            raise HTTPException(
                422, "A related passage is outside the question's search scope."
            )
    saved = {
        "question": entry.question,
        "page": entry.page,
        "engine": entry.engine,
        "claims": [claim.model_dump(exclude_none=True) for claim in entry.claims],
    }
    if entry.related:
        saved["related"] = [
            passage.model_dump(exclude_none=True) for passage in entry.related
        ]
    entry_id = library.save_question(book_id, saved)
    if entry_id is None:
        raise HTTPException(404, "Book not found.")
    return {"id": entry_id, **saved}


@app.delete("/api/books/{book_id}/history/{entry_id}")
def delete_history(
    book_id: BookId, entry_id: Annotated[int, Field(ge=1, le=2**63 - 1)]
) -> dict:
    if not library.delete_question(book_id, entry_id):
        raise HTTPException(404, "Saved answer not found.")
    return {"deleted": entry_id}


HighlightQuote = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)
]
HighlightContext = Annotated[str, StringConstraints(max_length=200)]
HighlightNote = Annotated[
    str, StringConstraints(strip_whitespace=True, max_length=5000)
]


class Highlight(BaseModel):
    """Text selected in the reader, saved with an optional note."""

    # The physical PDF page, or the EPUB location.
    page: Annotated[int, Field(strict=True, ge=1, le=2**31 - 1)]
    quote: HighlightQuote
    # Text just before and after the quote, to place it again when the quote
    # occurs more than once on the page.
    prefix: HighlightContext = ""
    suffix: HighlightContext = ""
    note: HighlightNote = ""
    # The EPUB block the quote starts in, to scroll to if it can't be matched.
    block: Annotated[int, Field(strict=True, ge=0, le=2**31 - 1)] | None = None


class HighlightChange(BaseModel):
    note: HighlightNote


HighlightId = Annotated[int, Field(ge=1, le=2**63 - 1)]


HIGHLIGHT_SEARCH_LIMIT = 100


@app.get("/api/highlights")
def search_highlights(
    q: Annotated[str, Query(min_length=1, max_length=200)],
) -> dict:
    """Saved quotes and notes across the library that contain the query."""
    results, total = library.search_highlights(q, HIGHLIGHT_SEARCH_LIMIT)
    return {"results": results, "total": total}


@app.get("/api/books/{book_id}/highlights")
def get_highlights(book_id: BookId) -> list[dict]:
    get_book(book_id)
    return library.highlights(book_id)


@app.post(
    "/api/books/{book_id}/highlights", status_code=201, max_body_size=MAX_JSON_BYTES
)
def save_highlight(book_id: BookId, highlight: Highlight) -> dict:
    book = get_book(book_id)
    if highlight.page > book["pages"]:
        raise HTTPException(422, outside_book(book))
    saved = highlight.model_dump()
    if book["format"] != "epub":
        saved["block"] = None
    if (stored := library.save_highlight(book_id, saved)) is None:
        raise HTTPException(404, "Book not found.")
    return stored


@app.patch(
    "/api/books/{book_id}/highlights/{highlight_id}", max_body_size=MAX_JSON_BYTES
)
def update_highlight(
    book_id: BookId, highlight_id: HighlightId, change: HighlightChange
) -> dict:
    if (
        stored := library.update_highlight_note(book_id, highlight_id, change.note)
    ) is None:
        raise HTTPException(404, "Highlight not found.")
    return stored


@app.delete("/api/books/{book_id}/highlights/{highlight_id}")
def delete_highlight(book_id: BookId, highlight_id: HighlightId) -> dict:
    if not library.delete_highlight(book_id, highlight_id):
        raise HTTPException(404, "Highlight not found.")
    return {"deleted": highlight_id}


@app.post("/api/books/{book_id}/semantic-index", max_body_size=MAX_JSON_BYTES)
def build_semantic_index(book_id: BookId) -> dict:
    """Queue the book, or resume its paused, failed or finished job."""
    if not semantic.enabled():
        raise HTTPException(409, "Turn on semantic indexing in Settings first.")
    status = semantic.build(book_id)
    if status is None:
        raise HTTPException(404, "Book not found.")
    return status


@app.post("/api/books/{book_id}/semantic-index/pause", max_body_size=MAX_JSON_BYTES)
def pause_semantic_index(book_id: BookId) -> dict:
    get_book(book_id)
    status = semantic.pause(book_id)
    if status is None:
        raise HTTPException(404, "This book has no semantic index job.")
    return status


@app.get("/api/books/{book_id}/pdf/ocr/{page}")
def get_ocr_words(book_id: BookId, page: int) -> list[OcrWord]:
    book = get_book(book_id)
    if book["format"] != "pdf" or not 1 <= page <= book["pages"]:
        raise HTTPException(404, "PDF page not found.")
    return library.ocr_words(book_id, page)


async def unless_disconnected[T](request: Request, work: Awaitable[T]) -> T:
    """Await work, but cancel it when the browser drops the request."""
    task = asyncio.ensure_future(work)

    async def disconnected() -> None:
        while (await request.receive())["type"] != "http.disconnect":
            pass

    watcher = asyncio.create_task(disconnected())
    try:
        await asyncio.wait((task, watcher), return_when=asyncio.FIRST_COMPLETED)
        if task.done():
            return task.result()
        watcher.result()
        raise HTTPException(499, "The question was cancelled.")
    finally:
        task.cancel()
        watcher.cancel()
        await asyncio.gather(task, watcher, return_exceptions=True)


warming: set[asyncio.Task] = set()


def warm_after_answer() -> None:
    """Reload the embedding model in the background after an Ollama answer,
    so the reader's next hybrid question doesn't spend its timeout on it."""
    if warming or semantic.active is not None or semantic.answers > 1:
        return
    task = asyncio.create_task(retriever.warm(library))
    warming.add(task)
    task.add_done_callback(warming.discard)


async def whole_book_evidence(book_id: str, question: str) -> Retrieval:
    # New indexing batches wait while the question is embedded.
    with semantic.answering():
        return await retriever.retrieve(
            library, book_id, question, busy=semantic.active is not None
        )


@app.post("/api/books/{book_id}/ask", max_body_size=MAX_JSON_BYTES)
async def ask(
    book_id: BookId, question: Question, request: Request, browser: bool = False
) -> dict:
    """Retrieve the evidence for one question. Whole-book results carry a
    token so /answer can reuse exactly these passages."""
    book = await run_in_threadpool(get_book, book_id)
    result: dict = {}
    if question.page is not None:
        if question.page > book["pages"]:
            raise HTTPException(422, outside_book(book))
        passages = await run_in_threadpool(
            library.search_page, book_id, question.page, question.text
        )
    else:
        direct = await run_in_threadpool(
            answer_document_question, library, book_id, question.text
        )
        if direct is not None:
            return {"passages": [], "claims": direct}
        retrieval = await unless_disconnected(
            request, whole_book_evidence(book_id, question.text)
        )
        passages = retrieval.passages
        result = {
            "retrieval": retrieval.info(),
            "evidence_token": signer.sign(book_id, question.text, passages),
        }
    result = {"passages": passages, **result}
    if not browser:
        return result
    direct = direct_passage_answer(question.text, passages)
    if direct is not None:
        return {**result, "claims": direct}
    instructions, payload, schema = prepare_generation(
        question.text, passages, page=question.page, book_format=book["format"]
    )
    schema["properties"]["claims"]["items"] = schema.pop("$defs")["CitedClaim"]
    return {
        **result,
        "browser_prompt": {
            "instructions": instructions,
            "input": json.dumps(payload, ensure_ascii=False),
            "schema": schema,
        },
    }


class AnswerStreamResponse(StreamingResponse):
    def __init__(self, events: AsyncGenerator[str]) -> None:
        super().__init__(events, media_type="application/x-ndjson")
        self.events = events

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        # Watch receive as well as send: before the first token there may be
        # nothing to write when the browser disconnects.
        async with aclosing(self.events):
            output = asyncio.create_task(self.stream_response(send))
            disconnected = asyncio.create_task(self.listen_for_disconnect(receive))
            try:
                await asyncio.wait(
                    (output, disconnected), return_when=asyncio.FIRST_COMPLETED
                )
                if output.done():
                    with suppress(OSError):
                        output.result()
            finally:
                output.cancel()
                disconnected.cancel()
                await asyncio.gather(output, disconnected, return_exceptions=True)


@app.post("/api/books/{book_id}/answer", max_body_size=MAX_JSON_BYTES)
async def answer(book_id: BookId, question: Question) -> StreamingResponse:
    """Stream the model's text as NDJSON "delta" events, then one "answer" or
    "error" event. A disconnecting client cancels generation in Ollama too."""
    book = await run_in_threadpool(get_book, book_id)
    if question.page is not None and question.page > book["pages"]:
        raise HTTPException(422, outside_book(book))
    evidence = None
    if question.page is None and question.evidence is not None:
        evidence = [
            passage.model_dump(exclude_none=True)
            for passage in question.evidence.passages
        ]
        if not signer.verify(book_id, question.text, evidence, question.evidence.token):
            raise HTTPException(
                409, "This question's evidence has expired. Ask the question again."
            )

    async def events() -> AsyncGenerator[str]:
        # Semantic indexing waits between batches while Ollama answers.
        with semantic.answering():
            async with aclosing(answer_events()) as stream:
                async for event in stream:
                    yield event

    async def answer_events() -> AsyncGenerator[str]:
        try:
            if evidence is not None:
                stream = stream_from_passages(question.text, evidence)
            elif question.page is None:
                stream = stream_book(
                    library,
                    book_id,
                    question.text,
                    retriever,
                    indexing=semantic.active is not None,
                )
            else:
                passages = await run_in_threadpool(
                    library.search_page, book_id, question.page, question.text
                )
                stream = stream_from_passages(
                    question.text,
                    passages,
                    page=question.page,
                    book_format=book["format"],
                )
            model_used = False
            async with aclosing(stream):
                async for event in stream:
                    if event["type"] == "delta":
                        model_used = True
                    elif (
                        event["type"] == "answer"
                        and model_used
                        and semantic.active is None
                    ):
                        warm_after_answer()
                    yield json.dumps(event) + "\n"
        except AnswerUnavailable as error:
            yield json.dumps({"type": "error", "message": str(error)}) + "\n"
        except Exception:
            logger.exception("Answer generation failed")
            yield json.dumps({"type": "error", "message": "Answer failed."}) + "\n"

    return AnswerStreamResponse(events())


class FrontendFiles(StaticFiles):
    """Serve the built frontend so a rebuild shows up on the next load.

    Revalidate entry points and public files. Vite's generated assets use
    versioned filenames and can be reused across page loads and rebuilds.
    """

    def file_response(
        self,
        full_path: str | os.PathLike[str],
        stat_result: os.stat_result,
        scope: Scope,
        status_code: int = 200,
    ) -> Response:
        path = Path(full_path)
        fingerprinted = (
            path.parent.name == "assets"
            and re.search(r"-[A-Za-z0-9_-]{8}\.[^.]+$", path.name) is not None
        )
        response = super().file_response(full_path, stat_result, scope, status_code)
        response.headers["cache-control"] = (
            "public, max-age=31536000, immutable" if fingerprinted else "no-cache"
        )
        return response


dist = ROOT / "frontend" / "dist"
if dist.is_dir():
    app.mount("/", FrontendFiles(directory=dist, html=True), name="frontend")
