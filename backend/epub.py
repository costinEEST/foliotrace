"""Read reflowable EPUB 2 and EPUB 3 books into Foliotrace locations.

An EPUB is an untrusted ZIP of XML, XHTML and media. This module reads entries
in place with entry, byte and output limits, parses XML with DTDs, entities and
external references disabled, and converts XHTML into a small allowlisted block
structure. The reader renders those blocks with the app's own styles, so no
publisher markup, CSS, script or remote URL reaches the page. Search text is
derived from the same blocks the reader shows.

Locations play the role of PDF pages: stable, 1-based integers. Linear spine
documents are split in reading order at block boundaries, aiming for about
LOCATION_TARGET characters, with headings, lists, tables, figures and code kept
whole where practical. Non-linear spine documents (footnotes, answers) follow
the reading sequence as auxiliary locations, so links into them still resolve.

Block shapes, stored as JSON:

    {"type": "heading", "level": 1-6, "content": [inline]}
    {"type": "paragraph", "content": [inline]}
    {"type": "code", "text": str}
    {"type": "list", "ordered": bool, "start": int, "items": [[block]]}
    {"type": "quote", "blocks": [block]}
    {"type": "table", "caption": [inline], "rows": [[{"header": bool, "content": [inline]}]]}
    {"type": "figure", "blocks": [block], "caption": [inline]}
    {"type": "image", "resource": "r1", "alt": str}
    {"type": "rule"}

Inline runs are {"text": str} with optional "marks" (em, strong, code, sup,
sub), and either "link" ({"location": int, "block": int}, an internal target)
or "url" (an http, https or mailto link). {"break": true} is a line break and
{"image": "r1", "alt": str} an inline image.
"""

import html.entities
import posixpath
import re
import unicodedata
import zipfile
from collections.abc import Iterator
from dataclasses import dataclass, field
from io import BytesIO
from pathlib import Path
from typing import BinaryIO
from urllib.parse import unquote, urlsplit
from xml.etree.ElementTree import Element

from defusedxml import DefusedXmlException
from defusedxml import ElementTree as SafeElementTree
from PIL import Image, UnidentifiedImageError

# Bump when the splitting or block format changes. Existing books keep the
# locations they were imported with, so links and history stay valid.
LOCATION_VERSION = 1
EPUB_MIMETYPE = b"application/epub+zip"

LOCATION_TARGET = 2000
LOCATION_MINIMUM = 500
LOCATION_MAXIMUM = 4000
# Images carry no text, so give them weight; a run of figures still splits.
IMAGE_WEIGHT = 300

MAX_ENTRIES = 10_000
MAX_XML_BYTES = 16 * 1024 * 1024
MAX_IMAGE_BYTES = 32 * 1024 * 1024
MAX_EXPANDED_BYTES = 1024 * 1024 * 1024
MAX_IMAGE_SIDE = 12_000
MAX_IMAGE_PIXELS = 50_000_000
MAX_TEXT_CHARS = 40_000_000
MAX_LOCATIONS = 200_000
MAX_NESTING = 64
MAX_XML_ELEMENTS = 200_000
# Fewer readable characters than this, with images, is a scan or comic.
MIN_BOOK_TEXT = 200

XHTML_TYPES = {"application/xhtml+xml", "text/html"}
IMAGE_TYPES = {
    "image/jpeg": "JPEG",
    "image/png": "PNG",
    "image/gif": "GIF",
    "image/webp": "WEBP",
}
# Font obfuscation only scrambles fonts, which Foliotrace does not use.
FONT_OBFUSCATION = {
    "http://www.idpf.org/2008/embedding",
    "http://ns.adobe.com/pdf/enc#RC",
}
FONT_TYPES = {
    "font/otf",
    "font/ttf",
    "font/woff",
    "font/woff2",
    "application/font-sfnt",
    "application/font-woff",
    "application/vnd.ms-opentype",
    "application/x-font-ttf",
    "application/x-font-opentype",
}
OPS = "{http://www.idpf.org/2007/ops}"
XLINK = "{http://www.w3.org/1999/xlink}"

HEADINGS = {"h1": 1, "h2": 2, "h3": 3, "h4": 4, "h5": 5, "h6": 6}
CONTAINERS = {
    "body",
    "div",
    "section",
    "article",
    "aside",
    "header",
    "footer",
    "main",
    "nav",
    "hgroup",
    "details",
    "center",
    "li",
}
PARAGRAPHS = {"p", "address", "summary", "figcaption", "caption", "legend", "dt", "dd"}
BLOCKS = (
    CONTAINERS
    | PARAGRAPHS
    | set(HEADINGS)
    | {"ul", "ol", "menu", "dl", "blockquote", "pre", "table", "figure", "hr"}
)
DROPPED = {
    "script",
    "style",
    "head",
    "title",
    "meta",
    "link",
    "base",
    "template",
    "noscript",
    "form",
    "input",
    "button",
    "select",
    "textarea",
    "iframe",
    "frame",
    "frameset",
    "object",
    "embed",
    "video",
    "audio",
    "source",
    "track",
    "canvas",
    "map",
    "area",
    "math",
    "rp",
}
MARKS = {
    "em": "em",
    "i": "em",
    "cite": "em",
    "dfn": "em",
    "var": "em",
    "strong": "strong",
    "b": "strong",
    "code": "code",
    "kbd": "code",
    "samp": "code",
    "tt": "code",
    "sup": "sup",
    "sub": "sub",
}
WHITESPACE = re.compile(r"[ \t\n\r\f]+")
# Publisher CSS is dropped, so code that is styled rather than tagged <pre>
# is recognised by class name: Springer and Apress write each line as
# div.FixedLine inside div.ProgramCode, and many books use class="code".
# Whole class names only, so "ListingTitle" or "CodeCaption" stay prose.
CODE_BLOCK_CLASSES = re.compile(
    r"(?:program-?(?:code|listing)|source-?code|code|listing|literal-?layout|screen|pre)"
    r"(?:[-_]?(?:block|area|lines?|snippet|sample|example))?",
    re.I,
)
CODE_INLINE_CLASS = re.compile(r"code|monospace|nonproportional|literal", re.I)
# Item labels a book writes itself, such as "a.", "2)", "iv." or a bullet.
LIST_LABEL = re.compile(
    "\\(?(?:\\d{1,3}|[A-Za-z]|[ivxlcdmIVXLCDM]{1,6})[.):]|[\u2022\u25e6\u25aa\u25ab\u2023\u2043\u2013\u2014*\u00b7\u25cf\u25cb\u25a0\u25a1-]"
)
SIMPLE_DOCTYPE = re.compile(rb"<!DOCTYPE[^\[>]*>", re.I)
NAMED_ENTITY = re.compile(rb"&([A-Za-z][A-Za-z0-9]{1,31});")
XML_ENTITIES = {b"amp", b"lt", b"gt", b"quot", b"apos"}


