import hashlib
import io
import json
import sqlite3
import stat
import subprocess
import sys
import threading
import warnings
import zipfile
from contextlib import closing, redirect_stderr, redirect_stdout
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from pypdf import PdfWriter

from backend import backup
from backend.backup import BackupError, create_backup, restore_backup, verify_backup
from backend.library import Library
from backend.ocr import OcrPage
from tests.test_epub import make_epub


def blank_pdf() -> bytes:
    output = BytesIO()
    writer = PdfWriter()
    writer.add_blank_page(width=400, height=600)
    writer.write(output)
    return output.getvalue()


def library_state(directory: Path) -> dict:
    """Everything a user saved, read through the app's own Library."""
    library = Library(directory)
    books = library.books()
    with closing(sqlite3.connect(directory / "library.sqlite3")) as db:
        settings = db.execute("SELECT * FROM app_settings ORDER BY key").fetchall()
        jobs = db.execute(
            "SELECT book_id, status, indexed, total, model, fingerprint "
            "FROM semantic_jobs ORDER BY book_id"
        ).fetchall()
        vectors = db.execute(
            "SELECT * FROM semantic_vectors ORDER BY book_id, position"
        ).fetchall()
        ocr = db.execute("SELECT * FROM book_ocr ORDER BY book_id").fetchall()
    return {
        "books": books,
        "highlights": {book["id"]: library.highlights(book["id"]) for book in books},
        "answers": {book["id"]: library.question_history(book["id"]) for book in books},
        "files": {
            book["id"]: library.book_path(book["id"], book["format"]).read_bytes()
            for book in books
        },
        "settings": settings,
        "jobs": jobs,
        "vectors": vectors,
        "ocr": ocr,
        "ocr_words": [
            library.ocr_words(book["id"], 1)
            for book in books
            if book["format"] == "pdf"
        ],
    }


def tree(directory: Path) -> dict[str, bytes]:
    return {
        str(path.relative_to(directory)): path.read_bytes()
        for path in sorted(directory.rglob("*"))
        if path.is_file()
    }


def rewrite(source: Path, target: Path, change) -> None:
    """Copy a backup, letting `change` edit the {name: bytes} members."""
    with zipfile.ZipFile(source) as archive:
        members = {name: archive.read(name) for name in archive.namelist()}
    change(members)
    with zipfile.ZipFile(target, "w") as archive:
        for name, data in members.items():
            archive.writestr(name, data)


def edit_manifest(members: dict, edit) -> None:
    manifest = json.loads(members["manifest.json"])
    edit(manifest)
    members["manifest.json"] = json.dumps(manifest).encode()


