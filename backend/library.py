import hashlib
import re
import shutil
import sqlite3
from collections.abc import Iterator
from contextlib import closing, contextmanager
from itertools import pairwise
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import BinaryIO

from pypdf import PdfReader
from pypdf.errors import PdfReadError

STOP_WORDS = set(
    [
        "a",
        "an",
        "and",
        "are",
        "as",
        "at",
        "be",
        "by",
        "can",
        "do",
        "does",
        "for",
        "from",
        "how",
        "i",
        "in",
        "is",
        "it",
        "of",
        "on",
        "or",
        "should",
        "that",
        "the",
        "their",
        "there",
        "this",
        "to",
        "use",
        "was",
        "what",
        "when",
        "where",
        "which",
        "who",
        "why",
        "will",
        "with",
        "would",
        "you",
        "your",
    ]
)


class Library:
    def __init__(self, directory: Path) -> None:
        self.directory = directory

    @contextmanager
    def connect(self):
        self.directory.mkdir(parents=True, exist_ok=True)
        with closing(sqlite3.connect(self.directory / "library.sqlite3")) as db:
            db.row_factory = sqlite3.Row
            db.executescript("""
                CREATE TABLE IF NOT EXISTS books (
                    id TEXT PRIMARY KEY, title TEXT NOT NULL, pages INTEGER NOT NULL
                );
                CREATE TABLE IF NOT EXISTS pages (
                    book_id TEXT NOT NULL, page INTEGER NOT NULL, label TEXT,
                    PRIMARY KEY (book_id, page)
                );
                CREATE VIRTUAL TABLE IF NOT EXISTS passages USING fts5(
                    book_id UNINDEXED, page UNINDEXED, section, body,
                    tokenize='porter unicode61'
                );
            """)
            yield db

    def pdf_path(self, book_id: str) -> Path:
        return self.directory / f"{book_id}.pdf"

    def author_evidence(self, book_id: str) -> tuple[str, int | None] | None:
        try:
            with self.pdf_path(book_id).open("rb") as source:
                reader = PdfReader(source)
                metadata = reader.metadata
                author = " ".join((metadata.author or "").split()) if metadata else ""
                if not author or author.casefold() in {"unknown", "anonymous", "n/a"}:
                    return None
                name = re.compile(rf"(?<!\w){re.escape(author)}(?!\w)", re.I)
                for number, page in enumerate(reader.pages[:6], start=1):
                    if name.search(" ".join(page.extract_text().split())):
                        return author, number
                return author, None
        except OSError, PdfReadError:
            return None

    def books(self) -> list[dict]:
        with self.connect() as db:
            return [
                dict(row) for row in db.execute("SELECT * FROM books ORDER BY title")
            ]

    def book(self, book_id: str) -> dict | None:
        with self.connect() as db:
            row = db.execute("SELECT * FROM books WHERE id = ?", (book_id,)).fetchone()
            if row is None:
                return None
            return dict(row) | {
                "labels": [
                    r[0]
                    for r in db.execute(
                        "SELECT label FROM pages WHERE book_id = ? ORDER BY page",
                        (book_id,),
                    )
                ]
            }

    def import_pdf(self, stream: BinaryIO, filename: str) -> dict:
        for event in self.import_pdf_events(stream, filename):
            if event["type"] == "complete":
                return event["book"]
        raise RuntimeError("The PDF import finished without a book.")

    def import_pdf_events(self, stream: BinaryIO, filename: str) -> Iterator[dict]:
        self.directory.mkdir(parents=True, exist_ok=True)
        with NamedTemporaryFile(dir=self.directory, suffix=".pdf") as upload:
            shutil.copyfileobj(stream, upload)
            upload.flush()
            upload.seek(0)
            with open(upload.name, "rb") as source:
                book_id = hashlib.file_digest(source, "sha256").hexdigest()
            if existing := self.book(book_id):
                yield {"type": "complete", "book": existing}
                return

            upload.seek(0)
            reader = PdfReader(upload)
            if reader.is_encrypted:
                raise ValueError("This PDF is password protected.")
            page_count = len(reader.pages)
            if not page_count:
                raise ValueError("This PDF has no pages.")
            metadata = reader.metadata
            title = (metadata.title if metadata else None) or Path(filename).stem
            labels = (
                reader.page_labels
                if "/PageLabels" in reader.root_object
                else [None] * page_count
            )
            sections, reference_pages = read_outline(reader)
            passages = []
            section = ""
            yield {"type": "pages", "processed": 0, "total": page_count}
            for number, page in enumerate(reader.pages, start=1):
                section = sections.get(number, section)
                if number not in reference_pages:
                    body = page.extract_text(extraction_mode="layout").strip()
                    if body:
                        passages.append((book_id, number, section, body))
                yield {"type": "pages", "processed": number, "total": page_count}
            if not passages:
                raise ValueError(
                    "This PDF has no searchable text. Scanned PDFs need OCR."
                )

            yield {"type": "saving"}
            destination = self.pdf_path(book_id)
            with self.connect() as db, db:
                db.execute("BEGIN IMMEDIATE")
                if not db.execute(
                    "SELECT 1 FROM books WHERE id = ?", (book_id,)
                ).fetchone():
                    db.execute(
                        "INSERT INTO books VALUES (?, ?, ?)",
                        (book_id, title, page_count),
                    )
                    db.executemany(
                        "INSERT INTO pages VALUES (?, ?, ?)",
                        (
                            (book_id, number, label)
                            for number, label in enumerate(labels, start=1)
                        ),
                    )
                    db.executemany("INSERT INTO passages VALUES (?, ?, ?, ?)", passages)
                    upload.seek(0)
                    with destination.open("wb") as output:
                        shutil.copyfileobj(upload, output)
            yield {
                "type": "complete",
                "book": {
                    "id": book_id,
                    "title": title,
                    "pages": page_count,
                    "labels": labels,
                },
            }

    def search(
        self, book_id: str, question: str, *, full_text: bool = False
    ) -> list[dict]:
        words = re.findall(r"[^\W_]+", question.lower())
        terms = list(dict.fromkeys(word for word in words if word not in STOP_WORDS))[
            :32
        ]
        if not terms:
            return []
        term_set = set(terms)
        # Give BM25 evidence that adjacent terms belong together while keeping
        # individual terms available for sections that phrase an idea differently.
        phrases = list(
            dict.fromkeys(
                f"{left} {right}"
                for left, right in pairwise(words)
                if left in term_set and right in term_set and left != right
            )
        )[:32]
        query = " OR ".join(f'"{term}"' for term in [*terms, *phrases])
        with self.connect() as db:
            rows = db.execute(
                """
                SELECT page, section,
                    snippet(passages, 3, '', '', ' … ', 42) AS excerpt,
                    CASE WHEN ? THEN body END AS body
                FROM passages
                WHERE passages MATCH ? AND book_id = ?
                ORDER BY bm25(passages, 0, 0, 2, 1), page
                LIMIT 5
            """,
                (full_text, query, book_id),
            )
            results = []
            for row in rows:
                passage = dict(row)
                body = passage.pop("body")
                if body is not None:
                    fragment = (
                        passage["excerpt"].removeprefix(" … ").removesuffix(" … ")
                    )
                    start = body.find(fragment)
                    if start != -1:
                        # Keep the matched text and its nearby explanations or examples.
                        first_line = body.rfind("\n", 0, max(start - 40, 0)) + 1
                        last_line = body.find("\n", start + len(fragment) + 810)
                        passage["excerpt"] = body[
                            first_line : last_line if last_line != -1 else len(body)
                        ]
                results.append(passage)
            return results


def read_outline(reader: PdfReader) -> tuple[dict[int, str], set[int]]:
    sections: dict[int, str] = {}
    top_level: list[tuple[int, str]] = []

    def walk(entries: list, *, root: bool) -> None:
        for entry in entries:
            if isinstance(entry, list):
                walk(entry, root=False)
                continue
            index = reader.get_destination_page_number(entry)
            if index is None or index < 0:
                continue
            title = str(entry.title).strip()
            sections[index + 1] = title
            if root:
                top_level.append((index + 1, title.casefold()))

    walk(reader.outline, root=True)
    reference_pages: set[int] = set()
    for entry_index, (start, title) in enumerate(top_level):
        if title in {"index", "contents", "contents at a glance", "table of contents"}:
            end = next(
                (page for page, _ in top_level[entry_index + 1 :] if page > start),
                len(reader.pages) + 1,
            )
            reference_pages.update(range(start, end))
    return sections, reference_pages