# (depth, title, location, block); location is None for a missing target.
type ContentsEntry = tuple[int, str, int | None, int | None]


class EpubError(ValueError):
    """The upload is not an EPUB Foliotrace can read; the message says why."""


def looks_like_epub(head: bytes) -> bool:
    """True for a ZIP, the container every EPUB uses.

    The package checks happen in EpubReader, which names what is wrong.
    """
    return head.startswith(b"PK\x03\x04")


def local_name(tag: object) -> str:
    return tag.rsplit("}", 1)[-1].lower() if isinstance(tag, str) else ""


def plain_text(element: Element) -> str:
    return " ".join("".join(element.itertext()).split())


def parse_xml(data: bytes, name: str) -> Element:
    """Parse XML with DTDs, entity declarations and external references off.

    XHTML often names the HTML DTD only to use entities such as &nbsp;. The
    bare declaration is dropped and those entities become character
    references; an internal subset still fails, as does anything else
    defusedxml refuses.
    """
    data = SIMPLE_DOCTYPE.sub(b"", data, count=1)

    def entity(match: re.Match[bytes]) -> bytes:
        entity_name = match.group(1)
        if entity_name in XML_ENTITIES:
            return match.group(0)
        code = html.entities.name2codepoint.get(entity_name.decode("ascii"))
        return b"&#%d;" % code if code is not None else match.group(0)

    data = NAMED_ENTITY.sub(entity, data)
    try:
        depth = count = 0
        events = SafeElementTree.iterparse(
            BytesIO(data),
            events=("start", "end"),
            forbid_dtd=True,
            forbid_entities=True,
            forbid_external=True,
        )
        for event, _ in events:
            if event == "start":
                depth += 1
                count += 1
                if depth > MAX_NESTING:
                    raise EpubError(
                        f"The EPUB file {name} nests its content too deeply."
                    )
                if count > MAX_XML_ELEMENTS:
                    raise EpubError(f"The EPUB file {name} contains too many elements.")
            else:
                depth -= 1
        return events.root
    except (DefusedXmlException, SafeElementTree.ParseError) as error:
        raise EpubError(f"The EPUB file {name} is not well-formed XML.") from error


def resolve(base: str, href: str) -> tuple[str, str] | None:
    """Resolve an href against the archive path of the file that contains it.

    Returns (path, fragment), with an empty path meaning the same file, or
    None for external, unsafe or unparseable references.
    """
    try:
        parts = urlsplit(href.strip())
    except ValueError:
        return None
    if parts.scheme or parts.netloc or parts.query:
        return None
    fragment = unquote(parts.fragment)
    if not parts.path:
        return base, fragment
    path = unquote(parts.path)
    if path.startswith("/") or "\\" in path or "\x00" in path:
        return None
    joined = posixpath.normpath(posixpath.join(posixpath.dirname(base), path))
    if joined == ".." or joined.startswith("../"):
        return None
    return unicodedata.normalize("NFC", joined), fragment


def external_url(href: str) -> str | None:
    try:
        parts = urlsplit(href.strip())
    except ValueError:
        return None
    if parts.scheme in {"http", "https"} and parts.netloc:
        return parts.geturl()
    if parts.scheme == "mailto" and parts.path:
        return parts.geturl()
    return None


class Archive:
    """Bounded, in-place access to the members of an untrusted ZIP."""

    def __init__(self, file: str | Path | BinaryIO) -> None:
        try:
            self.zip = zipfile.ZipFile(file)
        except (zipfile.BadZipFile, OSError) as error:
            raise EpubError("This file is not a valid EPUB archive.") from error
        try:
            infos = self.zip.infolist()
            if len(infos) > MAX_ENTRIES:
                raise EpubError("This EPUB has too many files.")
            self.members: dict[str, zipfile.ZipInfo] = {}
            declared = 0
            for info in infos:
                if info.is_dir():
                    continue
                name = self.member_name(info.filename)
                if name in self.members:
                    raise EpubError("This EPUB has two files with the same name.")
                if info.flag_bits & 0x1:
                    raise EpubError("This EPUB is password protected.")
                declared += info.file_size
                self.members[name] = info
            if declared > MAX_EXPANDED_BYTES:
                raise EpubError(
                    "This EPUB expands to more data than Foliotrace allows."
                )
        except BaseException:
            self.zip.close()
            raise
        self.expanded = 0

    @staticmethod
    def member_name(name: str) -> str:
        if (
            not name
            or "\\" in name
            or "\x00" in name
            or name.startswith("/")
            or re.match(r"[A-Za-z]:", name)
        ):
            raise EpubError("This EPUB contains a file with an unsafe name.")
        # "./OEBPS/a.css" occurs in real books; "." parts are dropped, and
        # names that then collide are rejected as duplicates by the caller.
        parts = [part for part in name.split("/") if part != "."]
        if not parts or any(part in {"", ".."} for part in parts):
            raise EpubError("This EPUB contains a file with an unsafe name.")
        return unicodedata.normalize("NFC", "/".join(parts))

    def has(self, name: str) -> bool:
        return name in self.members

    def size(self, name: str) -> int:
        """The declared expanded size, or -1 for a missing member."""
        info = self.members.get(name)
        return info.file_size if info else -1

    def read(self, name: str, limit: int) -> bytes:
        info = self.members.get(name)
        if info is None:
            raise EpubError(f"The EPUB file {name} is missing.")
        if info.file_size > limit:
            raise EpubError(f"The EPUB file {name} is too large.")
        try:
            with self.zip.open(info) as member:
                # ZIP sizes are claims; count what decompression produces.
                data = member.read(limit + 1)
        except (zipfile.BadZipFile, OSError, EOFError, RuntimeError) as error:
            raise EpubError(f"The EPUB file {name} could not be read.") from error
        if len(data) > limit:
            raise EpubError(f"The EPUB file {name} is too large.")
        self.expanded += len(data)
        if self.expanded > MAX_EXPANDED_BYTES:
            raise EpubError("This EPUB expands to more data than Foliotrace allows.")
        return data

    def xml(self, name: str) -> Element:
        return parse_xml(self.read(name, MAX_XML_BYTES), name)

    def close(self) -> None:
        self.zip.close()


