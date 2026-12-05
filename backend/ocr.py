import re
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Lock

from pypdfium2 import PdfDocument

ARCHIVE_FOOTER = re.compile(
    r"(?im)^[ \t]*(?:https?://data\.onb\.ac\.at/rep/\S+|"
    r"Seite\s+\d+\s+von\s+\d+|Erstelldauer\b[^\n]*|\d+)[ \t]*$"
)
# PDFium requires callers to serialize access even across different documents.
PDFIUM_LOCK = Lock()


def has_searchable_text(body: str) -> bool:
    return any(character.isalnum() for character in ARCHIVE_FOOTER.sub("", body))


class PdfOcr:
    def __init__(self, path: str, executable: str, language: str) -> None:
        with PDFIUM_LOCK:
            self.pdf = PdfDocument(path)
        self.executable = executable
        self.language = language

    def close(self) -> None:
        with PDFIUM_LOCK:
            self.pdf.close()

    def render_page(self, number: int, image: Path) -> int:
        with PDFIUM_LOCK:
            page = self.pdf[number - 1]
            try:
                # Aim for 300 DPI while bounding the bitmap size for oversized pages.
                scale = min(300 / 72, 4000 / max(page.get_size()))
                bitmap = page.render(scale=scale, rev_byteorder=True)
                try:
                    bitmap.to_pil().save(image)
                finally:
                    bitmap.close()
            finally:
                page.close()
        return max(1, round(scale * 72))

    def read_page(self, number: int) -> str:
        with TemporaryDirectory(prefix="foliotrace-ocr-") as directory:
            image = Path(directory) / "page.png"
            dpi = self.render_page(number, image)
            try:
                result = subprocess.run(
                    [
                        self.executable,
                        str(image),
                        "stdout",
                        "--dpi",
                        str(dpi),
                        "-l",
                        self.language,
                        "--psm",
                        "11" if number == 1 else "3",
                    ],
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                    errors="replace",
                    timeout=60,
                    check=True,
                )
            except subprocess.TimeoutExpired as error:
                raise ValueError(f"OCR timed out on PDF page {number}.") from error
            except subprocess.CalledProcessError as error:
                detail = (error.stderr or "").strip()
                raise ValueError(
                    f"OCR failed on PDF page {number}. {detail}".strip()
                ) from error
        return result.stdout.strip()
