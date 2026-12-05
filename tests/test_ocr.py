import hashlib
import sqlite3
from io import BytesIO
from pathlib import Path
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
                db.execute("INSERT INTO books VALUES (?, ?, ?)", (book_id, "Book", 1))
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