@dataclass
class ManifestItem:
    path: str
    media_type: str
    properties: set[str]


@dataclass
class Document:
    """One spine document converted to top-level blocks."""

    path: str
    linear: bool
    blocks: list[dict] = field(default_factory=list)
    # Element id -> index of the top-level block that holds it.
    anchors: dict[str, int] = field(default_factory=dict)
    # Page-break labels and the block they precede.
    markers: list[tuple[str, int]] = field(default_factory=list)


@dataclass
class Location:
    linear: bool
    href: str
    blocks: list[dict]
    text: str
    section: str


@dataclass
class EpubBook:
    title: str | None
    creators: list[str]
    language: str | None
    locations: list[Location]
    # (href, fragment, location, block); an empty fragment is the file start.
    anchors: list[tuple[str, str, int, int]]
    # (depth, title, location, block); location is None for a missing target.
    contents: list[ContentsEntry]
    # (label, location, block)
    page_markers: list[tuple[str, int, int]]
    # (resource id, archive path, media type, width, height)
    resources: list[tuple[str, str, str, int, int]]


def runs_text(runs: list[dict]) -> str:
    return "".join(run.get("text", "\n" if "break" in run else "") for run in runs)


def block_text(block: dict) -> str:
    kind = block["type"]
    if kind in {"heading", "paragraph"}:
        return runs_text(block["content"])
    if kind == "code":
        return block["text"]
    if kind == "list":
        start = block.get("start", 1)
        labels = block.get("labels")
        return "\n".join(
            (
                f"{labels[number]} "
                if labels
                else f"{start + number}. "
                if block["ordered"]
                else "- "
            )
            + "\n".join(block_text(child) for child in item)
            for number, item in enumerate(block["items"])
        )
    if kind == "quote":
        return "\n\n".join(block_text(child) for child in block["blocks"])
    if kind == "table":
        lines = [runs_text(block["caption"])] if block.get("caption") else []
        lines += [
            " | ".join(runs_text(cell["content"]) for cell in row)
            for row in block["rows"]
        ]
        return "\n".join(lines)
    if kind == "figure":
        parts = [block_text(child) for child in block["blocks"]]
        parts.append(runs_text(block.get("caption", [])))
        return "\n\n".join(part for part in parts if part)
    return ""


def block_weight(block: dict) -> int:
    images = sum(1 for _ in iter_images(block))
    return len(block_text(block)) + IMAGE_WEIGHT * images


def iter_images(block: dict) -> Iterator[str]:
    kind = block["type"]
    if kind == "image":
        yield block["resource"]
    for runs in inline_lists(block):
        for run in runs:
            if "image" in run:
                yield run["image"]
    for child in child_blocks(block):
        yield from iter_images(child)


def child_blocks(block: dict) -> Iterator[dict]:
    if block["type"] == "list":
        for item in block["items"]:
            yield from item
    elif block["type"] in {"quote", "figure"}:
        yield from block["blocks"]


def inline_lists(block: dict) -> Iterator[list[dict]]:
    if block["type"] in {"heading", "paragraph"}:
        yield block["content"]
    elif block["type"] == "table":
        if block.get("caption"):
            yield block["caption"]
        for row in block["rows"]:
            for cell in row:
                yield cell["content"]
    elif block["type"] == "figure" and block.get("caption"):
        yield block["caption"]


def tidy(runs: list[dict]) -> list[dict]:
    """Collapse whitespace across runs, merge equal neighbours, drop empties."""
    result: list[dict] = []
    for run in runs:
        if "text" in run:
            text = WHITESPACE.sub(" ", run["text"])
            previous = result[-1] if result else None
            if text.startswith(" ") and (
                previous is None
                or "break" in previous
                or ("text" in previous and previous["text"].endswith(" "))
            ):
                text = text.lstrip(" ")
            if not text:
                continue
            run = run | {"text": text}
            if (
                previous is not None
                and "text" in previous
                and (previous.get("marks") or frozenset())
                == (run.get("marks") or frozenset())
                and previous.get("href") == run.get("href")
                and previous.get("url") == run.get("url")
            ):
                previous["text"] += text
                continue
        elif "break" in run:
            if result and "text" in result[-1]:
                result[-1]["text"] = result[-1]["text"].rstrip(" ")
                if not result[-1]["text"]:
                    result.pop()
            if not result or "break" in result[-1]:
                continue
        result.append(dict(run))
    while result and "break" in result[-1]:
        result.pop()
    if result and "text" in result[-1]:
        result[-1]["text"] = result[-1]["text"].rstrip(" ")
        if not result[-1]["text"]:
            result.pop()
    for run in result:
        if not run.get("marks"):
            run.pop("marks", None)
        else:
            run["marks"] = sorted(run["marks"])
    # Spacer elements often hold only a no-break space.
    if not any("image" in run or run.get("text", "").strip() for run in result):
        return []
    return result


