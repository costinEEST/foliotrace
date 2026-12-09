"""Back up a Foliotrace library to one ZIP file, check it, and restore it.

    uv run --locked python -m backend.backup create BACKUP.zip [--from DIR]
    uv run --locked python -m backend.backup verify BACKUP.zip
    uv run --locked python -m backend.backup restore BACKUP.zip --to NEW_DIR

The archive holds a snapshot of the whole SQLite database (saved answers,
highlights and notes, reading positions, settings, page text, OCR and
semantic indexes) and the original PDF and EPUB files it lists. A backup can
be taken while the app is running. Restore only writes a directory that
doesn't exist yet, and only after the whole archive has been checked.
"""

import argparse
import ctypes
import errno
import hashlib
import json
import os
import re
import shutil
import sqlite3
import stat
import sys
import zipfile
import zlib
from collections.abc import Callable
from contextlib import closing
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from tempfile import TemporaryDirectory, mkdtemp, mkstemp
from typing import IO, NoReturn

ROOT = Path(__file__).resolve().parents[1]

ARCHIVE_KIND = "foliotrace-library-backup"
# The ZIP layout and manifest. Database compatibility is checked separately,
# by check_schema below.
ARCHIVE_VERSION = 1
MANIFEST = "manifest.json"
DATABASE = "library.sqlite3"
BOOK_MEMBER = re.compile(r"books/([0-9a-f]{64})\.(pdf|epub)")
BOOK_ID = re.compile(r"[0-9a-f]{64}")
BOOK_FORMATS = ("pdf", "epub")
MAX_MANIFEST_BYTES = 64 * 1024 * 1024
CHUNK = 1024 * 1024

# What a restored database needs for the app to open it. Older libraries
# may lack later tables and columns; the app adds those when it starts.
REQUIRED_COLUMNS = {"id", "title", "pages"}
OPTIONAL_COLUMNS = {
    "pages": "book_id page label",
    "book_ocr": "book_id language",
    "ocr_pages": "book_id page words",
    "question_history": "id book_id question page engine claims",
    "reading_positions": "book_id page",
    "highlights": "id book_id page quote prefix suffix note block created",
    "app_settings": "key value",
    "passages": "book_id page section body",
    "semantic_jobs": "id book_id status indexed total model fingerprint error",
    "semantic_vectors": "book_id position page vector",
    "epub_books": "book_id creators language location_version",
    "epub_locations": "book_id location linear href content",
    "epub_anchors": "book_id href fragment location block",
    "epub_contents": "book_id position depth title location block",
    "epub_page_markers": "book_id position label location block",
    "epub_resources": "book_id resource path media_type width height",
}
# Counted in the manifest so a restore can be checked at a glance.
COUNTED_TABLES = {
    "highlights": "highlights",
    "answers": "question_history",
    "positions": "reading_positions",
}


class BackupError(Exception):
    """A backup or restore that can't go ahead, with a reason for the user."""


@dataclass
class Book:
    id: str
    format: str
    title: str
    size: int = 0

    @property
    def file_name(self) -> str:
        return f"{self.id}.{self.format}"

    @property
    def member(self) -> str:
        return f"books/{self.file_name}"


@dataclass
class Checked:
    """What an archive holds, after every check passed."""

    manifest: dict
    books: list[Book]

    def summary(self) -> str:
        counts = self.manifest["counts"]
        formats = [book.format for book in self.books]
        size = self.manifest["database"]["size"] + sum(b.size for b in self.books)
        return (
            f"{count(len(self.books), 'book')} ({formats.count('pdf')} PDF, "
            f"{formats.count('epub')} EPUB), {count(counts['highlights'], 'highlight')}, "
            f"{count(counts['answers'], 'saved answer')}, "
            f"{count(counts['positions'], 'reading position')}, "
            f"{size / 1_000_000:.1f} MB"
        )


def count(number: int, noun: str) -> str:
    return f"{number} {noun}{'' if number == 1 else 's'}"


def default_library() -> Path:
    return Path(os.environ.get("FOLIOTRACE_DATA", ROOT / ".foliotrace"))


def sha256_file(path: Path) -> str:
    with path.open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest()


def read_only(path: Path) -> sqlite3.Connection:
    """Open a database without creating, migrating or rolling it back."""
    db = sqlite3.connect(f"{path.resolve().as_uri()}?mode=ro", uri=True)
    db.row_factory = sqlite3.Row
    return db