class BackupTests(TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.source = self.root / "library"
        self.library = Library(self.source)
        self.enterContext(patch("backend.library.which", return_value="/bin/tesseract"))
        ocr = self.enterContext(patch("backend.library.PdfOcr"))
        ocr.return_value.read_page.return_value = OcrPage(
            "The sundial", [("sundial", 0.1, 0.2, 0.3, 0.4)]
        )
        self.pdf = self.library.import_pdf(BytesIO(blank_pdf()), "scan.pdf")
        self.epub = self.library.import_epub(BytesIO(make_epub()), "book.epub")
        self.library.rename_book(self.pdf["id"], "Renamed scan")
        self.library.save_highlight(
            self.pdf["id"], {"page": 1, "quote": "The sundial", "note": "OCR note"}
        )
        self.library.save_highlight(
            self.epub["id"],
            {"page": 1, "quote": "Chapter 1", "note": "EPUB note", "block": 0},
        )
        self.library.save_question(
            self.epub["id"],
            {"question": "What?", "page": None, "engine": "EPUB", "claims": []},
        )
        self.library.save_position(self.pdf["id"], 1)
        self.library.save_position(self.epub["id"], 2)
        with self.library.connect() as db, db:
            db.execute("INSERT INTO app_settings VALUES ('semantic_indexing', 'on')")
            db.execute(
                "INSERT INTO semantic_jobs (book_id, status, indexed, total, model, "
                "fingerprint) VALUES (?, 'paused', 1, 3, 'embed', 'abc')",
                (self.epub["id"],),
            )
            db.execute(
                "INSERT INTO semantic_vectors VALUES (?, 0, 1, ?)",
                (self.epub["id"], b"\0" * 16),
            )
        # Files outside the catalog stay out of backups.
        (self.source / f"{'f' * 64}.pdf.deleted").write_bytes(b"gone")
        (self.source / "tmpupload.epub").write_bytes(b"partial")
        self.archive = self.root / "backup.zip"

    def assert_untouched(self, destination: Path, before: dict | None) -> None:
        if before is None:
            self.assertFalse(destination.exists())
        else:
            self.assertEqual(tree(destination), before)
        leftovers = [
            p.name for p in destination.parent.iterdir() if ".restoring-" in p.name
        ]
        self.assertEqual(leftovers, [])

    def test_cli_round_trip_with_spaces_and_unicode(self):
        workspace = self.root / "Bibliotecă cu spații"
        workspace.mkdir()
        source = workspace / "Sursă 書"
        self.source.rename(source)
        archive = workspace / "Copie ș.zip"
        destination = workspace / "Restaurată 書"
        expected = library_state(source)

        def cli(*args):
            return subprocess.run(
                [sys.executable, "-X", "utf8", "-m", "backend.backup", *map(str, args)],
                capture_output=True,
                encoding="utf-8",
                check=False,
            )

        create = cli("create", archive, "--from", source)
        self.assertEqual(create.returncode, 0, create.stderr)
        verify = cli("verify", archive)
        self.assertEqual(verify.returncode, 0, verify.stderr)
        restore = cli("restore", archive, "--to", destination)
        self.assertEqual(restore.returncode, 0, restore.stderr)
        self.assertEqual(library_state(destination), expected)

        before = archive.read_bytes()
        duplicate = cli("create", archive, "--from", source)
        self.assertEqual(duplicate.returncode, 1, duplicate.stderr)
        self.assertIn("already exists", duplicate.stderr)
        self.assertEqual(archive.read_bytes(), before)

        empty = workspace / "Empty folder"
        empty.mkdir()
        refusal = cli("restore", archive, "--to", empty)
        self.assertEqual(refusal.returncode, 1, refusal.stderr)
        self.assertIn("already exists", refusal.stderr)
        self.assertEqual(list(empty.iterdir()), [])
        self.assertEqual(
            set(workspace.iterdir()), {source, archive, destination, empty}
        )

    def test_round_trip_keeps_books_and_everything_saved(self):
        expected = library_state(self.source)
        checked = create_backup(self.source, self.archive)
        self.assertEqual(len(checked.books), 2)
        self.assertEqual(
            checked.manifest["counts"], {"highlights": 2, "answers": 1, "positions": 2}
        )
        verify_backup(self.archive)

        destination = self.root / "restored"
        restore_backup(self.archive, destination)
        self.assertEqual(
            sorted(path.name for path in destination.iterdir()),
            sorted(
                [f"{self.pdf['id']}.pdf", f"{self.epub['id']}.epub", "library.sqlite3"]
            ),
        )
        restored = library_state(destination)
        self.assertEqual(restored, expected)
        self.assertEqual(restored["books"][0]["title"], "Renamed scan")
        self.assertEqual(restored["ocr_words"], [[["sundial", 0.1, 0.2, 0.3, 0.4]]])
        # The readers and search work from the restored copy.
        moved = Library(destination)
        self.assertEqual(moved.search(self.pdf["id"], "sundial")[0]["page"], 1)
        self.assertIsNotNone(moved.epub_location(self.epub["id"], 1))
        self.assertEqual(moved.find(self.epub["id"], "chapter")["total"] > 0, True)

    def test_command_line_round_trip(self):
        destination = self.root / "restored"
        output = io.StringIO()
        with redirect_stdout(output):
            self.assertEqual(
                backup.main(["create", str(self.archive), "--from", str(self.source)]),
                0,
            )
            self.assertEqual(backup.main(["verify", str(self.archive)]), 0)
            self.assertEqual(
                backup.main(["restore", str(self.archive), "--to", str(destination)]), 0
            )
        self.assertIn("2 books (1 PDF, 1 EPUB), 2 highlights", output.getvalue())
        self.assertIn("FOLIOTRACE_DATA", output.getvalue())
        self.assertEqual(library_state(destination), library_state(self.source))

        errors = io.StringIO()
        with redirect_stderr(errors):
            self.assertEqual(
                backup.main(["restore", str(self.archive), "--to", str(destination)]), 1
            )
        self.assertIn("error:", errors.getvalue())
        self.assertIn("already exists", errors.getvalue())

    def test_default_source_follows_foliotrace_data(self):
        with patch.dict("os.environ", {"FOLIOTRACE_DATA": str(self.source)}):
            self.assertEqual(backup.default_library(), self.source)

    def test_create_needs_an_existing_library_and_a_new_file(self):
        missing = self.root / "nowhere"
        with self.assertRaisesRegex(BackupError, "No Foliotrace library"):
            create_backup(missing, self.archive)
        self.assertFalse(missing.exists())
        self.assertFalse(self.archive.exists())

        self.archive.write_bytes(b"keep")
        with self.assertRaisesRegex(BackupError, "already exists"):
            create_backup(self.source, self.archive)
        self.assertEqual(self.archive.read_bytes(), b"keep")

    def test_backup_never_replaces_a_file_created_while_it_ran(self):
        def someone_else_writes():
            self.archive.write_bytes(b"theirs")

        with self.assertRaisesRegex(BackupError, "already exists"):
            create_backup(self.source, self.archive, after_snapshot=someone_else_writes)
        self.assertEqual(self.archive.read_bytes(), b"theirs")
        self.assertEqual([p.name for p in self.root.glob("*.partial")], [])

    def test_book_deleted_during_backup_fails_without_an_archive(self):
        def delete_epub():
            self.library.delete_book(self.epub["id"])

        with self.assertRaisesRegex(BackupError, "removed while the backup ran"):
            create_backup(self.source, self.archive, after_snapshot=delete_epub)
        self.assertEqual(sorted(p.name for p in self.root.iterdir()), ["library"])

    def test_damaged_book_in_the_library_fails_without_an_archive(self):
        self.library.book_path(self.epub["id"], "epub").write_bytes(b"changed")
        with self.assertRaisesRegex(BackupError, "doesn't match its ID"):
            create_backup(self.source, self.archive)
        self.assertEqual(sorted(p.name for p in self.root.iterdir()), ["library"])

    def test_backups_taken_during_saves_are_consistent(self):
        stop = threading.Event()

        def keep_saving():
            writer = Library(self.source)
            while not stop.is_set():
                writer.save_highlight(
                    self.pdf["id"], {"page": 1, "quote": "The sundial", "note": "again"}
                )

        thread = threading.Thread(target=keep_saving)
        thread.start()
        try:
            for attempt in range(5):
                archive = self.root / f"during-{attempt}.zip"
                checked = create_backup(self.source, archive)
                # verify compares the manifest's counts with the snapshot.
                self.assertEqual(
                    verify_backup(archive).manifest["counts"],
                    checked.manifest["counts"],
                )
        finally:
            stop.set()
            thread.join()

    def test_older_library_without_later_tables_restores_and_upgrades(self):
        old = self.root / "old"
        old.mkdir()
        data = blank_pdf()
        book_id = hashlib.sha256(data).hexdigest()
        (old / f"{book_id}.pdf").write_bytes(data)
        with closing(sqlite3.connect(old / "library.sqlite3")) as db, db:
            db.execute(
                "CREATE TABLE books (id TEXT PRIMARY KEY, title TEXT NOT NULL, "
                "pages INTEGER NOT NULL)"
            )
            db.execute(
                "CREATE TABLE pages (book_id TEXT NOT NULL, page INTEGER NOT NULL, "
                "label TEXT, PRIMARY KEY (book_id, page))"
            )
            db.execute("INSERT INTO books VALUES (?, 'Old book', 1)", (book_id,))
            db.execute("INSERT INTO pages VALUES (?, 1, NULL)", (book_id,))
        checked = create_backup(old, self.archive)
        self.assertEqual(
            checked.manifest["counts"], {"highlights": 0, "answers": 0, "positions": 0}
        )
        destination = self.root / "restored"
        restore_backup(self.archive, destination)
        restored = Library(destination)
        self.assertEqual(
            [(book["title"], book["format"]) for book in restored.books()],
            [("Old book", "pdf")],
        )
        self.assertEqual(restored.highlights(book_id), [])

    def test_destination_must_be_new(self):
        create_backup(self.source, self.archive)
        empty = self.root / "empty"
        empty.mkdir()
        with self.assertRaisesRegex(BackupError, "already exists"):
            restore_backup(self.archive, empty)
        self.assertEqual(list(empty.iterdir()), [])
        before = tree(self.source)
        with self.assertRaisesRegex(BackupError, "already exists"):
            restore_backup(self.archive, self.source)
        self.assertEqual(tree(self.source), before)
        with self.assertRaisesRegex(BackupError, "doesn't exist"):
            restore_backup(self.archive, self.root / "missing" / "library")

    def test_destination_created_during_restore_is_left_alone(self):
        create_backup(self.source, self.archive)
        destination = self.root / "restored"
        real_check = backup.check_archive

        def check_then_race(*args):
            checked = real_check(*args)
            destination.mkdir()
            (destination / "theirs.txt").write_text("keep")
            return checked

        with (
            patch("backend.backup.check_archive", check_then_race),
            self.assertRaisesRegex(BackupError, "appeared while restoring"),
        ):
            restore_backup(self.archive, destination)
        self.assert_untouched(destination, {"theirs.txt": b"keep"})

    def test_damaged_backups_fail_without_writing(self):
        create_backup(self.source, self.archive)
        good = self.archive.read_bytes()
        pdf_member = f"books/{self.pdf['id']}.pdf"
        epub_member = f"books/{self.epub['id']}.epub"

        def flip_book_byte(path: Path) -> None:
            data = bytearray(good)
            with zipfile.ZipFile(self.archive) as archive:
                info = archive.getinfo(pdf_member)
            # Local header: 30 bytes, then the name and extra field.
            name_length = int.from_bytes(
                data[info.header_offset + 26 : info.header_offset + 28], "little"
            )
            extra_length = int.from_bytes(
                data[info.header_offset + 28 : info.header_offset + 30], "little"
            )
            start = info.header_offset + 30 + name_length + extra_length
            data[start + 10] ^= 0xFF
            path.write_bytes(bytes(data))

        def with_members(change):
            return lambda path: rewrite(self.archive, path, change)

        def add_symlink(path: Path) -> None:
            rewrite(self.archive, path, lambda members: None)
            with zipfile.ZipFile(path, "a") as archive:
                info = zipfile.ZipInfo(f"books/{'a' * 64}.pdf")
                info.external_attr = (stat.S_IFLNK | 0o777) << 16
                archive.writestr(info, "/etc/passwd")

        def add_duplicate(path: Path) -> None:
            rewrite(self.archive, path, lambda members: None)
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                with zipfile.ZipFile(path, "a") as archive:
                    archive.writestr("manifest.json", "{}")

        def garbage_database(members):
            garbage = b"not a database" * 100
            members["library.sqlite3"] = garbage
            edit_manifest(
                members,
                lambda manifest: manifest["database"].update(
                    size=len(garbage), sha256=hashlib.sha256(garbage).hexdigest()
                ),
            )

        def extra_book(members):
            data = b"%PDF extra"
            members[f"books/{hashlib.sha256(data).hexdigest()}.pdf"] = data

        cases = {
            "truncated": lambda path: path.write_bytes(good[: len(good) // 2]),
            "not a zip": lambda path: path.write_bytes(b"hello"),
            "changed book byte": flip_book_byte,
            # A valid ZIP checksum over changed contents: caught by SHA-256.
            "replaced book bytes": with_members(
                lambda members: members.update(
                    {pdf_member: bytes(reversed(members[pdf_member]))}
                )
            ),
            "missing book": with_members(lambda members: members.pop(epub_member)),
            "extra book": with_members(extra_book),
            "missing manifest": with_members(
                lambda members: members.pop("manifest.json")
            ),
            "missing database": with_members(
                lambda members: members.pop("library.sqlite3")
            ),
            "traversal": with_members(
                lambda members: members.update({"../evil.pdf": b"x"})
            ),
            "absolute path": with_members(
                lambda members: members.update({"/evil.pdf": b"x"})
            ),
            "symlink": add_symlink,
            "duplicate entry": add_duplicate,
            "invalid database": with_members(garbage_database),
            "wrong database hash": with_members(
                lambda members: edit_manifest(
                    members,
                    lambda manifest: manifest["database"].update(sha256="0" * 64),
                )
            ),
            "wrong counts": with_members(
                lambda members: edit_manifest(
                    members, lambda manifest: manifest["counts"].update(highlights=9)
                )
            ),
            "wrong title": with_members(
                lambda members: edit_manifest(
                    members, lambda manifest: manifest["books"][0].update(title="Other")
                )
            ),
            "newer version": with_members(
                lambda members: edit_manifest(
                    members, lambda manifest: manifest.update(version=2)
                )
            ),
            "not a backup": with_members(
                lambda members: edit_manifest(
                    members, lambda manifest: manifest.update(kind="x")
                )
            ),
            "bad manifest": with_members(
                lambda members: members.update({"manifest.json": b"{not json"})
            ),
        }
        existing = self.root / "existing"
        existing.mkdir()
        (existing / "library.sqlite3").write_bytes(b"current library")
        for name, damage in cases.items():
            with self.subTest(name):
                broken = self.root / f"broken-{name}.zip"
                damage(broken)
                with self.assertRaises(BackupError) as caught:
                    verify_backup(broken)
                self.assertIn("can't be used", str(caught.exception))
                fresh = self.root / f"restore-{name}"
                with self.assertRaises(BackupError):
                    restore_backup(broken, fresh)
                self.assert_untouched(fresh, None)
                with self.assertRaises(BackupError):
                    restore_backup(broken, existing)
                self.assert_untouched(existing, {"library.sqlite3": b"current library"})

        errors = io.StringIO()
        with redirect_stderr(errors):
            self.assertEqual(
                backup.main(["verify", str(self.root / "broken-truncated.zip")]), 1
            )
        self.assertIn("error: This backup can't be used", errors.getvalue())

    def test_verify_writes_nothing(self):
        create_backup(self.source, self.archive)
        before = tree(self.root)
        verify_backup(self.archive)
        self.assertEqual(tree(self.root), before)

    def test_interrupted_backup_leaves_no_partial_file(self):
        with (
            patch("backend.backup.write_book", side_effect=KeyboardInterrupt),
            self.assertRaises(KeyboardInterrupt),
        ):
            create_backup(self.source, self.archive)
        self.assertEqual(sorted(p.name for p in self.root.iterdir()), ["library"])

    def test_restore_that_fails_to_publish_leaves_no_library(self):
        create_backup(self.source, self.archive)
        destination = self.root / "restored"
        with (
            patch(
                "backend.backup.rename_exclusive", side_effect=OSError("disk went away")
            ),
            self.assertRaisesRegex(OSError, "disk went away"),
        ):
            restore_backup(self.archive, destination)
        self.assert_untouched(destination, None)

    def test_restore_does_not_replace_empty_directory_that_appears(self):
        create_backup(self.source, self.archive)
        destination = self.root / "restored"
        original = backup.rename_exclusive

        def race(staging, target):
            target.mkdir()
            original(staging, target)

        with (
            patch("backend.backup.rename_exclusive", race),
            self.assertRaisesRegex(BackupError, "appeared while restoring"),
        ):
            restore_backup(self.archive, destination)
        self.assertEqual(list(destination.iterdir()), [])

    def test_create_rejects_an_incompatible_optional_table(self):
        with closing(sqlite3.connect(self.source / backup.DATABASE)) as db, db:
            db.execute("DROP TABLE highlights")
            db.execute("CREATE TABLE highlights (id INTEGER PRIMARY KEY)")
        with self.assertRaisesRegex(BackupError, "incompatible highlights table"):
            create_backup(self.source, self.archive)
        self.assertFalse(self.archive.exists())