class DocumentReader:
    """Convert one XHTML document into allowlisted blocks."""

    def __init__(self, book: EpubReader, path: str, linear: bool) -> None:
        self.book = book
        self.document = Document(path, linear)
        self.pending: list[str] = []
        self.pending_markers: list[str] = []

    def read(self, root: Element) -> Document:
        body = (
            root
            if local_name(root.tag) == "body"
            else next(
                (child for child in root if local_name(child.tag) == "body"), None
            )
        )
        if body is not None:
            for block in self.blocks(body, 0):
                self.add(block)
        last = max(len(self.document.blocks) - 1, 0)
        for name in self.pending:
            self.document.anchors.setdefault(name, last)
        for label in self.pending_markers:
            self.document.markers.append((label, last))
        return self.document

    def add(self, block: dict) -> None:
        index = len(self.document.blocks)
        for name in block.pop("_ids", []):
            self.document.anchors.setdefault(name, index)
        for label in block.pop("_markers", []):
            self.document.markers.append((label, index))
        self.document.blocks.append(block)

    def finish(self, block: dict, children: list[dict] | None = None) -> dict:
        """Attach ids and page markers seen so far to a completed block."""
        ids = []
        markers = []
        for child in children or []:
            ids += child.pop("_ids", [])
            markers += child.pop("_markers", [])
        ids += self.pending
        markers += self.pending_markers
        self.pending = []
        self.pending_markers = []
        if ids:
            block["_ids"] = ids
        if markers:
            block["_markers"] = markers
        return block

    def note(self, element: Element) -> bool:
        """Record an element's id and page-break role; True for a page break."""
        if name := element.get("id"):
            self.pending.append(name)
        kinds = (element.get(f"{OPS}type") or "").split()
        if "pagebreak" in kinds or element.get("role") == "doc-pagebreak":
            label = " ".join(
                (
                    element.get("title")
                    or element.get("aria-label")
                    or plain_text(element)
                ).split()
            )
            if label:
                self.pending_markers.append(label)
            return True
        return False

    def is_block(self, element: Element) -> bool:
        tag = local_name(element.tag)
        if tag in BLOCKS or tag == "img" or tag == "svg":
            return True
        if tag in DROPPED or tag in MARKS or tag in {"a", "span", "br"}:
            return False
        # Unknown elements behave as containers when they hold blocks.
        return any(local_name(child.tag) in BLOCKS for child in element.iter())

    def blocks(self, element: Element, depth: int) -> list[dict]:
        """Blocks for an element's children, with loose text in paragraphs."""
        if depth > MAX_NESTING:
            raise EpubError("This EPUB nests its content too deeply.")
        result: list[dict] = []
        loose: list[dict] = []

        def flush() -> None:
            runs = tidy(loose)
            loose.clear()
            if runs:
                result.append(self.finish({"type": "paragraph", "content": runs}))

        if element.text:
            loose.append({"text": element.text})
        for child in element:
            tag = local_name(child.tag)
            if tag in DROPPED:
                pass
            elif self.is_block(child):
                flush()
                result.extend(self.block(child, depth + 1))
            else:
                loose.extend(self.inline(child, frozenset(), {}, depth + 1))
            if child.tail:
                loose.append({"text": child.tail})
        flush()
        return result

    def block(self, element: Element, depth: int) -> list[dict]:
        tag = local_name(element.tag)
        if self.note(element):
            return []
        if tag in {"div", "p"} and self.is_code_block(element):
            text = self.code_text(element, depth).strip("\n").rstrip()
            return [self.finish({"type": "code", "text": text})] if text.strip() else []
        if tag in HEADINGS:
            runs = tidy(self.inline_children(element, frozenset(), {}, depth))
            return (
                [
                    self.finish(
                        {"type": "heading", "level": HEADINGS[tag], "content": runs}
                    )
                ]
                if runs
                else []
            )
        if tag in PARAGRAPHS:
            if any(self.is_block(child) for child in element):
                return self.blocks(element, depth)
            marks = frozenset({"strong"}) if tag == "dt" else frozenset()
            runs = tidy(self.inline_children(element, marks, {}, depth))
            return [self.finish({"type": "paragraph", "content": runs})] if runs else []
        if tag in {"ul", "ol", "menu"}:
            items = []
            for child in element:
                if local_name(child.tag) == "li":
                    self.note(child)
                    blocks = self.blocks(child, depth + 1)
                    if blocks:
                        items.append(blocks)
            if not items:
                return []
            children = [b for item in items for b in item]
            block = {"type": "list", "ordered": tag == "ol", "items": items}
            labels = [list_label(item) for item in items]
            if all(labels):
                # The book numbers its own items; show its labels, not ours.
                block["labels"] = labels
                for item in items:
                    item.pop(0)
            if tag == "ol":
                try:
                    block["start"] = int(element.get("start", "1"))
                except ValueError:
                    block["start"] = 1
            return [self.finish(block, children)]
        if tag == "dl":
            return self.blocks(element, depth)
        if tag == "blockquote":
            children = self.blocks(element, depth)
            return (
                [self.finish({"type": "quote", "blocks": children}, children)]
                if children
                else []
            )
        if tag == "pre":
            text = code_lines(self.preformatted(element).removeprefix("\n"))
            return [self.finish({"type": "code", "text": text})] if text.strip() else []
        if tag == "table":
            return self.table(element, depth)
        if tag == "figure":
            caption: list[dict] = []
            children: list[dict] = []
            for child in element:
                if local_name(child.tag) == "figcaption":
                    self.note(child)
                    caption = tidy(self.inline_children(child, frozenset(), {}, depth))
                elif local_name(child.tag) not in DROPPED:
                    wrapper = Element("div")
                    wrapper.append(child)
                    children += self.blocks(wrapper, depth + 1)
            if not children and not caption:
                return []
            block = {"type": "figure", "blocks": children}
            if caption:
                block["caption"] = caption
            return [self.finish(block, children)]
        if tag == "hr":
            return [self.finish({"type": "rule"})]
        if tag == "img":
            return self.image_block(element)
        if tag == "svg":
            # Only a raster image wrapped in SVG, as on many cover pages.
            for child in element.iter():
                if local_name(child.tag) == "image":
                    href = child.get(f"{XLINK}href") or child.get("href")
                    if resource := self.book.image(self.document.path, href):
                        return [
                            self.finish(
                                {"type": "image", "resource": resource, "alt": ""}
                            )
                        ]
            return []
        return self.blocks(element, depth)

    def image_block(self, element: Element) -> list[dict]:
        alt = " ".join((element.get("alt") or "").split())
        resource = self.book.image(self.document.path, element.get("src"))
        if resource:
            return [self.finish({"type": "image", "resource": resource, "alt": alt})]
        if alt:
            return [self.finish({"type": "paragraph", "content": [{"text": alt}]})]
        return []

    def table(self, element: Element, depth: int) -> list[dict]:
        rows = []
        caption: list[dict] = []
        for part in element:
            tag = local_name(part.tag)
            if tag == "caption":
                caption = tidy(self.inline_children(part, frozenset(), {}, depth))
            elif tag in {"thead", "tbody", "tfoot"}:
                rows += [row for row in part if local_name(row.tag) == "tr"]
            elif tag == "tr":
                rows.append(part)
        table_rows = []
        for row in rows:
            self.note(row)
            cells = []
            for cell in row:
                tag = local_name(cell.tag)
                if tag in {"td", "th"}:
                    self.note(cell)
                    content = tidy(
                        self.inline_children(cell, frozenset(), {}, depth + 1)
                    )
                    cells.append({"header": tag == "th", "content": content})
            if cells:
                table_rows.append(cells)
        if not table_rows:
            return []
        block = {"type": "table", "rows": table_rows}
        if caption:
            block["caption"] = caption
        return [self.finish(block)]

    @staticmethod
    def is_code_block(element: Element) -> bool:
        return any(
            CODE_BLOCK_CLASSES.fullmatch(name)
            for name in (element.get("class") or "").split()
        )

    @staticmethod
    def is_code_inline(element: Element) -> bool:
        return any(
            CODE_INLINE_CLASS.search(name)
            for name in (element.get("class") or "").split()
        )

    def code_text(self, element: Element, depth: int) -> str:
        """Code text, one line per child block, with spaces kept.

        Whitespace between line elements is source indentation, not code.
        """
        if depth > MAX_NESTING:
            raise EpubError("This EPUB nests its content too deeply.")
        if not any(self.is_block(child) for child in element):
            return code_lines(self.preformatted(element).strip("\n"))
        lines = []
        for child in element:
            if local_name(child.tag) in DROPPED or self.note(child):
                continue
            if self.is_block(child):
                lines.append(self.code_text(child, depth + 1))
        return "\n".join(lines)

    def preformatted(self, element: Element) -> str:
        parts = [element.text or ""]
        for child in element:
            tag = local_name(child.tag)
            if self.note(child) or tag in DROPPED:
                pass
            elif tag == "br":
                parts.append("\n")
            else:
                parts.append(self.preformatted(child))
            parts.append(child.tail or "")
        return "".join(parts)

    def inline_children(
        self, element: Element, marks: frozenset[str], link: dict, depth: int
    ) -> list[dict]:
        if depth > MAX_NESTING:
            raise EpubError("This EPUB nests its content too deeply.")
        runs: list[dict] = []
        if element.text:
            runs.append({"text": element.text, "marks": marks, **link})
        for child in element:
            runs += self.inline(child, marks, link, depth + 1)
            if child.tail:
                runs.append({"text": child.tail, "marks": marks, **link})
        return runs

    def inline(
        self, element: Element, marks: frozenset[str], link: dict, depth: int
    ) -> list[dict]:
        tag = local_name(element.tag)
        if tag in DROPPED or self.note(element):
            return []
        if tag == "br":
            return [{"break": True}]
        if tag == "img":
            alt = " ".join((element.get("alt") or "").split())
            if resource := self.book.image(self.document.path, element.get("src")):
                return [{"image": resource, "alt": alt}]
            return [{"text": alt, "marks": marks, **link}] if alt else []
        if tag == "svg":
            return []
        if tag in MARKS:
            marks = marks | {MARKS[tag]}
        elif tag == "span" and self.is_code_inline(element):
            marks = marks | {"code"}
        if tag == "a" and (href := element.get("href") or element.get(f"{XLINK}href")):
            if url := external_url(href):
                link = {"url": url}
            elif target := resolve(self.document.path, href):
                link = {"href": target}
        runs = self.inline_children(element, marks, link, depth)
        if tag in BLOCKS and runs:
            # Block content inside a table cell or heading reads as lines.
            return [{"break": True}, *runs, {"break": True}]
        return runs