def table_columns(db: sqlite3.Connection, table: str) -> set[str]:
    return {row["name"] for row in db.execute(f"PRAGMA table_info({table})")}


def snapshot_books(db: sqlite3.Connection) -> list[Book]:
    columns = table_columns(db, "books")
    missing = REQUIRED_COLUMNS - columns
    if missing:
        raise BackupError(
            f"The library database has no book catalog it can use "
            f"(missing {', '.join(sorted(missing))})."
        )
    book_format = "format" if "format" in columns else "'pdf'"
    books = []
    for row in db.execute(
        f"SELECT id, {book_format} AS format, title, pages FROM books ORDER BY id"
    ):
        book = Book(row["id"], row["format"], row["title"])
        if type(row["pages"]) is not int or row["pages"] < 1:
            raise BackupError("The library lists a book with an invalid page count.")
        if not isinstance(book.id, str) or not BOOK_ID.fullmatch(book.id):
            raise BackupError(
                f"The library lists a book with an unknown ID: {book.id!r}."
            )
        if book.format not in BOOK_FORMATS:
            raise BackupError(f"Book {book.id} has an unknown format: {book.format!r}.")
        if not isinstance(book.title, str):
            raise BackupError(f"Book {book.id} has no readable title.")
        books.append(book)
    if len({book.id for book in books}) != len(books):
        raise BackupError("The library lists a book twice.")
    return books


def check_schema(db: sqlite3.Connection) -> None:
    objects = {
        row["name"]: row["type"]
        for row in db.execute("SELECT name, type FROM sqlite_schema")
    }
    if objects.get("books") != "table":
        raise BackupError("The database has no usable books table.")
    for name, columns in OPTIONAL_COLUMNS.items():
        if name not in objects:
            continue
        if objects[name] != "table" or not set(columns.split()) <= table_columns(
            db, name
        ):
            raise BackupError(f"The database has an incompatible {name} table.")


def snapshot_counts(db: sqlite3.Connection) -> dict[str, int]:
    tables = {
        row["name"]
        for row in db.execute("SELECT name FROM sqlite_master WHERE type = 'table'")
    }
    return {
        key: db.execute(f"SELECT count(*) FROM {table}").fetchone()[0]
        if table in tables
        else 0
        for key, table in COUNTED_TABLES.items()
    }


def snapshot_database(source: Path, destination: Path) -> None:
    """Copy a consistent state of the database, even while the app writes to it."""
    with (
        closing(read_only(source)) as live,
        closing(sqlite3.connect(destination)) as copy,
    ):
        live.backup(copy)


def copy_and_hash(
    source: IO[bytes], output: IO[bytes], limit: int | None = None
) -> tuple[int, str]:
    digest = hashlib.sha256()
    size = 0
    while chunk := source.read(CHUNK):
        size += len(chunk)
        if limit is not None and size > limit:
            raise BackupError("is larger than the backup says.")
        digest.update(chunk)
        output.write(chunk)
    return size, digest.hexdigest()


def rename_exclusive(staged: Path, destination: Path) -> None:
    """Atomically publish a sibling path, including directories, without clobbering."""
    if os.name == "nt":
        # Windows rename already fails if the destination exists.
        os.rename(staged, destination)
        return
    try:
        libc = ctypes.CDLL(None, use_errno=True)
        source = os.fsencode(staged)
        target = os.fsencode(destination)
        if sys.platform == "darwin":
            rename = libc.renamex_np
            rename.argtypes = [ctypes.c_char_p, ctypes.c_char_p, ctypes.c_uint]
            result = rename(source, target, 4)  # RENAME_EXCL
        elif sys.platform == "linux":
            rename = libc.renameat2
            rename.argtypes = [
                ctypes.c_int,
                ctypes.c_char_p,
                ctypes.c_int,
                ctypes.c_char_p,
                ctypes.c_uint,
            ]
            result = rename(-100, source, -100, target, 1)  # AT_FDCWD, RENAME_NOREPLACE
        else:
            raise AttributeError
    except AttributeError:
        raise BackupError("Safe publication is unavailable on this system.") from None
    if result != 0:
        code = ctypes.get_errno()
        raise OSError(code, os.strerror(code), str(destination))


def publish_file(staged: Path, destination: Path) -> None:
    """Publish a finished archive without replacing a file that appeared."""
    try:
        try:
            os.link(staged, destination)
        except FileExistsError:
            raise
        except OSError:
            rename_exclusive(staged, destination)
        else:
            staged.unlink()
    except FileExistsError:
        raise BackupError(
            f"{destination} already exists. Choose another name."
        ) from None


