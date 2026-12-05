import os
from pathlib import Path
from typing import Annotated

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, StringConstraints
from pypdf.errors import PdfReadError

from backend.library import Library

ROOT = Path(__file__).resolve().parents[1]

app = FastAPI(title="Foliotrace")
library = Library(Path(os.environ.get("FOLIOTRACE_DATA", ROOT / ".foliotrace")))
BookId = Annotated[str, StringConstraints(pattern=r"^[a-f0-9]{64}$")]


class Question(BaseModel):
    text: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)
    ]


@app.get("/api/books")
def list_books() -> list[dict]:
    return library.books()


@app.post("/api/books")
def import_book(file: Annotated[UploadFile, File()]) -> dict:
    try:
        return library.import_pdf(file.file, file.filename or "Book.pdf")
    except (PdfReadError, ValueError) as error:
        raise HTTPException(422, str(error)) from error


@app.get("/api/books/{book_id}")
def get_book(book_id: BookId) -> dict:
    if book := library.book(book_id):
        return book
    raise HTTPException(404, "Book not found.")


@app.get("/api/books/{book_id}/pdf")
def get_pdf(book_id: BookId) -> FileResponse:
    get_book(book_id)
    return FileResponse(library.pdf_path(book_id), media_type="application/pdf")


@app.post("/api/books/{book_id}/ask")
def ask(book_id: BookId, question: Question) -> dict:
    get_book(book_id)
    return {"passages": library.search(book_id, question.text)}


dist = ROOT / "frontend" / "dist"
if dist.is_dir():
    app.mount("/", StaticFiles(directory=dist, html=True), name="frontend")