def raster_image(data: bytes) -> tuple[str, int, int] | None:
    """(media type, width, height) for a PNG, JPEG, GIF or WebP within limits.

    The type comes from the image data, never from a name or a manifest.
    Only the header is read; nothing is decoded.
    """
    try:
        with Image.open(BytesIO(data), formats=list(IMAGE_TYPES.values())) as picture:
            actual, (width, height) = picture.format, picture.size
    except UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError:
        return None
    media_type = next(
        (name for name, kind in IMAGE_TYPES.items() if kind == actual), None
    )
    if (
        media_type is None
        or not 0 < width <= MAX_IMAGE_SIDE
        or not 0 < height <= MAX_IMAGE_SIDE
        or width * height > MAX_IMAGE_PIXELS
    ):
        return None
    return media_type, width, height


def code_lines(text: str) -> str:
    """Drop trailing spaces on each line, which only source layout adds."""
    return "\n".join(line.rstrip() for line in text.split("\n")).rstrip()


def list_label(item: list[dict]) -> str | None:
    """The label an item starts with, such as "a.", when the book writes one."""
    if item and item[0]["type"] == "paragraph":
        text = runs_text(item[0]["content"]).strip()
        if LIST_LABEL.fullmatch(text):
            return text
    return None


class EpubReader:
    """Validate an EPUB package and convert it to locations.

    Use read_documents() to convert the spine with progress, then finish().
    """

    def __init__(self, file: str | Path | BinaryIO) -> None:
        self.archive = Archive(file)
        self.images: dict[str, str | None] = {}
        self.resources: list[tuple[str, str, str, int, int]] = []
        self.documents: list[Document] = []
        self.text_chars = 0
        try:
            self.check_mimetype()
            self.read_package()
            self.check_encryption()
        except BaseException:
            self.archive.close()
            raise

    def close(self) -> None:
        self.archive.close()

    def check_mimetype(self) -> None:
        if not self.archive.has("mimetype"):
            raise EpubError("This ZIP file is not an EPUB: it has no mimetype file.")
        if self.archive.read("mimetype", 64).strip() != EPUB_MIMETYPE:
            raise EpubError("This ZIP file is not an EPUB.")

    def check_encryption(self) -> None:
        if not self.archive.has("META-INF/encryption.xml"):
            return
        root = self.archive.xml("META-INF/encryption.xml")
        for entry in root.iter():
            if local_name(entry.tag) != "encrypteddata":
                continue
            methods = [
                node.get("Algorithm")
                for node in entry
                if local_name(node.tag) == "encryptionmethod"
            ]
            references = [
                resolve("", node.get("URI", ""))
                for node in entry.iter()
                if local_name(node.tag) == "cipherreference"
            ]
            if (
                len(methods) != 1
                or methods[0] not in FONT_OBFUSCATION
                or not references
                or any(
                    reference is None
                    or reference[1]
                    or self.manifest_paths.get(reference[0]) is None
                    or self.manifest_paths[reference[0]].media_type not in FONT_TYPES
                    for reference in references
                )
            ):
                raise EpubError(
                    "This EPUB is protected by DRM. Foliotrace can only "
                    "import EPUBs without copy protection."
                )

    def read_package(self) -> None:
        container = self.archive.xml("META-INF/container.xml")
        rootfile = next(
            (
                element.get("full-path")
                for element in container.iter()
                if local_name(element.tag) == "rootfile"
                and element.get("media-type", "application/oebps-package+xml")
                == "application/oebps-package+xml"
                and element.get("full-path")
            ),
            None,
        )
        if not rootfile:
            raise EpubError("This EPUB does not name its package file.")
        self.package_path = Archive.member_name(rootfile)
        package = self.archive.xml(self.package_path)
        sections = {local_name(child.tag): child for child in package}
        metadata = sections.get("metadata")
        manifest = sections.get("manifest")
        spine = sections.get("spine")
        if manifest is None or spine is None:
            raise EpubError("This EPUB package has no manifest or spine.")

        self.title: str | None = None
        self.creators: list[str] = []
        self.language: str | None = None
        fixed_layout = False
        if metadata is not None:
            for element in metadata.iter():
                tag = local_name(element.tag)
                if tag not in {"title", "creator", "language", "meta"}:
                    continue
                text = plain_text(element)
                if tag == "title" and text and self.title is None:
                    self.title = text
                elif tag == "creator" and text:
                    self.creators.append(text)
                elif tag == "language" and text and self.language is None:
                    self.language = text
                elif (
                    tag == "meta"
                    and element.get("property") == "rendition:layout"
                    and text == "pre-paginated"
                ):
                    fixed_layout = True

        self.manifest: dict[str, ManifestItem] = {}
        for item in manifest:
            if local_name(item.tag) != "item":
                continue
            identifier, href = item.get("id"), item.get("href")
            target = resolve(self.package_path, href) if href else None
            if identifier and target and not target[1]:
                self.manifest[identifier] = ManifestItem(
                    target[0],
                    (item.get("media-type") or "").split(";")[0].strip().lower(),
                    set((item.get("properties") or "").split()),
                )
        self.manifest_paths = {item.path: item for item in self.manifest.values()}

        self.spine: list[tuple[ManifestItem, bool]] = []
        pre_paginated = 0
        for itemref in spine:
            if local_name(itemref.tag) != "itemref":
                continue
            item = self.manifest.get(itemref.get("idref") or "")
            if item is None or item.media_type not in XHTML_TYPES:
                continue
            linear = itemref.get("linear", "yes").strip() != "no"
            self.spine.append((item, linear))
            properties = (itemref.get("properties") or "").split()
            if "rendition:layout-pre-paginated" in properties:
                pre_paginated += 1
        if fixed_layout or (self.spine and pre_paginated == len(self.spine)):
            raise EpubError(
                "This is a fixed-layout EPUB. Foliotrace supports reflowable EPUBs."
            )
        if not any(linear for _, linear in self.spine):
            raise EpubError("This EPUB has no readable chapters.")
        nav = next(
            (item for item in self.manifest.values() if "nav" in item.properties), None
        )
        ncx = self.manifest.get(spine.get("toc") or "")
        if ncx is None:
            ncx = next(
                (
                    item
                    for item in self.manifest.values()
                    if item.media_type == "application/x-dtbncx+xml"
                ),
                None,
            )
        self.nav_path = nav.path if nav else None
        self.ncx_path = ncx.path if ncx else None

    def image(self, base: str, href: str | None) -> str | None:
        """A resource id for a validated raster image, or None."""
        target = resolve(base, href) if href else None
        if target is None:
            return None
        path = target[0]
        if path in self.images:
            return self.images[path]
        self.images[path] = None
        item = self.manifest_paths.get(path)
        expected = IMAGE_TYPES.get(item.media_type) if item else None
        if expected is None or not 0 <= self.archive.size(path) <= MAX_IMAGE_BYTES:
            # Missing (size -1), unlisted or oversized images are left out.
            return None
        checked = raster_image(self.archive.read(path, MAX_IMAGE_BYTES))
        if checked is None or IMAGE_TYPES[checked[0]] != expected:
            return None
        media_type, width, height = checked
        resource = f"r{len(self.resources) + 1}"
        self.resources.append((resource, path, media_type, width, height))
        self.images[path] = resource
        return resource

    @property
    def total(self) -> int:
        return len(self.spine)

    def read_documents(self) -> Iterator[int]:
        """Convert spine documents in order, yielding the count done."""
        ordered = [entry for entry in self.spine if entry[1]] + [
            entry for entry in self.spine if not entry[1]
        ]
        seen = set()
        for number, (item, linear) in enumerate(ordered, start=1):
            if item.path not in seen:
                seen.add(item.path)
                root = self.archive.xml(item.path)
                document = DocumentReader(self, item.path, linear).read(root)
                self.text_chars += sum(len(block_text(b)) for b in document.blocks)
                if self.text_chars > MAX_TEXT_CHARS:
                    raise EpubError("This EPUB has more text than Foliotrace allows.")
                self.documents.append(document)
            yield number

    def finish(self) -> EpubBook:
        if self.resources and self.text_chars < MIN_BOOK_TEXT:
            raise EpubError(
                "This EPUB is mostly images. Foliotrace needs text to search and cite."
            )
        if not any(
            block_text(block).strip()
            for document in self.documents
            for block in document.blocks
        ):
            raise EpubError("This EPUB has no readable text.")
        locations, places = split_locations(self.documents)
        if len(locations) > MAX_LOCATIONS:
            raise EpubError("This EPUB is too long for Foliotrace.")

        anchors: dict[tuple[str, str], tuple[int, int]] = {}
        for document in self.documents:
            start = places.get((document.path, 0))
            if start is None:
                continue
            anchors[(document.path, "")] = start
            for name, index in document.anchors.items():
                anchors[(document.path, name)] = places.get(
                    (document.path, index), start
                )

        def target(path: str, fragment: str) -> tuple[int, int] | None:
            # A missing fragment falls back to the start of its file.
            return anchors.get((path, fragment)) or anchors.get((path, ""))

        for location in locations:
            for block in location.blocks:
                resolve_links(block, target)

        contents, page_list = self.navigation(target)
        if not contents:
            contents: list[ContentsEntry] = [
                (0, runs_text(block["content"]), number, index)
                for number, location in enumerate(locations, start=1)
                if location.linear
                for index, block in enumerate(location.blocks)
                if block["type"] == "heading" and block["level"] <= 2
            ]
        markers = page_list or [
            (label, *places[(document.path, index)])
            for document in self.documents
            for label, index in document.markers
            if (document.path, index) in places
        ]
        assign_sections(locations, contents)
        return EpubBook(
            title=self.title,
            creators=self.creators,
            language=self.language,
            locations=locations,
            anchors=[
                (path, fragment, *place) for (path, fragment), place in anchors.items()
            ],
            contents=contents,
            page_markers=markers,
            resources=self.resources,
        )

    def navigation(
        self, target
    ) -> tuple[list[ContentsEntry], list[tuple[str, int, int]]]:
        """Contents and page list from EPUB 3 navigation, else the EPUB 2 NCX."""
        contents: list[ContentsEntry] = []
        pages: list[tuple[str, int, int]] = []
        if self.nav_path and self.archive.has(self.nav_path):
            root = self.archive.xml(self.nav_path)
            for nav in root.iter():
                if local_name(nav.tag) != "nav":
                    continue
                kinds = (nav.get(f"{OPS}type") or "").split()
                lists = [child for child in nav if local_name(child.tag) == "ol"]
                if "toc" in kinds and not contents:
                    for ordered in lists:
                        self.nav_entries(ordered, 0, target, contents)
                elif "page-list" in kinds and not pages:
                    entries: list[ContentsEntry] = []
                    for ordered in lists:
                        self.nav_entries(ordered, 0, target, entries)
                    pages = [
                        (title, location, block)
                        for _, title, location, block in entries
                        if location is not None and block is not None
                    ]
        if not contents and self.ncx_path and self.archive.has(self.ncx_path):
            root = self.archive.xml(self.ncx_path)
            for element in root:
                tag = local_name(element.tag)
                if tag == "navmap":
                    self.ncx_points(element, 0, target, contents)
                elif tag == "pagelist" and not pages:
                    for point in element:
                        if local_name(point.tag) == "pagetarget":
                            title, place = self.ncx_entry(point, target)
                            if title and place:
                                pages.append((title, *place))
        return contents, pages

    def nav_entries(self, ordered: Element, depth: int, target, out: list) -> None:
        if depth > MAX_NESTING:
            raise EpubError("This EPUB nests its contents too deeply.")
        assert self.nav_path is not None
        for item in ordered:
            if local_name(item.tag) != "li":
                continue
            label = next(
                (child for child in item if local_name(child.tag) in {"a", "span"}),
                None,
            )
            if label is not None:
                title = plain_text(label)
                place = None
                href = label.get("href")
                if (
                    local_name(label.tag) == "a"
                    and href
                    and (resolved := resolve(self.nav_path, href))
                ):
                    place = target(*resolved)
                if title:
                    out.append((depth, title, *(place or (None, None))))
            for child in item:
                if local_name(child.tag) == "ol":
                    self.nav_entries(child, depth + 1, target, out)

    def ncx_entry(self, point: Element, target) -> tuple[str, tuple[int, int] | None]:
        assert self.ncx_path is not None
        title = ""
        place = None
        for child in point:
            tag = local_name(child.tag)
            if tag == "navlabel":
                title = plain_text(child)
            elif (
                tag == "content"
                and (src := child.get("src"))
                and (resolved := resolve(self.ncx_path, src))
            ):
                place = target(*resolved)
        return title, place

    def ncx_points(self, parent: Element, depth: int, target, out: list) -> None:
        if depth > MAX_NESTING:
            raise EpubError("This EPUB nests its contents too deeply.")
        for point in parent:
            if local_name(point.tag) != "navpoint":
                continue
            title, place = self.ncx_entry(point, target)
            if title:
                out.append((depth, title, *(place or (None, None))))
            self.ncx_points(point, depth + 1, target, out)


