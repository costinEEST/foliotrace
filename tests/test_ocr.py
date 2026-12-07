import hashlib
import sqlite3
from contextlib import contextmanager
from io import BytesIO
from pathlib import Path
from shutil import copyfileobj
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from pypdf import PdfWriter

from backend.library import Library
from backend.ocr import OcrPage, has_searchable_text, word_positions


class OcrImportTests(TestCase):
    def test_tesseract_word_boxes_are_normalized(self):
        tsv = "5\t1\t1\t1\t1\t1\t25\t50\t25\t10\t90\tAda\n"
        self.assertEqual(
            word_positions(tsv, 100, 200), [("Ada", 0.25, 0.25, 0.25, 0.05)]
        )

    def test_archive_footers_do_not_count_as_page_text(self):
        footer = "https://data.onb.ac.at/rep/test\nSeite 1 von 2\nErstelldauer 10 ms"
        self.assertFalse(has_searchable_text(footer))
        self.assertTrue(has_searchable_text(f"A chapter title\n{footer}"))

    def test_reimport_updates_existing_index_and_author_citation(self):
        pdf = BytesIO()
        writer = PdfWriter()
        writer.add_blank_page(width=400, height=600)
        writer.add_metadata({"/Author": "Ada L."})
        writer.write(pdf)
        original = pdf.getvalue()
        book_id = hashlib.sha256(original).hexdigest()

        with TemporaryDirectory() as directory:
            library = Library(Path(directory))
            with sqlite3.connect(Path(directory) / "library.sqlite3") as legacy:
                legacy.execute(
                    "CREATE TABLE book_ocr (book_id TEXT PRIMARY KEY, language TEXT NOT NULL)"
                )
                legacy.execute("INSERT INTO book_ocr VALUES (?, ?)", (book_id, "eng"))
            legacy.close()
            with library.connect() as db, db:
                db.execute(
                    "INSERT INTO books (id, title, pages) VALUES (?, ?, ?)",
                    (book_id, "Book", 1),
                )
                db.execute("INSERT INTO pages VALUES (?, 1, NULL)", (book_id,))
            library.pdf_path(book_id).write_bytes(original)
            self.assertEqual(library.search(book_id, "sundial"), [])

            with (
                patch("backend.library.which", return_value="/bin/tesseract"),
                patch("backend.library.PdfOcr") as ocr,
            ):
                ocr.return_value.read_page.return_value = OcrPage(
                    "ADA L\n\nThe sundial", [("ADA", 0.1, 0.2, 0.3, 0.4)]
                )
                book = library.import_pdf(BytesIO(original), "upload.pdf")
                ocr.return_value.read_page.assert_called_once_with(1)
                ocr.return_value.close.assert_called_once()

            self.assertEqual(book["id"], book_id)
            self.assertEqual(book["title"], "Book")
            self.assertEqual(library.search(book_id, "sundial")[0]["page"], 1)
            self.assertEqual(library.author_evidence(book_id), ("Ada L.", 1))
            self.assertEqual(
                library.ocr_words(book_id, 1), [["ADA", 0.1, 0.2, 0.3, 0.4]]
            )
            self.assertEqual(library.pdf_path(book_id).read_bytes(), original)


class FailedImportTests(TestCase):
    """A save that fails must not leave a PDF without its book."""

    def setUp(self):
        pdf = BytesIO()
        writer = PdfWriter()
        writer.add_blank_page(width=400, height=600)
        writer.write(pdf)
        self.original = pdf.getvalue()
        self.book_id = hashlib.sha256(self.original).hexdigest()
        self.directory = Path(self.enterContext(TemporaryDirectory()))
        self.library = Library(self.directory)
        self.enterContext(patch("backend.library.which", return_value="/bin/tesseract"))
        ocr = self.enterContext(patch("backend.library.PdfOcr"))
        ocr.return_value.read_page.return_value = OcrPage(
            "The sundial", [("The", 0.1, 0.2, 0.3, 0.4)]
        )

    def assert_nothing_saved(self):
        self.assertIsNone(self.library.book(self.book_id))
        self.assertEqual(list(self.directory.glob("*.pdf")), [])

    def test_a_failed_pdf_copy_leaves_no_partial_file(self):
        real_copy = copyfileobj

        def copy(source, target):
            if Path(target.name) != self.library.pdf_path(self.book_id):
                return real_copy(source, target)
            target.write(source.read(10))
            raise OSError(28, "No space left on device")

        with (
            patch("backend.library.copyfileobj", copy),
            self.assertRaises(OSError),
        ):
            self.library.import_pdf(BytesIO(self.original), "upload.pdf")
        self.assert_nothing_saved()

    def test_a_failed_save_after_the_copy_removes_the_pdf(self):
        with self.library.connect() as db, db:
            db.execute(
                "CREATE TRIGGER refuse BEFORE INSERT ON ocr_pages "
                "BEGIN SELECT RAISE(ABORT, 'disk I/O error'); END"
            )
        with self.assertRaises(sqlite3.IntegrityError):
            self.library.import_pdf(BytesIO(self.original), "upload.pdf")
        self.assert_nothing_saved()

    def test_failed_import_cleanup_preserves_a_concurrent_success(self):
        connect = self.library.connect
        with connect() as db, db:
            db.execute(
                "CREATE TRIGGER refuse BEFORE INSERT ON ocr_pages "
                "BEGIN SELECT RAISE(ABORT, 'first import fails'); END"
            )

        @contextmanager
        def interleave_imports():
            try:
                with connect() as db:
                    yield db
            except sqlite3.IntegrityError:
                # Model a second writer taking the lock just after rollback.
                with connect() as db, db:
                    db.execute("DROP TRIGGER refuse")
                Library(self.directory).import_pdf(BytesIO(self.original), "retry.pdf")
                raise

        with (
            patch.object(self.library, "connect", interleave_imports),
            self.assertRaises(sqlite3.IntegrityError),
        ):
            self.library.import_pdf(BytesIO(self.original), "upload.pdf")
        self.assertIsNotNone(self.library.book(self.book_id))
        self.assertEqual(
            self.library.pdf_path(self.book_id).read_bytes(), self.original
        )

    def test_a_failed_reimport_keeps_the_saved_pdf(self):
        self.library.import_pdf(BytesIO(self.original), "upload.pdf")
        with self.library.connect() as db, db:
            db.execute(
                "CREATE TRIGGER refuse BEFORE INSERT ON ocr_pages "
                "BEGIN SELECT RAISE(ABORT, 'disk I/O error'); END"
            )
        # A new OCR language makes the re-import save again.
        with (
            patch.dict("os.environ", {"FOLIOTRACE_OCR_LANGUAGE": "deu"}),
            self.assertRaises(sqlite3.IntegrityError),
        ):
            self.library.import_pdf(BytesIO(self.original), "upload.pdf")
        self.assertIsNotNone(self.library.book(self.book_id))
        self.assertEqual(
            self.library.pdf_path(self.book_id).read_bytes(), self.original
        )
