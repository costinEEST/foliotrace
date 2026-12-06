import asyncio
import json
import logging
import os
import sqlite3
from collections.abc import AsyncGenerator, Iterator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated, Literal

from fastapi import FastAPI, File, HTTPException, Query, Request, UploadFile
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, StringConstraints
from pypdf.errors import PdfReadError
from starlette.concurrency import run_in_threadpool

from backend.answers import (
    AnswerUnavailable,
    answer_book,
    answer_document_question,
    answer_from_passages,
    direct_passage_answer,
    ollama_model,
    prepare_generation,
)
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

ROOT = Path(__file__).resolve().parents[1]

MAX_UPLOAD_MB = max_upload_mb()
UPLOAD_BODY_BYTES = MAX_UPLOAD_MB * MEGABYTE + MULTIPART_OVERHEAD

# Limits sit on each route, inside LocalOnlyMiddleware, so a request from
# another site is refused as such before its size is checked.
library = Library(Path(os.environ.get("FOLIOTRACE_DATA", ROOT / ".foliotrace")))


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncGenerator[None]:
    library.remove_deleted_files()
    yield


app = FastAPI(title="Foliotrace", lifespan=lifespan)
app.add_middleware(LocalOnlyMiddleware, allowed_hosts=extra_hosts())
BookId = Annotated[str, StringConstraints(pattern=r"^[a-f0-9]{64}$")]
logger = logging.getLogger(__name__)


QuestionText = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)
]


class Question(BaseModel):
    text: QuestionText
    page: Annotated[int, Field(strict=True, ge=1)] | None = None


class HistoryClaim(BaseModel):
    text: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
    pages: list[Annotated[int, Field(strict=True, ge=1)]]
    highlight_terms: list[str] | None = None
    page_highlights: dict[int, list[str]] | None = None


class HistoryEntry(BaseModel):
    question: QuestionText
    page: Annotated[int, Field(strict=True, ge=1)] | None = None
    engine: Literal["Chrome AI", "Ollama", "PDF"]
    claims: list[HistoryClaim]


@app.get("/api/settings")
def settings() -> dict[str, str | int]:
    return {"ollama_model": ollama_model(), "max_upload_mb": MAX_UPLOAD_MB}


@app.get("/api/books")
def list_books() -> list[dict]:
    return library.books()


def check_pdf_size(file: UploadFile) -> None:
    if file.size is not None and file.size > MAX_UPLOAD_MB * MEGABYTE:
        raise HTTPException(
            413, f"The PDF is larger than the {MAX_UPLOAD_MB} MB import limit."
        )


@app.post("/api/books", max_body_size=UPLOAD_BODY_BYTES)
def import_book(file: Annotated[UploadFile, File()]) -> dict:
    check_pdf_size(file)
    try:
        return library.import_pdf(file.file, file.filename or "Book.pdf")
    except (PdfReadError, ValueError) as error:
        raise HTTPException(422, str(error)) from error


@app.post("/api/books/import", max_body_size=UPLOAD_BODY_BYTES)
def import_book_with_progress(file: Annotated[UploadFile, File()]) -> StreamingResponse:
    check_pdf_size(file)

    def events() -> Iterator[str]:
        try:
            for event in library.import_pdf_events(
                file.file, file.filename or "Book.pdf"
            ):
                yield json.dumps(event) + "\n"
        except (PdfReadError, ValueError) as error:
            yield json.dumps({"type": "error", "message": str(error)}) + "\n"
        except Exception:
            logger.exception("PDF import failed")
            yield json.dumps({"type": "error", "message": "PDF import failed."}) + "\n"

    return StreamingResponse(events(), media_type="application/x-ndjson")


@app.get("/api/books/{book_id}")
def get_book(book_id: BookId) -> dict:
    if book := library.book(book_id):
        return book
    raise HTTPException(404, "Book not found.")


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
            "The PDF could not be removed because another program is using it. "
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
    if position.page > get_book(book_id)["pages"]:
        raise HTTPException(422, "PDF page not found.")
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
    get_book(book_id)
    return FileResponse(library.pdf_path(book_id), media_type="application/pdf")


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
    saved = {
        "question": entry.question,
        "page": entry.page,
        "engine": entry.engine,
        "claims": [claim.model_dump(exclude_none=True) for claim in entry.claims],
    }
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


@app.get("/api/books/{book_id}/pdf/ocr/{page}")
def get_ocr_words(book_id: BookId, page: int) -> list[OcrWord]:
    if not 1 <= page <= get_book(book_id)["pages"]:
        raise HTTPException(404, "PDF page not found.")
    return library.ocr_words(book_id, page)


@app.post("/api/books/{book_id}/ask", max_body_size=MAX_JSON_BYTES)
def ask(book_id: BookId, question: Question, browser: bool = False) -> dict:
    book = get_book(book_id)
    if question.page is not None:
        if question.page > book["pages"]:
            raise HTTPException(422, "PDF page is outside this book.")
        passages = library.search_page(book_id, question.page, question.text)
    else:
        direct = answer_document_question(library, book_id, question.text)
        if direct is not None:
            return {"passages": [], "claims": direct}
        passages = library.search(book_id, question.text, full_text=browser)
    if not browser:
        return {"passages": passages}
    direct = direct_passage_answer(question.text, passages)
    if direct is not None:
        return {"passages": passages, "claims": direct}
    instructions, payload, schema = prepare_generation(
        question.text, passages, page=question.page
    )
    schema["properties"]["claims"]["items"] = schema.pop("$defs")["CitedClaim"]
    return {
        "passages": passages,
        "browser_prompt": {
            "instructions": instructions,
            "input": json.dumps(payload, ensure_ascii=False),
            "schema": schema,
        },
    }


async def generate_answer(book_id: BookId, question: Question) -> dict:
    book = await run_in_threadpool(get_book, book_id)
    if question.page is not None and question.page > book["pages"]:
        raise HTTPException(422, "PDF page is outside this book.")
    try:
        if question.page is None:
            return {"claims": await answer_book(library, book_id, question.text)}
        passages = await run_in_threadpool(
            library.search_page, book_id, question.page, question.text
        )
        return {
            "claims": await answer_from_passages(
                question.text, passages, page=question.page
            )
        }
    except AnswerUnavailable as error:
        raise HTTPException(503, str(error)) from error


@app.post("/api/books/{book_id}/answer", max_body_size=MAX_JSON_BYTES)
async def answer(book_id: BookId, question: Question, request: Request) -> dict:
    async def wait_for_disconnect() -> None:
        while (await request.receive())["type"] != "http.disconnect":
            pass

    generation = asyncio.create_task(generate_answer(book_id, question))
    disconnect = asyncio.create_task(wait_for_disconnect())
    try:
        await asyncio.wait(
            (generation, disconnect), return_when=asyncio.FIRST_COMPLETED
        )
        if generation.done():
            return generation.result()
        raise HTTPException(499, "The client disconnected.")
    finally:
        generation.cancel()
        disconnect.cancel()
        await asyncio.gather(generation, disconnect, return_exceptions=True)


dist = ROOT / "frontend" / "dist"
if dist.is_dir():
    app.mount("/", StaticFiles(directory=dist, html=True), name="frontend")