def resolve_links(block: dict, target) -> None:
    for runs in inline_lists(block):
        for run in runs:
            if "href" in run:
                place = target(*run.pop("href"))
                if place:
                    run["link"] = {"location": place[0], "block": place[1]}
    for child in child_blocks(block):
        resolve_links(child, target)


def split_runs(runs: list[dict], limit: int) -> list[list[dict]]:
    """Split inline runs into pieces of at most about limit characters."""
    chunks: list[list[dict]] = [[]]
    size = 0
    for run in runs:
        if "text" not in run:
            chunks[-1].append(run)
            size += 1
            continue
        text = run["text"]
        start = 0
        while size + len(text) - start > limit:
            room = limit - size
            cut = text.rfind(" ", start, start + room)
            if cut <= start:
                if size:
                    chunks.append([])
                    size = 0
                    continue
                cut = start + room
            chunks[-1].append(run | {"text": text[start:cut].rstrip()})
            start = cut
            while start < len(text) and text[start].isspace():
                start += 1
            chunks.append([])
            size = 0
        if start < len(text):
            chunks[-1].append(run | {"text": text[start:]})
            size += len(text) - start
    return [chunk for chunk in chunks if chunk]


def split_large(block: dict) -> list[dict]:
    """Split an unusually large block into pieces of whole structures."""
    if block_weight(block) <= LOCATION_MAXIMUM:
        return [block]
    kind = block["type"]
    if kind == "paragraph":
        return [
            {"type": "paragraph", "content": piece}
            for piece in split_runs(block["content"], LOCATION_TARGET)
        ]
    if kind == "code":
        pieces, lines = [], []
        size = 0
        for line in block["text"].split("\n"):
            if lines and size + len(line) > LOCATION_TARGET:
                pieces.append({"type": "code", "text": "\n".join(lines)})
                lines, size = [], 0
            lines.append(line)
            size += len(line) + 1
        pieces.append({"type": "code", "text": "\n".join(lines)})
        return pieces
    if kind == "list":
        groups = group(block["items"], lambda item: sum(block_weight(b) for b in item))
        pieces, offset = [], 0
        for items in groups:
            piece = {"type": "list", "ordered": block["ordered"], "items": items}
            if block.get("labels"):
                piece["labels"] = block["labels"][offset : offset + len(items)]
            if block["ordered"]:
                piece["start"] = block.get("start", 1) + offset
            pieces.append(piece)
            offset += len(items)
        return pieces
    if kind == "table":
        groups = group(
            block["rows"], lambda row: sum(len(runs_text(c["content"])) for c in row)
        )
        pieces = [{"type": "table", "rows": rows} for rows in groups]
        if block.get("caption"):
            pieces[0]["caption"] = block["caption"]
        return pieces
    if kind in {"quote", "figure"}:
        groups = group(block["blocks"], block_weight)
        pieces = [{"type": kind, "blocks": blocks} for blocks in groups]
        if block.get("caption"):
            pieces[-1]["caption"] = block["caption"]
        return pieces
    return [block]


