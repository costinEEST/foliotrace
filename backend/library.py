import hashlib
import json
import logging
import os
import re
import sqlite3
import unicodedata
from collections.abc import Callable, Iterator
from contextlib import ExitStack, closing, contextmanager
from itertools import pairwise
from pathlib import Path
from shutil import copyfileobj, which
from tempfile import NamedTemporaryFile
from typing import BinaryIO

from pypdf import PdfReader
from pypdf.errors import PdfReadError

from backend.epub import (
    IMAGE_TYPES,
    LOCATION_VERSION,
    MAX_IMAGE_BYTES,
    MAX_IMAGE_PIXELS,
    MAX_IMAGE_SIDE,
    Archive,
    EpubBook,
    EpubError,
    EpubReader,
    looks_like_epub,
    raster_image,
)
from backend.epub_content import RESOURCE_ID, ContentCleaner
from backend.ocr import OcrWord, PdfOcr, has_searchable_text

OCR_LAYOUT_VERSION = 1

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
EXCEPTION_QUESTION = re.compile(
    r"\b(?:catch|error|exception|raise[sd]?|traceback)\b", re.I
)
CODE_START = re.compile(
    r"(?:@[\w.]+|(?:from|import|def|class|async def|for|if|return|const|let|function)\b|"
    r"[\w.]+(?:\[[^\]\n]*\])?\s*(?:\(|=(?!=)))"
)
# Running heads such as "218 Chapter 7   Classes and Interfaces" or
# "Item 56: Prefer dataclasses ...   259" and bare page-number footers.
RUNNING_HEAD = re.compile(
    r"^[ \t]*(?:(?:\d{1,4}|[ivxlc]{1,7})[ \t]+\S[^\n]{0,90}"
    r"|\S[^\n]{0,90}[ \t]{2,}(?:\d{1,4}|[ivxlc]{1,7}))[ \t]*$",
    re.I,
)
PAGE_NUMBER = re.compile(r"^[ \t]*(?:\d{1,4}|[ivxlc]{1,7})[ \t]*$", re.I)
PASSAGE_TARGET = 400
PASSAGE_LIMIT = 900
CONTEXT_TARGET = 700
CONTEXT_LIMIT = 1500


def strip_running_heads(body: str) -> str:
    lines = body.strip("\n").split("\n")
    if (
        lines
        and not CODE_START.match(lines[0].lstrip())
        and (RUNNING_HEAD.match(lines[0]) or PAGE_NUMBER.match(lines[0]))
    ):
        lines = lines[1:]
    if lines and PAGE_NUMBER.match(lines[-1]):
        lines = lines[:-1]
    return "\n".join(lines)


