import re
import subprocess
from dataclasses import dataclass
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
OcrWord = tuple[str, float, float, float, float]


@dataclass(frozen=True)
class OcrPage:
    text: str
    words: list[OcrWord]


def word_positions(tsv: str, width: int, height: int) -> list[OcrWord]:
    words = []
    for row in tsv.splitlines():
        fields = row.split("\t", 11)
        if len(fields) != 12 or fields[0] != "5" or not fields[11].strip():
            continue
        x, y, w, h = map(int, fields[6:10])
        if 0 <= x < x + w <= width and 0 <= y < y + h <= height:
            words.append(
                (fields[11].strip(), x / width, y / height, w / width, h / height)
            )
    return words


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

    def render_page(self, number: int, image: Path) -> tuple[int, int, int]:
        with PDFIUM_LOCK:
            page = self.pdf[number - 1]
            try:
                # Aim for 300 DPI while bounding the bitmap size for oversized pages.
                scale = min(300 / 72, 4000 / max(page.get_size()))
                bitmap = page.render(scale=scale, rev_byteorder=True)
                try:
                    bitmap.to_pil().save(image)
                    return max(1, round(scale * 72)), bitmap.width, bitmap.height
                finally:
                    bitmap.close()
            finally:
                page.close()

    def read_page(self, number: int) -> OcrPage:
        with TemporaryDirectory(prefix="foliotrace-ocr-") as directory:
            image = Path(directory) / "page.png"
            output = Path(directory) / "ocr"
            dpi, width, height = self.render_page(number, image)
            try:
                subprocess.run(
                    [
                        self.executable,
                        str(image),
                        str(output),
                        "--dpi",
                        str(dpi),
                        "-l",
                        self.language,
                        "--psm",
                        "11" if number == 1 else "3",
                        "txt",
                        "tsv",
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
            return OcrPage(
                output.with_suffix(".txt").read_text(encoding="utf-8").strip(),
                word_positions(
                    output.with_suffix(".tsv").read_text(encoding="utf-8"),
                    width,
                    height,
                ),
            )