def group[T](items: list[T], weight) -> list[list[T]]:
    groups: list[list[T]] = [[]]
    size = 0
    for item in items:
        item_size = weight(item)
        if groups[-1] and size + item_size > LOCATION_TARGET:
            groups.append([])
            size = 0
        groups[-1].append(item)
        size += item_size
    return groups


def split_locations(
    documents: list[Document],
) -> tuple[list[Location], dict[tuple[str, int], tuple[int, int]]]:
    """Group blocks into locations; map (file, block) to (location, block)."""
    locations: list[Location] = []
    places: dict[tuple[str, int], tuple[int, int]] = {}
    waiting: list[tuple[str, int]] = []
    for document in documents:
        if not document.blocks:
            # An empty file still resolves, to whatever comes next.
            waiting.append((document.path, 0))
            continue
        # Each file starts a location: chapter files are natural boundaries.
        groups: list[list[dict]] = [[]]
        size = 0
        for index, block in enumerate(document.blocks):
            for number, piece in enumerate(split_large(block)):
                weight = block_weight(piece)
                if groups[-1] and (
                    size + weight > LOCATION_MAXIMUM
                    or (size >= LOCATION_MINIMUM and size + weight > LOCATION_TARGET)
                    or (piece["type"] == "heading" and size >= LOCATION_MINIMUM)
                ):
                    groups.append([])
                    size = 0
                if number == 0:
                    place = (len(locations) + len(groups), len(groups[-1]))
                    places[(document.path, index)] = place
                    for key in waiting:
                        places[key] = place
                    waiting = []
                groups[-1].append(piece)
                size += weight
        locations += [
            Location(
                document.linear,
                document.path,
                blocks,
                "\n\n".join(text for text in map(block_text, blocks) if text),
                "",
            )
            for blocks in groups
        ]
    if waiting and locations:
        end = (len(locations), len(locations[-1].blocks) - 1)
        for key in waiting:
            places[key] = end
    return locations, places


def assign_sections(locations: list[Location], contents: list[ContentsEntry]) -> None:
    """Name each location's section after Contents, else its last heading."""
    starts = sorted(
        (location, block, title)
        for _, title, location, block in contents
        if location is not None and block is not None
    )
    position = 0
    section = ""
    heading = ""
    for number, location in enumerate(locations, start=1):
        while position < len(starts) and starts[position][:2] <= (number, 0):
            section = starts[position][2]
            position += 1
        if location.blocks and location.blocks[0]["type"] == "heading":
            heading = runs_text(location.blocks[0]["content"])
        location.section = section or heading
        for block in location.blocks[1:]:
            if block["type"] == "heading":
                heading = runs_text(block["content"])