def create_backup(
    library: Path,
    output: Path,
    *,
    after_snapshot: Callable[[], None] | None = None,
) -> Checked:
    """Write a backup of `library` to `output`, which must not exist."""
    database = library / DATABASE
    if not database.is_file():
        raise BackupError(f"No Foliotrace library was found in {library}.")
    if output.exists():
        raise BackupError(f"{output} already exists. Choose another name.")
    if not output.parent.is_dir():
        raise BackupError(f"The folder {output.parent} doesn't exist.")

    with TemporaryDirectory(prefix="foliotrace-backup-") as scratch:
        snapshot = Path(scratch) / DATABASE
        try:
            snapshot_database(database, snapshot)
        except sqlite3.Error as error:
            raise BackupError(
                f"The library database couldn't be read: {error}."
            ) from None
        with closing(read_only(snapshot)) as db:
            check_schema(db)
            books = snapshot_books(db)
            counts = snapshot_counts(db)
        if after_snapshot:
            after_snapshot()

        handle, name = mkstemp(
            dir=output.parent, prefix=f".{output.name}.", suffix=".partial"
        )
        staged_path = Path(name)
        try:
            with open(handle, "wb") as staged:
                manifest = write_archive(staged, snapshot, library, books, counts)
                staged.flush()
                os.fsync(staged.fileno())
            publish_file(staged_path, output)
        except BaseException:
            staged_path.unlink(missing_ok=True)
            raise
    return Checked(manifest, books)


def write_archive(
    staged: IO[bytes],
    snapshot: Path,
    library: Path,
    books: list[Book],
    counts: dict[str, int],
) -> dict:
    """Write the database, books and manifest; return the manifest."""
    with zipfile.ZipFile(staged, "w", allowZip64=True) as archive:
        database_info = {
            "size": snapshot.stat().st_size,
            "sha256": sha256_file(snapshot),
        }
        archive.write(snapshot, DATABASE, compress_type=zipfile.ZIP_DEFLATED)
        for book in books:
            write_book(archive, library, book)
        manifest = {
            "kind": ARCHIVE_KIND,
            "version": ARCHIVE_VERSION,
            "created": datetime.now(UTC).isoformat(timespec="seconds"),
            "database": database_info,
            "books": [
                {
                    "id": book.id,
                    "format": book.format,
                    "title": book.title,
                    "size": book.size,
                    "sha256": book.id,
                }
                for book in books
            ],
            "counts": counts,
        }
        encoded = json.dumps(manifest, ensure_ascii=False, indent=2).encode("utf-8")
        if len(encoded) > MAX_MANIFEST_BYTES:
            raise BackupError("The library's backup manifest is too large.")
        archive.writestr(
            MANIFEST,
            encoded,
            compress_type=zipfile.ZIP_DEFLATED,
        )
    return manifest


def write_book(archive: zipfile.ZipFile, library: Path, book: Book) -> None:
    try:
        source = (library / book.file_name).open("rb")
    except FileNotFoundError:
        raise BackupError(
            f"“{book.title}” was removed while the backup ran. "
            "Nothing was saved; run the backup again."
        ) from None
    with source:
        info = zipfile.ZipInfo(book.member, date_time=(1980, 1, 1, 0, 0, 0))
        info.compress_type = zipfile.ZIP_STORED
        info.external_attr = 0o644 << 16
        with archive.open(info, "w", force_zip64=True) as member:
            book.size, digest = copy_and_hash(source, member)
    if digest != book.id:
        raise BackupError(
            f"The library's copy of “{book.title}” doesn't match its ID, so it may be "
            "damaged. Nothing was saved."
        )


# Checking an archive


def fail(reason: str) -> NoReturn:
    raise BackupError(f"This backup can't be used: {reason}")


def check_entries(archive: zipfile.ZipFile) -> dict[str, zipfile.ZipInfo]:
    entries: dict[str, zipfile.ZipInfo] = {}
    for info in archive.infolist():
        name = info.filename
        if name in entries:
            fail(f"it has two entries named {name!r}.")
        if stat.S_ISLNK(info.external_attr >> 16):
            fail(f"{name!r} is a symbolic link.")
        if name not in (MANIFEST, DATABASE) and not BOOK_MEMBER.fullmatch(name):
            fail(f"it has an unexpected entry {name!r}.")
        if info.compress_type not in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED):
            fail(f"{name!r} uses an unsupported compression method.")
        if info.flag_bits & 0x1:
            fail("it is encrypted.")
        entries[name] = info
    for required in (MANIFEST, DATABASE):
        if required not in entries:
            fail(f"{required} is missing.")
    return entries