def page_passages(body: str, *, running_heads: bool = True) -> list[str]:
    """Split page text into search passages.

    running_heads strips PDF headers and footers; EPUB text has none, and a
    heading such as "2 Getting Started" must stay.
    """
    passages: list[str] = []
    previous_code = False
    if running_heads:
        body = strip_running_heads(body)
    for block in re.split(r"\n(?:[ \t]*\n)+", body):
        if not block.strip():
            continue
        block = block.strip("\n")
        code = CODE_START.match(block.lstrip()) is not None
        output = block.lstrip().startswith(">>>")
        if (
            passages
            and previous_code
            and (output or (code and len(passages[-1]) + len(block) <= PASSAGE_LIMIT))
        ):
            passages[-1] += "\n\n" + block
        elif (
            passages
            and not previous_code
            and not code
            and not output
            and len(passages[-1]) < PASSAGE_TARGET
            and len(passages[-1]) + len(block) <= PASSAGE_LIMIT
        ):
            # Short prose blocks (headings, lead-in sentences) read better
            # together and give BM25 and the model enough context.
            passages[-1] += "\n\n" + block
        elif len(block) > PASSAGE_LIMIT and not code and not output:
            while len(block) > PASSAGE_LIMIT:
                end = max(
                    block.rfind("\n", PASSAGE_LIMIT // 2, PASSAGE_LIMIT),
                    block.rfind(" ", PASSAGE_LIMIT // 2, PASSAGE_LIMIT),
                )
                if end == -1:
                    end = PASSAGE_LIMIT
                passages.append(block[:end])
                block = block[end:].lstrip("\n ")
            if block:
                passages.append(block)
        else:
            passages.append(block)
        previous_code = code or output
    return passages


def question_terms(question: str) -> list[str]:
    """The distinct words of a question that keyword search looks for."""
    words = re.findall(r"[^\W_]+", question.lower())
    return list(dict.fromkeys(word for word in words if word not in STOP_WORDS))[:32]


def passage_query(
    question: str, keep_phrase: Callable[[str], bool] | None = None
) -> str:
    words = re.findall(r"[^\W_]+", question.lower())
    terms = question_terms(question)
    if not terms:
        return ""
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
    if keep_phrase is not None:
        phrases = [phrase for phrase in phrases if keep_phrase(phrase)]
    return " OR ".join(f'"{term}"' for term in [*terms, *phrases])


# A rare phrase can dominate BM25 even when the words are only incidentally
# adjacent in the question. Count occurrences in passage bodies because
# the same section title is copied onto multiple passages.
MIN_PHRASE_PASSAGES = 2


def book_query(db: sqlite3.Connection, table: str, question: str) -> str:
    """Build a whole-book query, keeping phrases the book uses repeatedly."""

    def repeated(phrase: str) -> bool:
        return (
            db.execute(
                f"SELECT 1 FROM {table} WHERE {table} MATCH ? LIMIT 1 OFFSET ?",
                (f'body : "{phrase}"', MIN_PHRASE_PASSAGES - 1),
            ).fetchone()
            is not None
        )

    return passage_query(question, repeated)


FIND_LIMIT = 100
# Snippet markers: control characters never occur in extracted page text.
MATCH_START, MATCH_END = "\x02", "\x03"


def find_query(text: str) -> str:
    """Turn typed words into an FTS5 phrase whose last word may be unfinished."""
    words = re.findall(r"[^\W_]+", text.lower())
    if not words:
        return ""
    phrase = f'"{" ".join(words)}"'
    # The tokenizer stems whole words but not always prefixes, so match both:
    # "decorator" finds "decorators", and "decorat" finds "decorated".
    return f"body : ({phrase} OR {phrase} *)"


PASSAGE_TABLE_VERSION = 2
# A book file being deleted is renamed to "<id>.<format>.deleted" first, so
# it can be put back. DELETED_SUFFIX is the PDF form, kept for old libraries.
DELETED_SUFFIX = ".pdf.deleted"
DELETED_FILE = re.compile(r"([a-f0-9]{64})\.(pdf|epub)\.deleted")
BOOK_FORMATS = ("pdf", "epub")
MAX_MARKER_LABEL = 256
# Tables with one or more rows per book, keyed by book_id.
BOOK_TABLES = (
    "pages",
    "book_ocr",
    "ocr_pages",
    "question_history",
    "reading_positions",
    "highlights",
    "passages",
)
# Rows for EPUB books only, keyed by book_id.
EPUB_BOOK_TABLES = (
    "epub_books",
    "epub_locations",
    "epub_anchors",
    "epub_contents",
    "epub_page_markers",
    "epub_resources",
)
# Built only on request, so a book may have no rows in these.
OPTIONAL_BOOK_TABLES = ("semantic_jobs", "semantic_vectors")
logger = logging.getLogger(__name__)


def passage_table_name(book_id: str, version: int = PASSAGE_TABLE_VERSION) -> str:
    digest = hashlib.sha256(book_id.encode()).hexdigest()
    return f"book_passages_v{version}_{digest}"


def passage_ranking(table: str) -> str:
    # Section titles count, but less than the passage text itself.
    return f"ORDER BY bm25({table}, 0, 0, 0.25, 1), page, ordinal"


def ranked_passages(db: sqlite3.Connection, table: str, query: str) -> sqlite3.Cursor:
    return db.execute(
        f"SELECT ordinal, page, section, body AS excerpt FROM {table} "
        f"WHERE {table} MATCH ? {passage_ranking(table)}",
        (query,),
    )


def with_context(db: sqlite3.Connection, table: str, hit: dict, ordinal: int) -> dict:
    """Grow a short hit with its neighbours on the same page.

    The hit itself stays the highlight anchor so citations remain precise.
    """
    neighbours = {
        row["ordinal"]: row["body"]
        for row in db.execute(
            f"SELECT ordinal, body FROM {table} WHERE page = ? "
            "AND ordinal BETWEEN ? AND ?",
            (hit["page"], ordinal - 3, ordinal + 3),
        )
    }
    parts = {ordinal: hit["excerpt"]}
    for distance in (1, 2, 3):
        for neighbour in (ordinal - distance, ordinal + distance):
            if sum(map(len, parts.values())) >= CONTEXT_TARGET:
                break
            body = neighbours.get(neighbour)
            if body and sum(map(len, parts.values())) + len(body) <= CONTEXT_LIMIT:
                parts[neighbour] = body
    if len(parts) == 1:
        return hit
    return hit | {
        "excerpt": "\n\n".join(parts[key] for key in sorted(parts)),
        "anchors": [hit["excerpt"]],
    }


def book_passage_table(db: sqlite3.Connection, book_id: str) -> str | None:
    # A separate FTS corpus keeps BM25 statistics local to the selected book.
    # Both the identifier and the rebuild version are controlled here.
    table = passage_table_name(book_id)
    existing = "SELECT 1 FROM sqlite_schema WHERE name = ?"
    if not db.execute(existing, (table,)).fetchone():
        with db:
            db.execute("BEGIN IMMEDIATE")
            if not db.execute(existing, (table,)).fetchone():
                if not db.execute(
                    "SELECT 1 FROM passages WHERE book_id = ? LIMIT 1", (book_id,)
                ).fetchone():
                    return None
                db.execute(
                    f"CREATE VIRTUAL TABLE {table} USING fts5("
                    "page UNINDEXED, ordinal UNINDEXED, section, body, tokenize='porter unicode61')"
                )
                populate_passage_table(db, table, book_id)
                for version in range(1, PASSAGE_TABLE_VERSION):
                    db.execute(
                        f"DROP TABLE IF EXISTS {passage_table_name(book_id, version)}"
                    )
    return table


def populate_passage_table(db: sqlite3.Connection, table: str, book_id: str) -> None:
    book = db.execute("SELECT format FROM books WHERE id = ?", (book_id,)).fetchone()
    running_heads = book is None or book["format"] == "pdf"
    pages = db.execute(
        "SELECT page, section, body FROM passages WHERE book_id = ? ORDER BY page",
        (book_id,),
    )
    db.executemany(
        f"INSERT INTO {table} VALUES (?, ?, ?, ?)",
        (
            (row["page"], position, row["section"], passage)
            for row in pages
            for position, passage in enumerate(
                page_passages(row["body"], running_heads=running_heads)
            )
        ),
    )


OVERVIEW_QUESTION = re.compile(
    r"(?:(?:hi|hello|hey) )?(?:(?:what is (?:this|the) (?:book|pdf|epub) about)"
    r"|(?:summari[sz]e|give me an overview of) (?:this|the) (?:book|pdf|epub))(?: please)?"
)


def is_overview_question(question: str) -> bool:
    return bool(
        OVERVIEW_QUESTION.fullmatch(" ".join(re.findall(r"\w+", question.casefold())))
    )


def evidence_hit(row: sqlite3.Row) -> dict:
    return {"page": row["page"], "section": row["section"], "excerpt": row["excerpt"]}


CURLY_QUOTES = str.maketrans("\u2018\u2019\u201c\u201d", "''\"\"")


def folded_text(text: str) -> str:
    """Text as highlight search compares it: casefolded, one space between words."""
    folded = unicodedata.normalize("NFKC", text).casefold().translate(CURLY_QUOTES)
    return " ".join(folded.replace("\u00ad", "").split())


def add_column(
    db: sqlite3.Connection, table: str, column: str, definition: str
) -> None:
    """Add a column to an existing library, once, under the write lock."""
    exists = f"SELECT 1 FROM pragma_table_info('{table}') WHERE name = '{column}'"
    if not db.execute(exists).fetchone():
        with db:
            db.execute("BEGIN IMMEDIATE")
            if not db.execute(exists).fetchone():
                db.execute(f"ALTER TABLE {table} ADD COLUMN {column} {definition}")


class StaleSemanticIndex(Exception):
    """The index changed while a query was being embedded or ranked."""


def completed_semantic_index(db: sqlite3.Connection, book_id: str) -> tuple | None:
    job = db.execute(
        "SELECT id, fingerprint FROM semantic_jobs "
        "WHERE book_id = ? AND status = 'complete' AND indexed = total",
        (book_id,),
    ).fetchone()
    return tuple(job) if job is not None else None


def fused_ranking(
    db: sqlite3.Connection, table: str, query: str, semantic: list[int]
) -> tuple[list[int], dict[int, int]]:
    """Fuse BM25 and semantic page rankings with reciprocal rank fusion.

    Returns the fused pages and, for each page, the rowid of the passage
    that placed it highest: its BM25 passage when BM25 ranks the page at
    least as high as the semantic ranking does, else its closest passage.
    """
    from backend.embeddings import fuse

    keyword: dict[int, int] = {}
    if query:
        for row in db.execute(
            f"SELECT rowid, page FROM {table} WHERE {table} MATCH ? "
            f"{passage_ranking(table)}",
            (query,),
        ):
            keyword.setdefault(row["page"], row["rowid"])
    pages_by_rowid = dict(db.execute(f"SELECT rowid, page FROM {table}").fetchall())
    meaning: dict[int, int] = {}
    for rowid in semantic:
        page = pages_by_rowid.get(rowid)
        if page is not None:
            meaning.setdefault(page, rowid)
    keyword_rank = {page: rank for rank, page in enumerate(keyword)}
    meaning_rank = {page: rank for rank, page in enumerate(meaning)}
    anchors = {
        page: keyword[page]
        if page in keyword
        and (page not in meaning or keyword_rank[page] <= meaning_rank[page])
        else meaning[page]
        for page in (*keyword, *meaning)
    }
    return fuse(list(keyword), list(meaning)), anchors


def fused_hits(
    db: sqlite3.Connection, table: str, query: str, semantic: list[int]
) -> dict[int, tuple[dict, int]]:
    pages, anchors = fused_ranking(db, table, query, semantic)
    hits = {}
    for page in pages[:5]:
        row = db.execute(
            f"SELECT ordinal, page, section, body AS excerpt FROM {table} "
            "WHERE rowid = ?",
            (anchors[page],),
        ).fetchone()
        hits[page] = (evidence_hit(row), row["ordinal"])
    return hits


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
                CREATE TABLE IF NOT EXISTS book_ocr (
                    book_id TEXT PRIMARY KEY, language TEXT NOT NULL,
                    layout_version INTEGER NOT NULL DEFAULT 0
                );
                CREATE TABLE IF NOT EXISTS ocr_pages (
                    book_id TEXT NOT NULL, page INTEGER NOT NULL, words TEXT NOT NULL,
                    PRIMARY KEY (book_id, page)
                );
                CREATE TABLE IF NOT EXISTS question_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT, book_id TEXT NOT NULL,
                    question TEXT NOT NULL, page INTEGER, engine TEXT NOT NULL,
                    claims TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS reading_positions (
                    book_id TEXT PRIMARY KEY, page INTEGER NOT NULL
                );
                CREATE INDEX IF NOT EXISTS question_history_book
                    ON question_history(book_id, id DESC);
                -- Text the reader saved, with an optional note. `page` is the
                -- physical PDF page or EPUB location; prefix and suffix are
                -- the text around the quote, to place it again when the quote
                -- occurs more than once. `block` is the EPUB block it starts in.
                CREATE TABLE IF NOT EXISTS highlights (
                    id INTEGER PRIMARY KEY AUTOINCREMENT, book_id TEXT NOT NULL,
                    page INTEGER NOT NULL, quote TEXT NOT NULL,
                    prefix TEXT NOT NULL DEFAULT '', suffix TEXT NOT NULL DEFAULT '',
                    note TEXT NOT NULL DEFAULT '', block INTEGER,
                    created TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                );
                CREATE INDEX IF NOT EXISTS highlights_book
                    ON highlights(book_id, page, id);
                CREATE TABLE IF NOT EXISTS app_settings (
                    key TEXT PRIMARY KEY, value TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS semantic_jobs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    book_id TEXT NOT NULL UNIQUE, status TEXT NOT NULL,
                    indexed INTEGER NOT NULL DEFAULT 0, total INTEGER NOT NULL,
                    model TEXT NOT NULL, fingerprint TEXT, error TEXT
                );
                CREATE TABLE IF NOT EXISTS semantic_vectors (
                    book_id TEXT NOT NULL, position INTEGER NOT NULL,
                    page INTEGER NOT NULL, vector BLOB NOT NULL,
                    PRIMARY KEY (book_id, position)
                ) WITHOUT ROWID;
                CREATE VIRTUAL TABLE IF NOT EXISTS passages USING fts5(
                    book_id UNINDEXED, page UNINDEXED, section, body,
                    tokenize='porter unicode61'
                );
                -- EPUB books. Each location is one integer "page" in the
                -- tables above; these keep what the reader and links need.
                CREATE TABLE IF NOT EXISTS epub_books (
                    book_id TEXT PRIMARY KEY, creators TEXT NOT NULL,
                    language TEXT, location_version INTEGER NOT NULL
                );
                CREATE TABLE IF NOT EXISTS epub_locations (
                    book_id TEXT NOT NULL, location INTEGER NOT NULL,
                    linear INTEGER NOT NULL, href TEXT NOT NULL,
                    content TEXT NOT NULL,
                    PRIMARY KEY (book_id, location)
                );
                CREATE TABLE IF NOT EXISTS epub_anchors (
                    book_id TEXT NOT NULL, href TEXT NOT NULL,
                    fragment TEXT NOT NULL, location INTEGER NOT NULL,
                    block INTEGER NOT NULL,
                    PRIMARY KEY (book_id, href, fragment)
                ) WITHOUT ROWID;
                CREATE TABLE IF NOT EXISTS epub_contents (
                    book_id TEXT NOT NULL, position INTEGER NOT NULL,
                    depth INTEGER NOT NULL, title TEXT NOT NULL,
                    location INTEGER, block INTEGER,
                    PRIMARY KEY (book_id, position)
                );
                CREATE TABLE IF NOT EXISTS epub_page_markers (
                    book_id TEXT NOT NULL, position INTEGER NOT NULL,
                    label TEXT NOT NULL, location INTEGER NOT NULL,
                    block INTEGER NOT NULL,
                    PRIMARY KEY (book_id, position)
                );
                CREATE TABLE IF NOT EXISTS epub_resources (
                    book_id TEXT NOT NULL, resource TEXT NOT NULL,
                    path TEXT NOT NULL, media_type TEXT NOT NULL,
                    width INTEGER NOT NULL, height INTEGER NOT NULL,
                    PRIMARY KEY (book_id, resource)
                );
            """)
            add_column(db, "book_ocr", "layout_version", "INTEGER NOT NULL DEFAULT 0")
            add_column(db, "books", "format", "TEXT NOT NULL DEFAULT 'pdf'")
            # Passages shown beside a saved abstention; NULL for other entries.
            add_column(db, "question_history", "related", "TEXT")
            yield db

    def pdf_path(self, book_id: str) -> Path:
        return self.directory / f"{book_id}.pdf"

    def book_path(self, book_id: str, book_format: str) -> Path:
        if book_format not in BOOK_FORMATS:
            raise ValueError(f"Unknown book format {book_format!r}.")
        return self.directory / f"{book_id}.{book_format}"

    def question_history(self, book_id: str) -> list[dict]:
        with self.connect() as db:
            rows = db.execute(
                "SELECT id, question, page, engine, claims, related "
                "FROM question_history WHERE book_id = ? ORDER BY id DESC",
                (book_id,),
            )
            entries = []
            for row in rows:
                entry = dict(row) | {"claims": json.loads(row["claims"])}
                if (related := entry.pop("related")) is not None:
                    entry["related"] = json.loads(related)
                entries.append(entry)
            return entries

    def save_question(self, book_id: str, entry: dict) -> int | None:
        with self.connect() as db, db:
            inserted = db.execute(
                "INSERT INTO question_history "
                "(book_id, question, page, engine, claims, related) "
                "SELECT id, ?, ?, ?, ?, ? FROM books WHERE id = ?",
                (
                    entry["question"],
                    entry["page"],
                    entry["engine"],
                    json.dumps(entry["claims"], ensure_ascii=False),
                    json.dumps(entry["related"], ensure_ascii=False)
                    if entry.get("related") is not None
                    else None,
                    book_id,
                ),
            )
            return inserted.lastrowid if inserted.rowcount else None

    def delete_question(self, book_id: str, entry_id: int) -> bool:
        with self.connect() as db, db:
            return (
                db.execute(
                    "DELETE FROM question_history WHERE book_id = ? AND id = ?",
                    (book_id, entry_id),
                ).rowcount
                > 0
            )

    HIGHLIGHT_COLUMNS = "id, page, quote, prefix, suffix, note, block, created"

    def highlights(self, book_id: str) -> list[dict]:
        """A book's highlights in reading order."""
        with self.connect() as db:
            return [
                dict(row)
                for row in db.execute(
                    f"SELECT {self.HIGHLIGHT_COLUMNS} FROM highlights "
                    "WHERE book_id = ? ORDER BY page, id",
                    (book_id,),
                )
            ]

    def save_highlight(self, book_id: str, highlight: dict) -> dict | None:
        with self.connect() as db, db:
            inserted = db.execute(
                "INSERT INTO highlights "
                "(book_id, page, quote, prefix, suffix, note, block) "
                "SELECT id, ?, ?, ?, ?, ?, ? FROM books WHERE id = ?",
                (
                    highlight["page"],
                    highlight["quote"],
                    highlight.get("prefix", ""),
                    highlight.get("suffix", ""),
                    highlight.get("note", ""),
                    highlight.get("block"),
                    book_id,
                ),
            )
            if not inserted.rowcount:
                return None
            row = db.execute(
                f"SELECT {self.HIGHLIGHT_COLUMNS} FROM highlights WHERE id = ?",
                (inserted.lastrowid,),
            ).fetchone()
            return dict(row)

    def update_highlight_note(
        self, book_id: str, highlight_id: int, note: str
    ) -> dict | None:
        with self.connect() as db, db:
            row = db.execute(
                "UPDATE highlights SET note = ? WHERE book_id = ? AND id = ? "
                f"RETURNING {self.HIGHLIGHT_COLUMNS}",
                (note, book_id, highlight_id),
            ).fetchone()
            return dict(row) if row else None

    def delete_highlight(self, book_id: str, highlight_id: int) -> bool:
        with self.connect() as db, db:
            return (
                db.execute(
                    "DELETE FROM highlights WHERE book_id = ? AND id = ?",
                    (book_id, highlight_id),
                ).rowcount
                > 0
            )

    def search_highlights(self, query: str, limit: int) -> tuple[list[dict], int]:
        """Saved highlights in every book whose quote or note contains the query.

        Plain text: case, Unicode width, curly quotes and runs of whitespace
        are ignored. Results are ordered by book title, then reading order.
        Returns at most `limit` results and the number of all matches.
        """
        needle = folded_text(query)
        if not needle:
            return [], 0
        results = []
        total = 0
        with self.connect() as db:
            rows = db.execute(
                "SELECT highlights.id, highlights.book_id, books.title, books.format, "
                "highlights.page, pages.label, highlights.block, highlights.quote, "
                "highlights.prefix, highlights.suffix, highlights.note FROM highlights "
                "JOIN books ON books.id = highlights.book_id "
                "LEFT JOIN pages ON pages.book_id = highlights.book_id "
                "AND pages.page = highlights.page "
                "ORDER BY books.title, books.id, highlights.page, highlights.id"
            )
            for row in rows:
                in_quote = needle in folded_text(row["quote"])
                in_note = needle in folded_text(row["note"])
                if not (in_quote or in_note):
                    continue
                total += 1
                if len(results) < limit:
                    results.append(
                        dict(row)
                        | {
                            "matched": [
                                field
                                for field, found in (
                                    ("quote", in_quote),
                                    ("note", in_note),
                                )
                                if found
                            ]
                        }
                    )
        return results, total

    def ocr_words(self, book_id: str, page: int) -> list[OcrWord]:
        with self.connect() as db:
            row = db.execute(
                "SELECT words FROM ocr_pages WHERE book_id = ? AND page = ?",
                (book_id, page),
            ).fetchone()
            return json.loads(row["words"]) if row else []

    def author_evidence(self, book_id: str) -> tuple[str, int | None] | None:
        """The author metadata and the first early page or location naming it."""
        with self.connect() as db:
            row = db.execute(
                "SELECT epub_books.creators FROM books JOIN epub_books "
                "ON epub_books.book_id = books.id "
                "WHERE books.id = ? AND books.format = 'epub'",
                (book_id,),
            ).fetchone()
        if row is not None:
            return self.epub_author_evidence(book_id, row["creators"])
        try:
            with self.pdf_path(book_id).open("rb") as source:
                reader = PdfReader(source)
                metadata = reader.metadata
                author = " ".join((metadata.author or "").split()) if metadata else ""
                if not author or author.casefold() in {"unknown", "anonymous", "n/a"}:
                    return None
                # OCR can omit the period after an initial.
                name = re.compile(
                    rf"(?<!\w){re.escape(author.removesuffix('.'))}(?!\w)", re.I
                )
                for number, page in enumerate(reader.pages[:6], start=1):
                    if name.search(" ".join(page.extract_text().split())):
                        return author, number
                with self.connect() as db:
                    for row in db.execute(
                        "SELECT page, body FROM passages WHERE book_id = ? AND page <= 6 "
                        "ORDER BY page",
                        (book_id,),
                    ):
                        if name.search(" ".join(row["body"].split())):
                            return author, row["page"]
                return author, None
        except OSError, PdfReadError:
            return None

    def epub_author_evidence(
        self, book_id: str, stored: str
    ) -> tuple[str, int | None] | None:
        try:
            creators = json.loads(stored)
        except ValueError:
            return None
        names = [
            " ".join(name.split())
            for name in (creators if isinstance(creators, list) else [])
            if isinstance(name, str)
            and name.strip()
            and name.strip().casefold() not in {"unknown", "anonymous", "n/a"}
        ]
        if not names:
            return None
        author = " and ".join(names) if len(names) == 2 else ", ".join(names)
        pattern = re.compile(
            rf"(?<!\w){re.escape(author.removesuffix('.'))}(?!\w)", re.I
        )
        with self.connect() as db:
            for passage in db.execute(
                "SELECT page, body FROM passages WHERE book_id = ? AND page <= 6 "
                "ORDER BY page",
                (book_id,),
            ):
                if pattern.search(" ".join(passage["body"].split())):
                    return author, passage["page"]
        return author, None

    # The last page read, or null for a book that hasn't been opened yet.
    BOOK_COLUMNS = (
        "SELECT books.id, books.title, books.pages, books.format, "
        "reading_positions.page AS last_page "
        "FROM books LEFT JOIN reading_positions ON reading_positions.book_id = books.id"
    )

    def books(self) -> list[dict]:
        with self.connect() as db:
            return [
                dict(row)
                for row in db.execute(f"{self.BOOK_COLUMNS} ORDER BY books.title")
            ]

    def save_position(self, book_id: str, page: int) -> bool:
        with self.connect() as db, db:
            saved = db.execute(
                "INSERT INTO reading_positions (book_id, page) "
                "SELECT id, ? FROM books WHERE id = ? "
                "ON CONFLICT (book_id) DO UPDATE SET page = excluded.page",
                (page, book_id),
            )
            return saved.rowcount > 0

    def rename_book(self, book_id: str, title: str) -> bool:
        with self.connect() as db, db:
            return (
                db.execute(
                    "UPDATE books SET title = ? WHERE id = ?", (title, book_id)
                ).rowcount
                > 0
            )

    def delete_book(self, book_id: str) -> bool:
        """Remove a book, its file and everything derived from it.

        The file is renamed aside inside the database transaction. If anything
        fails before the commit, it is renamed back and the book stays whole.
        If only the final removal of the renamed file fails, the book is gone
        and remove_deleted_files() clears the file on the next start.
        """
        moved = False
        with self.connect() as db:
            with db:
                db.execute("BEGIN IMMEDIATE")
                row = db.execute(
                    "SELECT format FROM books WHERE id = ?", (book_id,)
                ).fetchone()
                if row is None:
                    return False
                original = self.book_path(book_id, row["format"])
                aside = original.with_name(f"{original.name}.deleted")
                try:
                    # Fails while another program holds the file open on
                    # Windows, before any row has been removed.
                    if original.exists():
                        original.replace(aside)
                        moved = True
                    # Removing the job also stops a running build from saving
                    # another batch for this book.
                    for table in BOOK_TABLES + EPUB_BOOK_TABLES + OPTIONAL_BOOK_TABLES:
                        db.execute(f"DELETE FROM {table} WHERE book_id = ?", (book_id,))
                    for version in range(1, PASSAGE_TABLE_VERSION + 1):
                        db.execute(
                            f"DROP TABLE IF EXISTS {passage_table_name(book_id, version)}"
                        )
                    db.execute("DELETE FROM books WHERE id = ?", (book_id,))
                    db.commit()
                except BaseException:
                    if moved:
                        try:
                            aside.replace(original)
                        except OSError:
                            logger.exception(
                                "Could not restore %s; recovery will retry.", aside
                            )
                    raise
            self.recover_deleted_file(db, aside, book_id)
        return True

    def recover_deleted_file(
        self, db: sqlite3.Connection, aside: Path, book_id: str
    ) -> None:
        original = aside.with_name(aside.name.removesuffix(".deleted"))
        try:
            with db:
                db.execute("BEGIN IMMEDIATE")
                present = db.execute(
                    "SELECT 1 FROM books WHERE id = ?", (book_id,)
                ).fetchone()
                if present and not original.exists() and aside.exists():
                    aside.replace(original)
                else:
                    aside.unlink(missing_ok=True)
        except OSError, sqlite3.OperationalError:
            logger.warning(
                "Could not clean up %s; recovery will retry on restart.", aside
            )

    def remove_deleted_files(self) -> None:
        """Finish deletions that were interrupted after renaming a file aside."""
        if not self.directory.is_dir():
            return
        for aside in self.directory.glob("*.deleted"):
            if aside.is_file() and (match := DELETED_FILE.fullmatch(aside.name)):
                with self.connect() as db:
                    self.recover_deleted_file(db, aside, match.group(1))

    def book(self, book_id: str) -> dict | None:
        with self.connect() as db:
            row = db.execute(
                f"{self.BOOK_COLUMNS} WHERE books.id = ?", (book_id,)
            ).fetchone()
            if row is None:
                return None
            book: dict = dict(row) | {
                "labels": [
                    r[0]
                    for r in db.execute(
                        "SELECT label FROM pages WHERE book_id = ? ORDER BY page",
                        (book_id,),
                    )
                ]
            }
            if book["format"] == "epub":
                book |= self.epub_navigation(db, book_id, row["pages"])
            return book

    @staticmethod
    def epub_navigation(db: sqlite3.Connection, book_id: str, locations: int) -> dict:
        """Contents entries and authors of an EPUB, as the reader shows them.

        Entries whose target is missing or outside the book are left out;
        their titles stay in the search index.
        """
        creators = db.execute(
            "SELECT creators FROM epub_books WHERE book_id = ?", (book_id,)
        ).fetchone()
        try:
            names = json.loads(creators["creators"]) if creators else []
        except ValueError:
            names = []
        return {
            "creators": [
                name for name in names if isinstance(name, str) and name.strip()
            ]
            if isinstance(names, list)
            else [],
            "contents": [
                {
                    "title": entry["title"],
                    "depth": min(entry["depth"], 2),
                    "location": entry["location"],
                    "block": entry["block"],
                }
                for entry in db.execute(
                    "SELECT depth, title, location, block FROM epub_contents "
                    "WHERE book_id = ? AND location BETWEEN 1 AND ? "
                    "AND block >= 0 ORDER BY position",
                    (book_id, locations),
                )
                if entry["title"].strip()
            ],
            # Publisher page labels in reading order. Labels are the book's
            # own text: they may be Roman numerals, skip numbers or repeat.
            "page_markers": [
                {
                    "label": label,
                    "location": marker["location"],
                    "block": marker["block"],
                }
                for marker in db.execute(
                    "SELECT label, location, block FROM epub_page_markers "
                    "WHERE book_id = ? AND location BETWEEN 1 AND ? AND block >= 0 "
                    "ORDER BY location, block, position",
                    (book_id, locations),
                )
                if 0
                < len(label := " ".join(marker["label"].split()))
                <= MAX_MARKER_LABEL
            ],
        }

    def epub_location(self, book_id: str, location: int) -> dict | None:
        """One EPUB location, rebuilt through the content boundary.

        Returns the blocks and the size of each image they use, so the
        reader can reserve space before the image arrives.
        """
        with self.connect() as db:
            row = db.execute(
                "SELECT epub_locations.linear, epub_locations.content, books.pages "
                "FROM epub_locations JOIN books ON books.id = epub_locations.book_id "
                "WHERE epub_locations.book_id = ? AND epub_locations.location = ? "
                "AND books.format = 'epub'",
                (book_id, location),
            ).fetchone()
            if row is None:
                return None
            sizes = {
                resource["resource"]: (resource["width"], resource["height"])
                for resource in db.execute(
                    "SELECT resource, width, height FROM epub_resources "
                    "WHERE book_id = ? AND width BETWEEN 1 AND ? "
                    "AND height BETWEEN 1 AND ? AND width * height <= ?",
                    (book_id, MAX_IMAGE_SIDE, MAX_IMAGE_SIDE, MAX_IMAGE_PIXELS),
                )
            }
        try:
            stored = json.loads(row["content"])
        except ValueError, RecursionError:
            logger.warning(
                "Stored EPUB location %s of %s is unreadable.", location, book_id
            )
            stored = []
        cleaner = ContentCleaner(row["pages"], sizes)
        blocks, indices = [], []
        for index, value in enumerate(stored if isinstance(stored, list) else []):
            if (block := cleaner.block(value, 0)) is not None:
                blocks.append(block)
                indices.append(index)
        return {
            "location": location,
            "linear": bool(row["linear"]),
            "blocks": blocks,
            "block_indices": indices,
            "resources": {
                resource: {"width": sizes[resource][0], "height": sizes[resource][1]}
                for resource in cleaner.used
            },
        }

    def epub_resource(self, book_id: str, resource: str) -> tuple[bytes, str] | None:
        """An image of an EPUB book, read in place and checked again.

        Only images validated at import have a resource id. The bytes are
        read from the saved original and must still be the same type and
        size, so a replaced or corrupted file cannot change what is served.
        """
        if not RESOURCE_ID.fullmatch(resource):
            return None
        with self.connect() as db:
            row = db.execute(
                "SELECT epub_resources.path, epub_resources.media_type, "
                "epub_resources.width, epub_resources.height "
                "FROM epub_resources JOIN books ON books.id = epub_resources.book_id "
                "WHERE epub_resources.book_id = ? AND epub_resources.resource = ? "
                "AND books.format = 'epub'",
                (book_id, resource),
            ).fetchone()
        if row is None or row["media_type"] not in IMAGE_TYPES:
            return None
        try:
            archive = Archive(self.book_path(book_id, "epub"))
            try:
                data = archive.read(row["path"], MAX_IMAGE_BYTES)
            finally:
                archive.close()
        except EpubError, OSError:
            logger.warning("Could not read image %s of book %s.", resource, book_id)
            return None
        if raster_image(data) != (row["media_type"], row["width"], row["height"]):
            logger.warning(
                "Image %s of book %s changed since import.", resource, book_id
            )
            return None
        return data, row["media_type"]

    def import_book_events(
        self, stream: BinaryIO, filename: str, *, allow_epub: bool = True
    ) -> Iterator[dict]:
        """Import a PDF or EPUB, chosen from the upload's bytes, not its name."""
        head = stream.read(8)
        stream.seek(0)
        if looks_like_epub(head):
            if not allow_epub:
                raise ValueError(
                    "EPUB import is not available yet. Import a PDF for now."
                )
            yield from self.import_epub_events(stream, filename)
        else:
            yield from self.import_pdf_events(stream, filename)

    def import_book(
        self, stream: BinaryIO, filename: str, *, allow_epub: bool = True
    ) -> dict:
        for event in self.import_book_events(stream, filename, allow_epub=allow_epub):
            if event["type"] == "complete":
                return event["book"]
        raise RuntimeError("The import finished without a book.")

    def remove_unsaved_file(self, destination: Path, book_id: str) -> None:
        """Remove a file written by an import whose save rolled back."""
        try:
            # Another import may have committed after our rollback.
            with self.connect() as db, db:
                db.execute("BEGIN IMMEDIATE")
                if not db.execute(
                    "SELECT 1 FROM books WHERE id = ?", (book_id,)
                ).fetchone():
                    destination.unlink(missing_ok=True)
        except OSError, sqlite3.Error:
            logger.exception("Could not clean up the failed import.")

    def import_epub(self, stream: BinaryIO, filename: str) -> dict:
        for event in self.import_epub_events(stream, filename):
            if event["type"] == "complete":
                return event["book"]
        raise RuntimeError("The EPUB import finished without a book.")

    def import_epub_events(self, stream: BinaryIO, filename: str) -> Iterator[dict]:
        """Import a reflowable EPUB as numbered locations.

        Progress events are {"type": "progress", "unit": "sections", ...}:
        one step per spine file. The whole book is read and validated before
        anything is saved, and identical bytes reuse the saved locations.
        """
        self.directory.mkdir(parents=True, exist_ok=True)
        with NamedTemporaryFile(
            dir=self.directory, suffix=".epub", delete_on_close=False
        ) as upload:
            copyfileobj(stream, upload)
            upload.flush()
            with open(upload.name, "rb") as source:
                book_id = hashlib.file_digest(source, "sha256").hexdigest()
            if existing := self.book(book_id):
                yield {"type": "complete", "book": existing}
                return

            # Reopened by name, as for PDFs, so Windows can share the file.
            reader = EpubReader(upload.name)
            try:
                yield {
                    "type": "progress",
                    "unit": "sections",
                    "processed": 0,
                    "total": reader.total,
                }
                for processed in reader.read_documents():
                    yield {
                        "type": "progress",
                        "unit": "sections",
                        "processed": processed,
                        "total": reader.total,
                    }
                parsed = reader.finish()
            finally:
                reader.close()
            title = parsed.title or Path(filename).stem or "Untitled EPUB"

            yield {"type": "saving"}
            destination = self.book_path(book_id, "epub")
            copied = False
            try:
                with self.connect() as db, db:
                    db.execute("BEGIN IMMEDIATE")
                    # A concurrent import of the same bytes may have won.
                    if not db.execute(
                        "SELECT 1 FROM books WHERE id = ?", (book_id,)
                    ).fetchone():
                        self.save_epub(db, book_id, title, parsed)
                        upload.seek(0)
                        # Written inside the transaction, so a failed save
                        # must not leave an EPUB without its book row.
                        copied = True
                        with destination.open("wb") as output:
                            copyfileobj(upload, output)
            except BaseException:
                if copied:
                    self.remove_unsaved_file(destination, book_id)
                raise
            book = self.book(book_id)
            if book is None:
                raise RuntimeError("The EPUB was saved but could not be read back.")
            yield {"type": "complete", "book": book}

    @staticmethod
    def save_epub(
        db: sqlite3.Connection, book_id: str, title: str, parsed: EpubBook
    ) -> None:
        locations = parsed.locations
        db.execute(
            "INSERT INTO books (id, title, pages, format) VALUES (?, ?, ?, 'epub')",
            (book_id, title, len(locations)),
        )
        db.executemany(
            "INSERT INTO pages VALUES (?, ?, NULL)",
            ((book_id, number) for number in range(1, len(locations) + 1)),
        )
        db.executemany(
            "INSERT INTO passages VALUES (?, ?, ?, ?)",
            (
                (book_id, number, location.section, location.text)
                for number, location in enumerate(locations, start=1)
                if location.text.strip()
            ),
        )
        db.execute(
            "INSERT INTO epub_books VALUES (?, ?, ?, ?)",
            (
                book_id,
                json.dumps(parsed.creators, ensure_ascii=False),
                parsed.language,
                LOCATION_VERSION,
            ),
        )
        db.executemany(
            "INSERT INTO epub_locations VALUES (?, ?, ?, ?, ?)",
            (
                (
                    book_id,
                    number,
                    int(location.linear),
                    location.href,
                    json.dumps(location.blocks, ensure_ascii=False),
                )
                for number, location in enumerate(locations, start=1)
            ),
        )
        db.executemany(
            "INSERT INTO epub_anchors VALUES (?, ?, ?, ?, ?)",
            ((book_id, *anchor) for anchor in parsed.anchors),
        )
        db.executemany(
            "INSERT INTO epub_contents VALUES (?, ?, ?, ?, ?, ?)",
            (
                (book_id, position, *entry)
                for position, entry in enumerate(parsed.contents)
            ),
        )
        db.executemany(
            "INSERT INTO epub_page_markers VALUES (?, ?, ?, ?, ?)",
            (
                (book_id, position, *marker)
                for position, marker in enumerate(parsed.page_markers)
            ),
        )
        db.executemany(
            "INSERT INTO epub_resources VALUES (?, ?, ?, ?, ?, ?)",
            ((book_id, *resource) for resource in parsed.resources),
        )

    def import_pdf(self, stream: BinaryIO, filename: str) -> dict:
        for event in self.import_pdf_events(stream, filename):
            if event["type"] == "complete":
                return event["book"]
        raise RuntimeError("The PDF import finished without a book.")

    def import_pdf_events(self, stream: BinaryIO, filename: str) -> Iterator[dict]:
        self.directory.mkdir(parents=True, exist_ok=True)
        with (
            # pypdf and PDFium reopen the upload by name, which Windows only
            # allows when the file is not opened with delete-on-close.
            NamedTemporaryFile(
                dir=self.directory, suffix=".pdf", delete_on_close=False
            ) as upload,
            ExitStack() as cleanup,
        ):
            copyfileobj(stream, upload)
            upload.flush()
            upload.seek(0)
            with open(upload.name, "rb") as source:
                book_id = hashlib.file_digest(source, "sha256").hexdigest()
            executable = which("tesseract")
            language = os.environ.get("FOLIOTRACE_OCR_LANGUAGE", "eng")
            existing = self.book(book_id)
            with self.connect() as db:
                indexed = db.execute(
                    "SELECT 1 FROM book_ocr WHERE book_id = ? AND language = ? "
                    "AND layout_version = ?",
                    (book_id, language, OCR_LAYOUT_VERSION),
                ).fetchone()
            if existing and (not executable or indexed):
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
            ocr_pages = []
            section = ""
            ocr = None
            yield {"type": "pages", "processed": 0, "total": page_count}
            for number, page in enumerate(reader.pages, start=1):
                section = sections.get(number, section)
                if number not in reference_pages:
                    body = page.extract_text(extraction_mode="layout").strip()
                    if not has_searchable_text(body):
                        if executable:
                            if ocr is None:
                                ocr = PdfOcr(upload.name, executable, language)
                                cleanup.callback(ocr.close)
                            result = ocr.read_page(number)
                            body = result.text
                            if result.words:
                                ocr_pages.append(
                                    (book_id, number, json.dumps(result.words))
                                )
                        else:
                            body = ""
                    if body:
                        passages.append((book_id, number, section, body))
                yield {"type": "pages", "processed": number, "total": page_count}
            if not passages:
                if not executable:
                    raise ValueError(
                        "This PDF has no searchable text. Install Tesseract to import scans."
                    )
                raise ValueError("This PDF has no text that Tesseract could recognize.")

            yield {"type": "saving"}
            destination = self.pdf_path(book_id)
            copied = False
            try:
                with self.connect() as db, db:
                    db.execute("BEGIN IMMEDIATE")
                    saved = db.execute(
                        "SELECT title FROM books WHERE id = ?", (book_id,)
                    ).fetchone()
                    if not saved:
                        db.execute(
                            "INSERT INTO books (id, title, pages, format) "
                            "VALUES (?, ?, ?, 'pdf')",
                            (book_id, title, page_count),
                        )
                        db.executemany(
                            "INSERT INTO pages VALUES (?, ?, ?)",
                            (
                                (book_id, number, label)
                                for number, label in enumerate(labels, start=1)
                            ),
                        )
                        upload.seek(0)
                        # Written inside the transaction, so a failed save
                        # must not leave a PDF without its book row.
                        copied = True
                        with destination.open("wb") as output:
                            copyfileobj(upload, output)
                    else:
                        title = saved["title"]
                    if not saved or executable:
                        old_job = db.execute(
                            "SELECT id, status, model FROM semantic_jobs WHERE book_id = ?",
                            (book_id,),
                        ).fetchone()
                        changed = (
                            old_job is not None
                            and [
                                tuple(row)
                                for row in db.execute(
                                    "SELECT book_id, page, section, body FROM passages "
                                    "WHERE book_id = ? ORDER BY page",
                                    (book_id,),
                                )
                            ]
                            != passages
                        )
                        db.execute("DELETE FROM passages WHERE book_id = ?", (book_id,))
                        db.executemany(
                            "INSERT INTO passages VALUES (?, ?, ?, ?)", passages
                        )
                        table = passage_table_name(book_id)
                        if db.execute(
                            "SELECT 1 FROM sqlite_schema WHERE name = ?", (table,)
                        ).fetchone():
                            db.execute(f"DELETE FROM {table}")
                            populate_passage_table(db, table, book_id)
                        if changed:
                            assert old_job is not None
                            db.execute(
                                "DELETE FROM semantic_jobs WHERE id = ?",
                                (old_job["id"],),
                            )
                            db.execute(
                                "DELETE FROM semantic_vectors WHERE book_id = ?",
                                (book_id,),
                            )
                            total = (
                                db.execute(f"SELECT count(*) FROM {table}").fetchone()[
                                    0
                                ]
                                if db.execute(
                                    "SELECT 1 FROM sqlite_schema WHERE name = ?",
                                    (table,),
                                ).fetchone()
                                else 0
                            )
                            status = (
                                "queued"
                                if old_job["status"] in ("running", "queued")
                                else "paused"
                            )
                            db.execute(
                                "INSERT INTO semantic_jobs (book_id, status, total, model) "
                                "VALUES (?, ?, ?, ?)",
                                (book_id, status, total, old_job["model"]),
                            )
                        if executable:
                            db.execute(
                                "DELETE FROM ocr_pages WHERE book_id = ?", (book_id,)
                            )
                            db.executemany(
                                "INSERT INTO ocr_pages VALUES (?, ?, ?)", ocr_pages
                            )
                            db.execute(
                                "INSERT OR REPLACE INTO book_ocr VALUES (?, ?, ?)",
                                (book_id, language, OCR_LAYOUT_VERSION),
                            )
            except BaseException:
                if copied:
                    self.remove_unsaved_file(destination, book_id)
                raise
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
        self,
        book_id: str,
        question: str,
        *,
        full_text: bool = False,
        semantic: tuple[list[int], tuple[int, str]] | None = None,
    ) -> list[dict]:
        """Up to five evidence pages, each anchored on its best passage.

        With `semantic`, the passage rowid ranking and its index identity,
        the BM25 and semantic page rankings are fused as in the retrieval
        evaluator. Each page keeps the passage that ranked it highest.
        """
        if is_overview_question(question):
            with self.connect() as db:
                table = book_passage_table(db, book_id)
                if table is None:
                    return []
                return [
                    dict(row)
                    for row in db.execute(
                        f"SELECT page, section, body AS excerpt FROM {table} "
                        "WHERE lower(trim(section)) IN ('preface', 'introduction', 'overview') "
                        "AND length(trim(body)) >= 80 ORDER BY page, ordinal LIMIT 5"
                    )
                ]
        if not question_terms(question):
            return []
        with self.connect() as db:
            table = book_passage_table(db, book_id)
            if semantic is not None:
                # Check the job in the same read snapshot as its indexed passages.
                db.execute("BEGIN")
                if (
                    table is None
                    or completed_semantic_index(db, book_id) != semantic[1]
                ):
                    raise StaleSemanticIndex
            if table is None:
                return []
            query = book_query(db, table, question)
            ranking = passage_ranking(table)
            hits = {}
            if semantic is None:
                for row in ranked_passages(db, table, query):
                    if row["page"] not in hits:
                        hits[row["page"]] = (evidence_hit(row), row["ordinal"])
                    if len(hits) == 5:
                        break
            else:
                hits = fused_hits(db, table, query, semantic[0])
            hits = {
                page: with_context(db, table, hit, ordinal)
                for page, (hit, ordinal) in hits.items()
            }

            if full_text and hits and query and EXCEPTION_QUESTION.search(question):
                placeholders = ", ".join("?" for _ in hits)
                seen = set()
                for page, example in db.execute(
                    f"SELECT page, body FROM {table} WHERE {table} MATCH ? "
                    f"AND page IN ({placeholders}) {ranking}",
                    (f'({query}) AND body: "traceback"', *hits),
                ):
                    if page in seen:
                        continue
                    seen.add(page)
                    passage = hits[page]
                    if example not in passage["excerpt"]:
                        passage["anchors"] = [
                            *passage.get("anchors", [passage["excerpt"]]),
                            example,
                        ]
                        passage["excerpt"] += "\n\n" + example
            return list(hits.values())

    def ranked_pages(self, book_id: str, question: str) -> list[int]:
        """Return the full BM25 page ranking used by ordinary keyword queries."""
        if not question_terms(question):
            return []
        with self.connect() as db:
            table = book_passage_table(db, book_id)
            if table is None:
                return []
            query = book_query(db, table, question)
            pages = (row["page"] for row in ranked_passages(db, table, query))
            return list(dict.fromkeys(pages))

    def pages_with_terms(
        self, book_id: str, terms: list[str], first: int, last: int
    ) -> list[str]:
        """Return terms matched by the index across the selected page range."""
        with self.connect() as db:
            table = book_passage_table(db, book_id)
            if table is None:
                return []
            return [
                term
                for term in terms
                if db.execute(
                    f"SELECT 1 FROM {table} WHERE {table} MATCH ? "
                    "AND page BETWEEN ? AND ? LIMIT 1",
                    (f'"{term}"', first, last),
                ).fetchone()
            ]

    def page_frequencies(
        self, book_id: str, terms: list[str]
    ) -> tuple[int, dict[str, int]]:
        """Count the indexed pages, and the pages each term occurs on."""
        with self.connect() as db:
            table = book_passage_table(db, book_id)
            if table is None:
                return 0, dict.fromkeys(terms, 0)
            total = db.execute(f"SELECT count(DISTINCT page) FROM {table}").fetchone()[
                0
            ]
            return total, {
                term: db.execute(
                    f"SELECT count(DISTINCT page) FROM {table} WHERE {table} MATCH ?",
                    (f'"{term}"',),
                ).fetchone()[0]
                for term in terms
            }

    def find(self, book_id: str, text: str) -> dict:
        """List passages containing the words in reading order."""
        query = find_query(text)
        if not query:
            return {"total": 0, "results": []}
        with self.connect() as db:
            table = book_passage_table(db, book_id)
            if table is None:
                return {"total": 0, "results": []}
            total = db.execute(
                f"SELECT count(*) FROM {table} WHERE {table} MATCH ?", (query,)
            ).fetchone()[0]
            rows = db.execute(
                f"SELECT page, section, body, snippet({table}, 3, ?, ?, '…', 24) "
                f"AS snippet FROM {table} WHERE {table} MATCH ? "
                "ORDER BY page, ordinal LIMIT ?",
                (MATCH_START, MATCH_END, query, FIND_LIMIT),
            )
            return {
                "total": total,
                "results": [
                    {
                        "page": row["page"],
                        "section": row["section"],
                        "passage": row["body"],
                        "snippet": row["snippet"],
                    }
                    for row in rows
                ],
            }

    def search_page(self, book_id: str, page: int, question: str) -> list[dict]:
        query = passage_query(question)
        with self.connect() as db:
            table = book_passage_table(db, book_id)
            if table is None:
                return []
            select = f"SELECT ordinal, page, section, body AS excerpt FROM {table}"
            ranked = (
                db.execute(
                    f"{select} WHERE {table} MATCH ? AND page = ? "
                    f"ORDER BY bm25({table}, 0, 0, 0.25, 1), ordinal LIMIT 5",
                    (query, page),
                ).fetchall()
                if query
                else []
            )
            # Fill the remaining slots with page text for deictic questions
            # such as "Explain this example", which may have no keyword hits.
            ordered = db.execute(
                f"{select} WHERE page = ? ORDER BY ordinal LIMIT 5", (page,)
            )
            selected = {row["ordinal"]: row for row in [*ranked, *ordered]}
            ordinals = sorted(list(selected)[:5])
            passages: list[dict] = []
            previous = -2
            for ordinal in ordinals:
                row = selected[ordinal]
                excerpt = row["excerpt"]
                # Keep adjacent fragments in reading order so split headings
                # and OCR lines can be understood together.
                if (
                    ordinal == previous + 1
                    and len(passages[-1]["excerpt"]) + len(excerpt) <= 1500
                ):
                    passages[-1]["excerpt"] += "\n\n" + excerpt
                else:
                    passages.append(
                        {"page": page, "section": row["section"], "excerpt": excerpt}
                    )
                previous = ordinal
            return passages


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