def is_hash(value: object) -> bool:
    return isinstance(value, str) and BOOK_ID.fullmatch(value) is not None


def is_count(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and value >= 0


def read_manifest(
    archive: zipfile.ZipFile, info: zipfile.ZipInfo
) -> tuple[dict, list[Book]]:
    if info.file_size > MAX_MANIFEST_BYTES:
        fail("its manifest is too large.")
    try:
        with archive.open(info) as member:
            raw = member.read(MAX_MANIFEST_BYTES + 1)
    except (zipfile.BadZipFile, EOFError, zlib.error, NotImplementedError) as error:
        fail(f"its manifest couldn't be read ({error}).")
    if len(raw) > MAX_MANIFEST_BYTES:
        fail("its manifest is too large.")
    try:
        manifest = json.loads(raw)
    except UnicodeDecodeError, json.JSONDecodeError:
        fail("its manifest isn't valid JSON.")
    if not isinstance(manifest, dict) or manifest.get("kind") != ARCHIVE_KIND:
        fail("it isn't a Foliotrace library backup.")
    version = manifest.get("version")
    if not is_count(version) or version < 1:
        fail("its version is missing.")
    if version > ARCHIVE_VERSION:
        fail(
            f"it was made by a newer Foliotrace (backup version {version}). "
            "Update Foliotrace and try again."
        )
    database = manifest.get("database")
    if not (
        isinstance(database, dict)
        and is_count(database.get("size"))
        and is_hash(database.get("sha256"))
    ):
        fail("its manifest doesn't describe the database.")
    counts = manifest.get("counts")
    if not (
        isinstance(counts, dict)
        and all(is_count(counts.get(key)) for key in COUNTED_TABLES)
    ):
        fail("its manifest has no valid counts.")
    entries = manifest.get("books")
    if not isinstance(entries, list):
        fail("its manifest has no book list.")
    books = []
    for entry in entries:
        if not (
            isinstance(entry, dict)
            and is_hash(entry.get("id"))
            and entry.get("format") in BOOK_FORMATS
            and isinstance(entry.get("title"), str)
            and is_count(entry.get("size"))
        ):
            fail("its manifest lists a book it doesn't describe fully.")
        if entry.get("sha256") != entry["id"]:
            fail(f"book {entry['id']} has a hash that doesn't match its ID.")
        books.append(Book(entry["id"], entry["format"], entry["title"], entry["size"]))
    if len({book.id for book in books}) != len(books):
        fail("its manifest lists a book twice.")
    return manifest, books


def extract_member(
    archive: zipfile.ZipFile,
    info: zipfile.ZipInfo,
    size: int,
    sha256: str,
    destination: Path | None,
    label: str,
) -> None:
    """Copy one member to `destination` (or only read it), checking size and hash."""
    if info.file_size != size:
        fail(f"{label} isn't the size the manifest gives.")
    try:
        with (
            archive.open(info) as member,
            destination.open("xb") if destination else open(os.devnull, "wb") as output,
        ):
            read = copy_and_hash(member, output, limit=size)
            if destination:
                output.flush()
                os.fsync(output.fileno())
    except BackupError:
        fail(f"{label} is larger than the manifest says.")
    except (zipfile.BadZipFile, EOFError, zlib.error, NotImplementedError) as error:
        fail(f"{label} could not be read ({error}).")
    if read != (size, sha256):
        fail(f"{label} is damaged (its contents don't match the manifest).")


def check_database(path: Path, manifest: dict, books: list[Book]) -> None:
    try:
        with closing(read_only(path)) as db:
            result = db.execute("PRAGMA integrity_check").fetchone()[0]
            if result != "ok":
                fail(f"its database is damaged ({result}).")
            try:
                check_schema(db)
                listed = snapshot_books(db)
            except BackupError as error:
                fail(str(error))
            counts = snapshot_counts(db)
    except sqlite3.DatabaseError as error:
        fail(f"its database can't be read ({error}).")
    expected = {(book.id, book.format, book.title) for book in books}
    if {(book.id, book.format, book.title) for book in listed} != expected:
        fail("its database and manifest list different books.")
    if counts != {key: manifest["counts"][key] for key in COUNTED_TABLES}:
        fail(
            "its database doesn't hold the highlights, answers and positions the manifest counts."
        )


def check_archive(path: Path, staging: Path | None, scratch: Path) -> Checked:
    """Check every part of a backup. With `staging`, also write the library there."""
    try:
        archive = zipfile.ZipFile(path)
    except FileNotFoundError:
        raise BackupError(f"{path} doesn't exist.") from None
    except (zipfile.BadZipFile, OSError, UnicodeError) as error:
        fail(f"it isn't a readable ZIP file ({error}).")
    with archive:
        entries = check_entries(archive)
        manifest, books = read_manifest(archive, entries[MANIFEST])
        members = {name for name in entries if BOOK_MEMBER.fullmatch(name)}
        if members != {book.member for book in books}:
            fail("its book files and manifest don't match.")
        database = (staging or scratch) / DATABASE
        extract_member(
            archive,
            entries[DATABASE],
            manifest["database"]["size"],
            manifest["database"]["sha256"],
            database,
            "the database",
        )
        check_database(database, manifest, books)
        for book in books:
            extract_member(
                archive,
                entries[book.member],
                book.size,
                book.id,
                staging / book.file_name if staging else None,
                f"“{book.title}”",
            )
    return Checked(manifest, books)


def verify_backup(path: Path) -> Checked:
    with TemporaryDirectory(prefix="foliotrace-verify-") as scratch:
        return check_archive(path, None, Path(scratch))


def restore_backup(path: Path, destination: Path) -> Checked:
    """Restore a backup into `destination`, a directory that must not exist yet."""
    if destination.exists() or destination.is_symlink():
        raise BackupError(
            f"{destination} already exists. Restore into a new folder, then point "
            "FOLIOTRACE_DATA at it."
        )
    parent = destination.parent
    if not parent.is_dir():
        raise BackupError(f"The folder {parent} doesn't exist.")
    staging = Path(mkdtemp(prefix=f".{destination.name}.restoring-", dir=parent))
    try:
        checked = check_archive(path, staging, staging)
        publish_directory(staging, destination)
    finally:
        shutil.rmtree(staging, ignore_errors=True)
    return checked


def publish_directory(staging: Path, destination: Path) -> None:
    """Publish the complete checked library in one operation."""
    try:
        rename_exclusive(staging, destination)
    except FileExistsError:
        raise BackupError(
            f"{destination} appeared while restoring. Nothing was changed."
        ) from None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m backend.backup", description=__doc__.split("\n\n")[0]
    )
    commands = parser.add_subparsers(dest="command", required=True)
    create = commands.add_parser("create", help="Back up a library to a new ZIP file.")
    create.add_argument(
        "backup", type=Path, help="The ZIP file to write. It must not exist."
    )
    create.add_argument(
        "--from",
        dest="library",
        type=Path,
        default=None,
        help="The library folder. Default: FOLIOTRACE_DATA, or .foliotrace in the repository.",
    )
    verify = commands.add_parser(
        "verify", help="Check a backup without changing the archive or library."
    )
    verify.add_argument("backup", type=Path)
    restore = commands.add_parser("restore", help="Restore a backup into a new folder.")
    restore.add_argument("backup", type=Path)
    restore.add_argument(
        "--to",
        dest="destination",
        type=Path,
        required=True,
        help="A folder that doesn't exist yet.",
    )
    args = parser.parse_args(argv)

    try:
        if args.command == "create":
            library = args.library or default_library()
            checked = create_backup(library, args.backup)
            print(f"Backed up {library} to {args.backup}: {checked.summary()}.")
        elif args.command == "verify":
            checked = verify_backup(args.backup)
            print(f"{args.backup} is a complete backup: {checked.summary()}.")
        else:
            checked = restore_backup(args.backup, args.destination)
            print(f"Restored {checked.summary()} to {args.destination}.")
            print(
                f'Start Foliotrace with FOLIOTRACE_DATA="{args.destination}" to use it.'
            )
    except (BackupError, zipfile.BadZipFile, sqlite3.Error) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    except OSError as error:
        if error.errno == errno.ENOSPC:
            print(
                "error: There isn't enough free disk space. Nothing was saved.",
                file=sys.stderr,
            )
        else:
            print(f"error: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
