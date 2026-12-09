import asyncio
import json
import sqlite3
import warnings
import zipfile
from contextlib import closing
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

import httpx
from PIL import Image

from backend import epub, main
from backend.epub import EpubError, EpubReader
from backend.library import EPUB_BOOK_TABLES, Library

XHTML = (
    '<?xml version="1.0" encoding="utf-8"?>\n'
    '<html xmlns="http://www.w3.org/1999/xhtml" '
    'xmlns:epub="http://www.idpf.org/2007/ops"><head><title>t</title></head>'
    "<body>{body}</body></html>"
)
FILLER = " ".join(["Decorators wrap a function to add behaviour."] * 6)


def request(method: str, url: str, **kwargs) -> httpx.Response:
    async def send() -> httpx.Response:
        transport = httpx.ASGITransport(app=main.app)
        async with httpx.AsyncClient(
            transport=transport, base_url="http://127.0.0.1:8000"
        ) as client:
            return await client.request(method, url, **kwargs)

    return asyncio.run(send())


def png(width=4, height=3) -> bytes:
    output = BytesIO()
    Image.new("RGB", (width, height), "white").save(output, "PNG")
    return output.getvalue()


def make_epub(
    chapters: list[tuple[str, str]] | None = None,
    *,
    nav: str | None = None,
    ncx: str | None = None,
    extra_files: dict[str, bytes | str] | None = None,
    extra_manifest: str = "",
    spine: str | None = None,
    metadata: str = "",
    mimetype: bytes | None = b"application/epub+zip",
    member_names: list[str] | None = None,
) -> bytes:
    """Build an EPUB in memory. chapters are (file name, body XHTML)."""
    chapters = chapters or [
        ("ch1.xhtml", f"<h1>Chapter 1</h1><p>{FILLER}</p>"),
    ]
    files: dict[str, bytes | str] = {
        "META-INF/container.xml": (
            '<?xml version="1.0"?><container version="1.0" '
            'xmlns="urn:oasis:names:tc:opendocument:xmlns:container"><rootfiles>'
            '<rootfile full-path="OEBPS/content.opf" '
            'media-type="application/oebps-package+xml"/></rootfiles></container>'
        )
    }
    manifest = [
        f'<item id="c{number}" href="{name}" media-type="application/xhtml+xml"/>'
        for number, (name, _) in enumerate(chapters)
    ]
    for name, body in chapters:
        files[f"OEBPS/{name}"] = XHTML.format(body=body)
    if nav is not None:
        files["OEBPS/nav.xhtml"] = XHTML.format(body=nav)
        manifest.append(
            '<item id="nav" href="nav.xhtml" media-type="application/xhtml+xml" '
            'properties="nav"/>'
        )
    if ncx is not None:
        files["OEBPS/toc.ncx"] = (
            '<?xml version="1.0"?><ncx xmlns="http://www.daisy.org/z3986/2005/ncx/" '
            f'version="2005-1">{ncx}</ncx>'
        )
        manifest.append(
            '<item id="ncx" href="toc.ncx" media-type="application/x-dtbncx+xml"/>'
        )
    files |= extra_files or {}
    spine = spine or "".join(
        f'<itemref idref="c{number}"/>' for number in range(len(chapters))
    )
    files["OEBPS/content.opf"] = (
        '<?xml version="1.0"?><package xmlns="http://www.idpf.org/2007/opf" '
        'version="3.0" unique-identifier="id"><metadata '
        'xmlns:dc="http://purl.org/dc/elements/1.1/">'
        '<dc:identifier id="id">x</dc:identifier><dc:title>Test Book</dc:title>'
        "<dc:creator>Ada Lovelace</dc:creator><dc:creator>Charles Babbage</dc:creator>"
        f"<dc:language>en</dc:language>{metadata}</metadata>"
        f"<manifest>{''.join(manifest)}{extra_manifest}</manifest>"
        f"<spine{' toc="ncx"' if ncx is not None else ''}>{spine}</spine></package>"
    )
    output = BytesIO()
    with zipfile.ZipFile(output, "w") as archive, warnings.catch_warnings():
        # Some cases write duplicate names on purpose.
        warnings.simplefilter("ignore", UserWarning)
        if mimetype is not None:
            archive.writestr("mimetype", mimetype, zipfile.ZIP_STORED)
        names = iter(member_names or [])
        for name, content in files.items():
            archive.writestr(next(names, name), content, zipfile.ZIP_DEFLATED)
    return output.getvalue()


def read(data: bytes) -> epub.EpubBook:
    reader = EpubReader(BytesIO(data))
    try:
        for _ in reader.read_documents():
            pass
        return reader.finish()
    finally:
        reader.close()


def all_runs(blocks: list[dict]):
    for block in blocks:
        yield from (run for runs in epub.inline_lists(block) for run in runs)
        yield from all_runs(list(epub.child_blocks(block)))


class EpubReaderTests(TestCase):
    def test_metadata_headingless_chapters_and_reading_order(self):
        book = read(
            make_epub(
                [
                    ("one.xhtml", f"<h1>Start</h1><p>{FILLER}</p>"),
                    ("two.xhtml", f"<div><p>No heading here. {FILLER}</p></div>"),
                ]
            )
        )
        self.assertEqual(book.title, "Test Book")
        self.assertEqual(book.creators, ["Ada Lovelace", "Charles Babbage"])
        self.assertEqual(book.language, "en")
        self.assertEqual(
            [location.href for location in book.locations],
            ["OEBPS/one.xhtml", "OEBPS/two.xhtml"],
        )
        self.assertIn("No heading here.", book.locations[1].text)
        self.assertEqual(book.locations[1].blocks[0]["type"], "paragraph")

    def test_epub3_navigation_resolves_nested_entries_and_same_location_anchors(self):
        nav = (
            '<nav epub:type="toc"><ol>'
            '<li><a href="ch1.xhtml">Chapter 1</a><ol>'
            '<li><a href="ch1.xhtml#later">Later</a></li>'
            '<li><a href="ch1.xhtml#missing">Missing anchor</a></li></ol></li>'
            "<li><span>Part without link</span></li>"
            '<li><a href="gone.xhtml">Gone</a></li>'
            "</ol></nav>"
        )
        book = read(
            make_epub(
                [
                    (
                        "ch1.xhtml",
                        '<h1>Chapter 1</h1><p>Intro.</p><p id="later">Later.</p>'
                        f"<p>{FILLER}</p>",
                    )
                ],
                nav=nav,
                spine='<itemref idref="c0"/><itemref idref="nav" linear="no"/>',
            )
        )
        contents = {
            title: (depth, location, block)
            for depth, title, location, block in book.contents
        }
        self.assertEqual(contents["Chapter 1"], (0, 1, 0))
        # Same location, different block: the anchor is kept exactly.
        self.assertEqual(contents["Later"], (1, 1, 2))
        # A missing fragment falls back to the start of its file.
        self.assertEqual(contents["Missing anchor"], (1, 1, 0))
        # Entries without a resolvable target stay in Contents without a link.
        self.assertEqual(contents["Part without link"], (0, None, None))
        self.assertEqual(contents["Gone"], (0, None, None))
        anchors = {
            (href, fragment): (location, block)
            for href, fragment, location, block in book.anchors
        }
        self.assertEqual(anchors[("OEBPS/ch1.xhtml", "later")], (1, 2))

    def test_epub2_ncx_is_the_fallback_for_contents_and_page_list(self):
        ncx = (
            '<navMap><navPoint id="a"><navLabel><text>Chapter One</text></navLabel>'
            '<content src="ch1.xhtml"/><navPoint id="b"><navLabel><text>Section</text>'
            '</navLabel><content src="ch1.xhtml#s"/></navPoint></navPoint></navMap>'
            '<pageList><pageTarget type="normal" value="7"><navLabel><text>vii</text>'
            '</navLabel><content src="ch1.xhtml#s"/></pageTarget></pageList>'
        )
        book = read(
            make_epub(
                [
                    (
                        "ch1.xhtml",
                        f'<p>{FILLER}</p><h2 id="s">Section</h2><p>{FILLER}</p>',
                    )
                ],
                ncx=ncx,
            )
        )
        self.assertEqual(
            [(depth, title) for depth, title, *_ in book.contents],
            [(0, "Chapter One"), (1, "Section")],
        )
        self.assertEqual(book.page_markers, [("vii", 1, 1)])
        self.assertEqual(book.locations[0].section, "Chapter One")

    def test_page_breaks_become_markers_without_entering_the_text(self):
        book = read(
            make_epub(
                [
                    (
                        "ch1.xhtml",
                        f'<p>{FILLER}</p><span epub:type="pagebreak" id="p12" '
                        f'title="12"/><p>After the break. {FILLER}</p>'
                        f'<div role="doc-pagebreak" aria-label="13">13</div><p>End.</p>',
                    )
                ]
            )
        )
        self.assertEqual([label for label, *_ in book.page_markers], ["12", "13"])
        self.assertEqual(book.page_markers[0][1:], (1, 1))
        self.assertNotIn("13\n", book.locations[0].text)
        self.assertNotIn("\n\n13", book.locations[0].text)

    def test_non_linear_files_follow_and_links_resolve_or_degrade(self):
        chapters = [
            (
                "ch1.xhtml",
                '<h1>Body</h1><p>See <a href="notes.xhtml#n1">note 1</a>, '
                '<a href="ch1.xhtml#nowhere">a stale link</a>, '
                '<a href="other.xhtml">a missing file</a>, '
                '<a href="https://example.com/x">the web</a> and '
                '<a href="javascript:alert(1)">a script</a>.</p>'
                f"<p>{FILLER}</p>",
            ),
            ("notes.xhtml", '<aside id="n1"><p>The note text.</p></aside>'),
        ]
        book = read(
            make_epub(
                chapters,
                spine='<itemref idref="c1" linear="no"/><itemref idref="c0"/>',
            )
        )
        self.assertEqual(
            [location.linear for location in book.locations], [True, False]
        )
        runs = {
            run["text"]: run
            for run in all_runs(book.locations[0].blocks)
            if "text" in run
        }
        self.assertEqual(runs["note 1"]["link"], {"location": 2, "block": 0})
        self.assertEqual(runs["a stale link"]["link"], {"location": 1, "block": 0})
        self.assertNotIn("link", runs["a missing file"])
        self.assertEqual(runs["the web"]["url"], "https://example.com/x")
        self.assertEqual(
            {key for run in runs.values() for key in run} - {"text", "marks"},
            {"link", "url"},
        )
        self.assertIn("a script", book.locations[0].text)

    def test_unsafe_markup_never_reaches_blocks_or_search_text(self):
        body = (
            '<h1 onclick="steal()">Title</h1><script>evil()</script>'
            '<style>p{color:red}</style><iframe src="https://x">frame</iframe>'
            '<form action="https://x"><input value="secret"/><p>in form</p></form>'
            '<p style="x" class="y">Safe <b>bold</b> <i>it</i> <code>code()</code>'
            f'<img src="https://tracker.example/p.png" alt=""/>. {FILLER}</p>'
            '<object data="x">obj</object><math><mi>x</mi></math>'
        )
        book = read(make_epub([("ch1.xhtml", body)]))
        stored = json.dumps([location.blocks for location in book.locations])
        for forbidden in (
            "steal",
            "evil",
            "color:red",
            "frame",
            "secret",
            "in form",
            "tracker",
            "style",
            "class",
            "obj",
        ):
            self.assertNotIn(forbidden, stored)
            self.assertNotIn(forbidden, book.locations[0].text)
        allowed = {
            "heading",
            "paragraph",
            "code",
            "list",
            "quote",
            "table",
            "figure",
            "image",
            "rule",
        }
        self.assertTrue(
            all(block["type"] in allowed for block in book.locations[0].blocks)
        )
        marks = {
            tuple(run.get("marks", ())): run["text"]
            for run in all_runs(book.locations[0].blocks)
            if "text" in run
        }
        self.assertEqual(marks[("strong",)], "bold")
        self.assertEqual(marks[("em",)], "it")
        self.assertEqual(marks[("code",)], "code()")

    def test_structures_keep_their_shape(self):
        body = (
            '<ol start="3"><li>three</li><li><p>four</p><ul><li>nested</li></ul></li></ol>'
            "<blockquote><p>quoted</p></blockquote><pre>def f():\n    return 1</pre>"
            "<table><caption>Sizes</caption><tr><th>Name</th><th>Size</th></tr>"
            "<tr><td>a</td><td>1</td></tr></table><hr/>"
            f"<dl><dt>Term</dt><dd>Meaning</dd></dl><p>{FILLER}</p>"
        )
        blocks = read(make_epub([("ch1.xhtml", body)])).locations[0].blocks
        kinds = [block["type"] for block in blocks]
        self.assertEqual(kinds[:5], ["list", "quote", "code", "table", "rule"])
        self.assertEqual(blocks[0]["start"], 3)
        self.assertEqual(blocks[0]["items"][1][1]["type"], "list")
        self.assertEqual(blocks[2]["text"], "def f():\n    return 1")
        self.assertTrue(blocks[3]["rows"][0][0]["header"])
        self.assertEqual(epub.runs_text(blocks[3]["caption"]), "Sizes")
        self.assertEqual(blocks[5]["content"][0]["marks"], ["strong"])

    def test_publisher_code_lists_and_spacers_read_cleanly(self):
        # Springer and Apress markup: no <pre>, one div per code line, item
        # labels written by the book, spacer divs holding a no-break space.
        body = (
            '<div class="Para">Compile it:<div class="ProgramCode"><div class="LineGroup">'
            '<div class="FixedLine">int main()</div><div class="FixedLine">{</div>'
            '<div class="FixedLine">    return 0;   </div>'
            '<div class="FixedLine">}</div></div></div></div>'
            '<div class="OrderedList"><ol><li><div class="ItemNumber">a.</div>'
            '<div class="ItemContent"><p>First</p></div><div class="ClearBoth">\u00a0</div></li>'
            '<li><div class="ItemNumber">b.</div><div class="ItemContent"><p>Second</p>'
            "</div></li></ol></div>"
            '<p>Use <span class="EmphasisFontCategoryNonProportional ">gcc</span> and '
            '<span class="ListingTitle">plain</span>.</p>'
            '<div class="ListingTitle">Listing 1-1 is prose</div>'
            f"<p>{FILLER}</p>"
        )
        blocks = read(make_epub([("ch1.xhtml", body)])).locations[0].blocks
        self.assertEqual(epub.runs_text(blocks[0]["content"]), "Compile it:")
        self.assertEqual(
            blocks[1], {"type": "code", "text": "int main()\n{\n    return 0;\n}"}
        )
        listing = blocks[2]
        self.assertEqual(listing["labels"], ["a.", "b."])
        self.assertEqual(
            [[epub.block_text(b) for b in item] for item in listing["items"]],
            [["First"], ["Second"]],
        )
        self.assertEqual(epub.block_text(listing), "a. First\nb. Second")
        runs = blocks[3]["content"]
        self.assertEqual(
            [run.get("marks") for run in runs if run["text"] == "gcc"], [["code"]]
        )
        self.assertEqual(blocks[4]["type"], "paragraph")

    def test_lists_without_book_labels_keep_automatic_numbers(self):
        body = f"<ol><li>a. starts like a label</li><li>but this one does not</li></ol><p>{FILLER}</p>"
        listing = read(make_epub([("ch1.xhtml", body)])).locations[0].blocks[0]
        self.assertNotIn("labels", listing)

    def test_long_chapters_split_at_block_boundaries(self):
        paragraphs = "".join(f"<p>Paragraph {n}. {FILLER}</p>" for n in range(40))
        giant = "word " * 3000
        body = f"<h1>Long</h1>{paragraphs}<h2>Next part</h2><p>{giant}</p>"
        book = read(make_epub([("ch1.xhtml", body)]))
        self.assertGreater(len(book.locations), 5)
        for location in book.locations:
            self.assertLessEqual(len(location.text), epub.LOCATION_MAXIMUM + 100)
        texts = [location.text for location in book.locations]
        self.assertTrue(any(text.startswith("Next part") for text in texts))
        # No paragraph is cut between locations except the oversized one.
        for n in range(40):
            self.assertEqual(sum(f"Paragraph {n}." in text for text in texts), 1)

    def test_images_are_validated_and_given_opaque_ids(self):
        body = (
            '<img src="images/a.png" alt="Diagram"/>'
            '<img src="images/liar.jpg" alt="Mislabelled"/>'
            '<img src="images/unlisted.png" alt=""/>'
            '<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink">'
            '<image xlink:href="images/a.png"/></svg>'
            f"<p>{FILLER}</p>"
        )
        book = read(
            make_epub(
                [("ch1.xhtml", body)],
                extra_files={
                    "OEBPS/images/a.png": png(),
                    "OEBPS/images/liar.jpg": png(),
                    "OEBPS/images/unlisted.png": png(),
                },
                extra_manifest=(
                    '<item id="a" href="images/a.png" media-type="image/png"/>'
                    '<item id="b" href="images/liar.jpg" media-type="image/jpeg"/>'
                ),
            )
        )
        self.assertEqual(
            book.resources, [("r1", "OEBPS/images/a.png", "image/png", 4, 3)]
        )
        blocks = book.locations[0].blocks
        self.assertEqual(
            blocks[0], {"type": "image", "resource": "r1", "alt": "Diagram"}
        )
        # A rejected image keeps its alt text; one without alt disappears.
        self.assertEqual(epub.runs_text(blocks[1]["content"]), "Mislabelled")
        self.assertEqual(blocks[2], {"type": "image", "resource": "r1", "alt": ""})

    def test_xhtml_named_entities_and_doctype_are_accepted(self):
        doctype = (
            '<?xml version="1.0"?><!DOCTYPE html PUBLIC "-//W3C//DTD XHTML 1.1//EN" '
            '"http://www.w3.org/TR/xhtml11/DTD/xhtml11.dtd">'
            '<html xmlns="http://www.w3.org/1999/xhtml"><body>'
            f"<p>A&nbsp;B &mdash; &amp; {FILLER}</p></body></html>"
        )
        data = make_epub(extra_files={"OEBPS/ch1.xhtml": doctype})
        self.assertIn("A\u00a0B \u2014 &", read(data).locations[0].text)

    def test_rejected_books_say_why(self):
        entity_bomb = (
            '<?xml version="1.0"?><!DOCTYPE html [<!ENTITY a "aaaa">]>'
            '<html xmlns="http://www.w3.org/1999/xhtml"><body><p>&a;</p></body></html>'
        )
        external = (
            '<?xml version="1.0"?><!DOCTYPE html [<!ENTITY x SYSTEM "file:///etc/passwd">]>'
            '<html xmlns="http://www.w3.org/1999/xhtml"><body><p>&x;</p></body></html>'
        )
        drm = (
            '<encryption xmlns="urn:oasis:names:tc:opendocument:xmlns:container" '
            'xmlns:enc="http://www.w3.org/2001/04/xmlenc#"><enc:EncryptedData>'
            '<enc:EncryptionMethod Algorithm="http://www.w3.org/2001/04/xmlenc#aes128-cbc"/>'
            '<enc:CipherData><enc:CipherReference URI="OEBPS/ch1.xhtml"/></enc:CipherData>'
            "</enc:EncryptedData></encryption>"
        )
        cases = {
            "not a zip": (b"PK\x03\x04 not really", "not a valid EPUB"),
            "no mimetype": (make_epub(mimetype=None), "no mimetype"),
            "wrong mimetype": (make_epub(mimetype=b"application/zip"), "not an EPUB"),
            "drm": (make_epub(extra_files={"META-INF/encryption.xml": drm}), "DRM"),
            "fixed layout": (
                make_epub(
                    metadata='<meta property="rendition:layout">pre-paginated</meta>'
                ),
                "fixed-layout",
            ),
            "image only": (
                make_epub(
                    [("ch1.xhtml", '<img src="a.png" alt=""/>')],
                    extra_files={"OEBPS/a.png": png()},
                    extra_manifest='<item id="a" href="a.png" media-type="image/png"/>',
                ),
                "mostly images",
            ),
            "empty": (make_epub([("ch1.xhtml", "")]), "no readable text"),
            "entities": (
                make_epub(extra_files={"OEBPS/ch1.xhtml": entity_bomb}),
                "well-formed",
            ),
            "external entity": (
                make_epub(extra_files={"OEBPS/ch1.xhtml": external}),
                "well-formed",
            ),
            "traversal": (
                make_epub(member_names=["../evil.xml"]),
                "unsafe name",
            ),
            "absolute": (make_epub(member_names=["/etc/evil.xml"]), "unsafe name"),
            "dot duplicate": (
                make_epub(
                    member_names=["META-INF/container.xml", "./META-INF/container.xml"]
                ),
                "same name",
            ),
            "duplicate": (
                make_epub(
                    member_names=["META-INF/container.xml", "META-INF/container.xml"]
                ),
                "same name",
            ),
            "no linear chapters": (
                make_epub(spine='<itemref idref="c0" linear="no"/>'),
                "no readable chapters",
            ),
        }
        for name, (data, message) in cases.items():
            with self.subTest(name), self.assertRaisesRegex(EpubError, message):
                read(data)

    def test_dot_segments_in_member_names_are_normalized(self):
        data = make_epub(member_names=["./META-INF/container.xml", "OEBPS/./ch1.xhtml"])
        self.assertEqual(len(read(data).locations), 1)

    def test_font_obfuscation_alone_is_not_drm(self):
        obfuscation = (
            '<encryption xmlns="urn:oasis:names:tc:opendocument:xmlns:container" '
            'xmlns:enc="http://www.w3.org/2001/04/xmlenc#"><enc:EncryptedData>'
            '<enc:EncryptionMethod Algorithm="http://www.idpf.org/2008/embedding"/>'
            '<enc:CipherData><enc:CipherReference URI="OEBPS/font.otf"/></enc:CipherData>'
            "</enc:EncryptedData></encryption>"
        )
        book = read(
            make_epub(
                extra_manifest='<item id="font" href="font.otf" media-type="font/otf"/>',
                extra_files={
                    "META-INF/encryption.xml": obfuscation,
                    "OEBPS/font.otf": b"font",
                },
            )
        )
        self.assertEqual(len(book.locations), 1)
        with self.assertRaisesRegex(EpubError, "DRM"):
            read(
                make_epub(
                    extra_files={
                        "META-INF/encryption.xml": obfuscation.replace(
                            "font.otf", "ch1.xhtml"
                        ),
                    }
                )
            )

    def test_short_text_only_book_can_be_read(self):
        book = read(make_epub([("ch1.xhtml", "<p>A short poem.</p>")]))
        self.assertEqual(book.locations[0].text, "A short poem.")

    def test_xml_element_limit_applies_before_block_conversion(self):
        with (
            patch.object(epub, "MAX_XML_ELEMENTS", 32),
            self.assertRaisesRegex(EpubError, "too many elements"),
        ):
            read(make_epub([("ch1.xhtml", "<p>text</p>" * 40)]))

    def test_limits_count_the_bytes_actually_read(self):
        with (
            patch.object(epub, "MAX_XML_BYTES", 300),
            self.assertRaisesRegex(EpubError, "too large"),
        ):
            read(make_epub([("ch1.xhtml", f"<p>{FILLER * 3}</p>")]))
        with (
            patch.object(epub, "MAX_ENTRIES", 3),
            self.assertRaisesRegex(EpubError, "too many files"),
        ):
            read(make_epub())
        with patch.object(epub, "MAX_NESTING", 5):
            deep = "<div>" * 10 + f"<p>{FILLER}</p>" + "</div>" * 10
            with self.assertRaisesRegex(EpubError, "too deeply"):
                read(make_epub([("ch1.xhtml", deep)]))


class EpubLibraryTests(TestCase):
    def setUp(self):
        self.directory = Path(self.enterContext(TemporaryDirectory()))
        self.library = Library(self.directory)
        self.data = make_epub(
            [
                ("ch1.xhtml", f"<h1>2 Getting Started</h1><p>{FILLER}</p>"),
                (
                    "ch2.xhtml",
                    f"<h1>Metaclasses</h1><p>Metaclasses customise classes. {FILLER}</p>",
                ),
            ],
            nav='<nav epub:type="toc"><ol><li><a href="ch1.xhtml">Start</a></li>'
            '<li><a href="ch2.xhtml">Meta</a></li></ol></nav>',
            spine='<itemref idref="c0"/><itemref idref="c1"/>',
            extra_files={"OEBPS/a.png": png()},
            extra_manifest='<item id="a" href="a.png" media-type="image/png"/>',
        )

    def counts(self, book_id: str) -> dict[str, int]:
        with self.library.connect() as db:
            return {
                table: db.execute(
                    f"SELECT count(*) FROM {table} WHERE book_id = ?", (book_id,)
                ).fetchone()[0]
                for table in (*EPUB_BOOK_TABLES, "pages", "passages")
            }

    def test_import_saves_locations_search_and_the_original(self):
        events = list(self.library.import_book_events(BytesIO(self.data), "book.epub"))
        self.assertEqual(
            events[0],
            {"type": "progress", "unit": "sections", "processed": 0, "total": 2},
        )
        self.assertEqual(events[-2], {"type": "saving"})
        book = events[-1]["book"]
        self.assertEqual(book["format"], "epub")
        self.assertEqual(book["title"], "Test Book")
        self.assertEqual(book["pages"], 2)
        self.assertEqual(book["labels"], [None, None])
        self.assertEqual(
            self.library.book_path(book["id"], "epub").read_bytes(), self.data
        )
        self.assertFalse(self.library.pdf_path(book["id"]).exists())
        counts = self.counts(book["id"])
        self.assertEqual(counts["epub_locations"], 2)
        self.assertEqual(counts["epub_contents"], 2)
        self.assertEqual(counts["epub_resources"], 0)
        with self.library.connect() as db:
            creators = db.execute(
                "SELECT creators, location_version FROM epub_books WHERE book_id = ?",
                (book["id"],),
            ).fetchone()
        self.assertEqual(json.loads(creators[0]), ["Ada Lovelace", "Charles Babbage"])
        self.assertEqual(creators[1], epub.LOCATION_VERSION)
        found = self.library.find(book["id"], "metaclasses")
        self.assertEqual({hit["page"] for hit in found["results"]}, {2})
        # A leading number is a heading in an EPUB, not a PDF running head.
        found = self.library.find(book["id"], "getting started")
        self.assertEqual({hit["page"] for hit in found["results"]}, {1})

    def test_identical_bytes_reuse_the_saved_book(self):
        first = self.library.import_epub(BytesIO(self.data), "book.epub")
        before = self.counts(first["id"])
        with patch.object(
            EpubReader, "__init__", side_effect=AssertionError("reparsed")
        ):
            again = self.library.import_epub(BytesIO(self.data), "renamed.epub")
        self.assertEqual(again["id"], first["id"])
        self.assertEqual(self.counts(first["id"]), before)

    def test_a_concurrent_import_that_saved_first_wins(self):
        first = self.library.import_epub(BytesIO(self.data), "book.epub")
        before = self.counts(first["id"])
        real_book = self.library.book
        calls = iter([None])
        with patch.object(
            self.library,
            "book",
            side_effect=lambda book_id: next(calls, None) or real_book(book_id),
        ):
            again = self.library.import_epub(BytesIO(self.data), "book.epub")
        self.assertEqual(again["id"], first["id"])
        self.assertEqual(self.counts(first["id"]), before)
        self.assertTrue(self.library.book_path(first["id"], "epub").exists())

    def test_a_failed_save_leaves_nothing_behind(self):
        with (
            patch.object(
                Library, "save_epub", side_effect=sqlite3.OperationalError("disk")
            ),
            self.assertRaises(sqlite3.OperationalError),
        ):
            self.library.import_epub(BytesIO(self.data), "book.epub")
        self.assertEqual(self.library.books(), [])
        self.assertEqual(list(self.directory.glob("*.epub")), [])
        with self.library.connect() as db:
            for table in EPUB_BOOK_TABLES:
                self.assertEqual(
                    db.execute(f"SELECT count(*) FROM {table}").fetchone()[0], 0
                )

    def test_a_failed_copy_rolls_back_the_rows(self):
        real_open = Path.open

        def failing_open(path, *args, **kwargs):
            if path.suffix == ".epub" and args and args[0] == "wb":
                raise OSError("disk full")
            return real_open(path, *args, **kwargs)

        with patch.object(Path, "open", failing_open), self.assertRaises(OSError):
            self.library.import_epub(BytesIO(self.data), "book.epub")
        self.assertEqual(self.library.books(), [])
        self.assertEqual(list(self.directory.glob("*.epub")), [])

    def test_delete_removes_every_epub_trace(self):
        book = self.library.import_epub(BytesIO(self.data), "book.epub")
        self.assertTrue(self.library.delete_book(book["id"]))
        self.assertEqual(set(self.counts(book["id"]).values()), {0})
        self.assertEqual(
            list(self.directory.iterdir()), [self.directory / "library.sqlite3"]
        )

    def test_interrupted_epub_delete_is_recovered_on_start(self):
        book = self.library.import_epub(BytesIO(self.data), "book.epub")
        original = self.library.book_path(book["id"], "epub")
        aside = original.with_name(original.name + ".deleted")
        # The rollback was interrupted: the book is still saved.
        original.replace(aside)
        self.library.remove_deleted_files()
        self.assertEqual(original.read_bytes(), self.data)
        self.assertFalse(aside.exists())
        # The commit happened but the file was not removed yet.
        with self.library.connect() as db, db:
            db.execute("DELETE FROM books WHERE id = ?", (book["id"],))
        original.replace(aside)
        self.library.remove_deleted_files()
        self.assertFalse(aside.exists())
        self.assertFalse(original.exists())

    def test_old_libraries_gain_the_format_column(self):
        with sqlite3.connect(self.directory / "library.sqlite3") as db:
            db.execute(
                "CREATE TABLE books (id TEXT PRIMARY KEY, title TEXT NOT NULL, "
                "pages INTEGER NOT NULL)"
            )
            db.execute("INSERT INTO books VALUES (?, 'Old', 3)", ("a" * 64,))
        db.close()
        self.assertEqual(
            [(book["title"], book["format"]) for book in self.library.books()],
            [("Old", "pdf")],
        )


class EpubRouteTests(TestCase):
    def setUp(self):
        self.directory = Path(self.enterContext(TemporaryDirectory()))
        self.library = Library(self.directory)
        self.enterContext(patch("backend.main.library", self.library))

    def test_both_import_routes_detect_epubs_from_their_bytes(self):
        data = make_epub()
        response = request("POST", "/api/books", files={"file": ("book.pdf", data)})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["format"], "epub")
        other = make_epub([("ch1.xhtml", f"<h1>Other</h1><p>{FILLER}</p>")])
        response = request("POST", "/api/books/import", files={"file": ("book", other)})
        events = [json.loads(line) for line in response.text.splitlines()]
        self.assertEqual(events[0]["unit"], "sections")
        self.assertEqual(events[-1]["type"], "complete")
        self.assertEqual(events[-1]["book"]["format"], "epub")
        self.assertEqual(len(self.library.books()), 2)

    def test_book_response_has_contents_and_creators(self):
        data = make_epub(
            [
                ("ch1.xhtml", f'<h1>One</h1><p>{FILLER}</p><h2 id="s">Part</h2>'),
                ("ch2.xhtml", f"<h1>Two</h1><p>{FILLER}</p>"),
            ],
            nav='<nav epub:type="toc"><ol><li><a href="ch1.xhtml">One</a><ol>'
            '<li><a href="ch1.xhtml#s">Part</a></li></ol></li>'
            '<li><a href="ch2.xhtml">Two</a></li>'
            '<li><a href="gone.xhtml">Missing</a></li></ol></nav>',
        )
        book = self.library.import_epub(BytesIO(data), "book.epub")
        response = request("GET", f"/api/books/{book['id']}").json()
        self.assertEqual(response["creators"], ["Ada Lovelace", "Charles Babbage"])
        contents = response["contents"]
        self.assertEqual(
            [(entry["title"], entry["depth"]) for entry in contents],
            [("One", 0), ("Part", 1), ("Two", 0)],
        )
        part = contents[1]
        location = request(
            "GET", f"/api/books/{book['id']}/epub/locations/{part['location']}"
        ).json()
        index = location["block_indices"].index(part["block"])
        self.assertEqual(location["blocks"][index]["content"], [{"text": "Part"}])

    def test_the_original_epub_downloads_as_an_attachment(self):
        data = make_epub()
        book = self.library.import_epub(BytesIO(data), "book.epub")
        self.library.rename_book(book["id"], 'A/B: "C"?')
        response = request("GET", f"/api/books/{book['id']}/epub")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.content, data)
        self.assertEqual(response.headers["content-type"], "application/epub+zip")
        self.assertEqual(
            response.headers["content-disposition"],
            "attachment; filename*=utf-8''A%20B%20C.epub",
        )
        with sqlite3.connect(self.directory / "library.sqlite3") as db:
            db.execute(
                "INSERT INTO books (id, title, pages) VALUES (?, 'P', 1)", ("b" * 64,)
            )
        db.close()
        self.assertEqual(request("GET", f"/api/books/{'b' * 64}/epub").status_code, 404)

    def test_answers_name_locations_and_epub_metadata(self):
        book = self.library.import_epub(BytesIO(make_epub()), "book.epub")
        count = book["pages"]
        unit = "location" if count == 1 else "locations"
        for question, text in (
            (
                "How many locations does this book have?",
                f"This EPUB has {count} {unit} in Foliotrace.",
            ),
            (
                "How many pages does the EPUB have?",
                "A reflowable EPUB has no fixed page count",
            ),
            (
                "Who is the author?",
                "The EPUB lists Ada Lovelace and Charles Babbage in its author metadata.",
            ),
        ):
            with self.subTest(question=question):
                response = request(
                    "POST", f"/api/books/{book['id']}/ask", json={"text": question}
                )
                self.assertIn(text, response.json()["claims"][0]["text"])
        response = request(
            "POST",
            f"/api/books/{book['id']}/ask?browser=true",
            json={"text": "What do decorators wrap here?", "page": 1},
        )
        self.assertIn(
            "from EPUB location 1", response.json()["browser_prompt"]["instructions"]
        )
        response = request(
            "POST",
            f"/api/books/{book['id']}/ask",
            json={"text": "Why?", "page": count + 1},
        )
        self.assertEqual(
            response.json()["detail"], "EPUB location is outside this book."
        )
        response = request(
            "POST",
            f"/api/books/{book['id']}/history",
            json={
                "question": "Who?",
                "engine": "EPUB",
                "claims": [{"text": "x", "pages": [1]}],
            },
        )
        self.assertEqual(response.status_code, 201)
        response = request(
            "PUT", f"/api/books/{book['id']}/position", json={"page": count + 1}
        )
        self.assertEqual(
            response.json()["detail"], "EPUB location is outside this book."
        )

    def test_the_pdf_endpoint_refuses_an_epub_book(self):
        book = self.library.import_epub(BytesIO(make_epub()), "book.epub")
        response = request("GET", f"/api/books/{book['id']}/pdf")
        self.assertEqual(response.status_code, 404)


class EpubContentBoundaryTests(TestCase):
    """Stored rows are rebuilt on the way out; files are checked again."""

    def setUp(self):
        self.directory = Path(self.enterContext(TemporaryDirectory()))
        self.library = Library(self.directory)
        self.enterContext(patch("backend.main.library", self.library))
        self.data = make_epub(
            [
                (
                    "ch1.xhtml",
                    '<h1>One</h1><p>See <a href="ch2.xhtml#t">two</a> or '
                    '<a href="https://example.com/">the web</a>.</p>'
                    f'<img src="a.png" alt="Diagram"/><p>{FILLER}</p>',
                ),
                ("ch2.xhtml", f'<h1 id="t">Two</h1><p>{FILLER}</p>'),
            ],
            extra_files={"OEBPS/a.png": png(5, 7)},
            extra_manifest='<item id="a" href="a.png" media-type="image/png"/>',
        )
        self.book = self.library.import_epub(BytesIO(self.data), "book.epub")
        self.base = f"/api/books/{self.book['id']}/epub"

    def test_a_location_returns_clean_blocks_and_image_sizes(self):
        response = request("GET", f"{self.base}/locations/1")
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body["location"], 1)
        self.assertTrue(body["linear"])
        self.assertEqual(body["resources"], {"r1": {"width": 5, "height": 7}})
        runs = {run["text"]: run for run in all_runs(body["blocks"]) if "text" in run}
        self.assertEqual(runs["two"]["link"], {"location": 2, "block": 0})
        self.assertEqual(runs["the web"]["url"], "https://example.com/")
        self.assertIn(
            {"type": "image", "resource": "r1", "alt": "Diagram"}, body["blocks"]
        )

    def test_missing_locations_and_other_formats_are_not_found(self):
        for location in (0, 3, -1, 2**64):
            with self.subTest(location=location):
                response = request("GET", f"{self.base}/locations/{location}")
                self.assertEqual(response.status_code, 404)
        pdf_id = "c" * 64
        with self.library.connect() as db, db:
            db.execute(
                "INSERT INTO books (id, title, pages) VALUES (?, 'A PDF', 1)", (pdf_id,)
            )
        for url in (
            f"/api/books/{pdf_id}/epub/locations/1",
            f"/api/books/{pdf_id}/epub/resources/r1",
        ):
            with self.subTest(url=url):
                self.assertEqual(request("GET", url).status_code, 404)

    def test_tampered_rows_are_rebuilt_from_the_allowlist(self):
        hostile = [
            {"type": ["script"], "text": "alert(1)"},
            {"type": "html", "content": [{"text": "<img onerror=x>"}]},
            {
                "type": "paragraph",
                "class": "x",
                "onclick": "steal()",
                "content": [
                    {"text": "a", "url": "javascript:alert(1)"},
                    {"text": "b", "url": "data:text/html,<script>"},
                    {"text": "c", "link": {"location": 99, "block": 0}},
                    {"text": "d", "link": {"location": True, "block": 0}},
                    {"text": "e", "marks": ["em", "blink", "onclick", {}, []]},
                    {"text": "f", "html": "<b>x</b>", "style": "color:red"},
                    {"image": "r9"},
                    {"image": "../../etc/passwd"},
                    {"break": "yes"},
                    "loose string",
                ],
            },
            {"type": "image", "resource": "r2"},
            {"type": "heading", "level": 99, "content": [{"text": "H"}]},
            {
                "type": "list",
                "ordered": True,
                "start": "1",
                "labels": ["a."],
                "items": [[{"type": "paragraph", "content": [{"text": "i"}]}], []],
            },
            {"type": "code", "text": 5},
        ]
        with self.library.connect() as db, db:
            db.execute(
                "UPDATE epub_locations SET content = ? WHERE book_id = ? AND location = 1",
                (json.dumps(hostile), self.book["id"]),
            )
        content = request("GET", f"{self.base}/locations/1").json()
        self.assertEqual(content["block_indices"], [2, 4, 5])
        self.assertEqual(
            content["blocks"],
            [
                {
                    "type": "paragraph",
                    "content": [
                        {"text": "a"},
                        {"text": "b"},
                        {"text": "c"},
                        {"text": "d"},
                        {"text": "e", "marks": ["em"]},
                        {"text": "f"},
                    ],
                },
                {"type": "heading", "level": 2, "content": [{"text": "H"}]},
                {
                    "type": "list",
                    "ordered": True,
                    "items": [[{"type": "paragraph", "content": [{"text": "i"}]}], []],
                    "start": 1,
                },
            ],
        )

    def test_unreadable_rows_serve_an_empty_location(self):
        with self.library.connect() as db, db:
            db.execute(
                "UPDATE epub_locations SET content = '{not json' WHERE book_id = ?",
                (self.book["id"],),
            )
        with self.assertLogs("backend.library", "WARNING"):
            response = request("GET", f"{self.base}/locations/1")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["blocks"], [])

    def test_images_are_served_with_their_checked_type_and_safe_headers(self):
        response = request("GET", f"{self.base}/resources/r1")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.content, png(5, 7))
        self.assertEqual(response.headers["content-type"], "image/png")
        self.assertEqual(response.headers["cache-control"], "private, no-cache")
        self.assertEqual(response.headers["x-content-type-options"], "nosniff")
        self.assertEqual(
            response.headers["cross-origin-resource-policy"], "same-origin"
        )
        policies = response.headers.get_list("content-security-policy")
        self.assertIn("default-src 'none'; sandbox", policies)
        self.assertIn("frame-ancestors 'none'", policies)

    def test_only_known_resource_ids_are_served(self):
        for resource in ("r2", "r0", "R1", "a.png", "..%2Fa.png", "r1.png"):
            with self.subTest(resource=resource):
                response = request("GET", f"{self.base}/resources/{resource}")
                self.assertEqual(response.status_code, 404)

    def test_a_changed_original_is_not_served(self):
        changed = make_epub(
            extra_files={"OEBPS/a.png": png(6, 7)},
            extra_manifest='<item id="a" href="a.png" media-type="image/png"/>',
        )
        for content, message in (
            (changed, "changed since import"),
            (b"x", "Could not read"),
        ):
            self.library.book_path(self.book["id"], "epub").write_bytes(content)
            with self.assertLogs("backend.library", "WARNING") as logs:
                response = request("GET", f"{self.base}/resources/r1")
            self.assertEqual(response.status_code, 404)
            self.assertIn(message, logs.output[0])


# A small book with one topic per chapter, for retrieval and citation checks.
TOPIC_CHAPTERS = [
    (
        "sched.xhtml",
        '<h1 id="schedule">Scheduling</h1><span epub:type="pagebreak" title="12"/>'
        "<p>The scheduler picks the runnable thread with the "
        "lowest virtual runtime and preempts it when its time slice expires.</p>"
        f"<p>{FILLER}</p>",
    ),
    (
        "memory.xhtml",
        "<h1>Virtual Memory</h1><p>Page tables translate virtual addresses; a "
        "page fault loads the missing frame from swap.</p>"
        "<ul><li>Translation lookaside buffers cache translations.</li>"
        "<li>Huge pages reduce TLB pressure.</li></ul>"
        f"<p>{FILLER}</p>",
    ),
    (
        "sockets.xhtml",
        "<h1>Sockets</h1><p>A listening socket accepts connections; each accepted "
        "socket gets its own file descriptor.</p>"
        f'<p>See <a href="sched.xhtml">scheduling</a>. {FILLER}</p>',
    ),
    (
        "namespaces.xhtml",
        "<h1>Namespaces</h1><p>Linux namespaces isolate process IDs, mounts and "
        "network stacks for containers.</p>"
        f"<p>{FILLER}</p>",
    ),
]


class EpubRolloutTests(TestCase):
    """Step 4 checks: mixed libraries, reimport, retrieval and citations."""

    def setUp(self):
        self.directory = Path(self.enterContext(TemporaryDirectory()))
        self.library = Library(self.directory)
        self.enterContext(patch("backend.main.library", self.library))
        self.data = make_epub(
            TOPIC_CHAPTERS,
            nav='<nav epub:type="toc"><ol>'
            + "".join(
                f'<li><a href="{name}">{heading}</a></li>'
                for (name, _), heading in zip(
                    TOPIC_CHAPTERS,
                    ("Scheduling", "Virtual Memory", "Sockets", "Namespaces"),
                    strict=True,
                )
            )
            + "</ol></nav>",
            spine="".join(
                f'<itemref idref="c{number}"/>' for number in range(len(TOPIC_CHAPTERS))
            ),
        )

    def import_topics(self) -> dict:
        return self.library.import_epub(BytesIO(self.data), "topics.epub")

    def location_of(self, book_id: str, heading: str) -> int:
        book = self.library.book(book_id)
        assert book is not None
        for location in range(1, book["pages"] + 1):
            content = self.library.epub_location(book_id, location)
            if content and any(
                block.get("content") == [{"text": heading}]
                for block in content["blocks"]
            ):
                return location
        raise AssertionError(f"No location starts with {heading!r}.")

    def test_an_existing_pdf_library_gains_an_epub_untouched(self):
        pdf = "a" * 64
        # A library written before EPUB support: no format column.
        with closing(sqlite3.connect(self.directory / "library.sqlite3")) as db, db:
            db.executescript(
                "CREATE TABLE books (id TEXT PRIMARY KEY, title TEXT NOT NULL, "
                "pages INTEGER NOT NULL);"
                "CREATE TABLE reading_positions (book_id TEXT PRIMARY KEY, "
                "page INTEGER NOT NULL);"
                "CREATE TABLE question_history (id INTEGER PRIMARY KEY AUTOINCREMENT, "
                "book_id TEXT NOT NULL, question TEXT NOT NULL, page INTEGER, "
                "engine TEXT NOT NULL, claims TEXT NOT NULL);"
                "CREATE VIRTUAL TABLE passages USING fts5(book_id UNINDEXED, "
                "page UNINDEXED, section, body, tokenize='porter unicode61');"
            )
            db.execute("INSERT INTO books VALUES (?, 'Old PDF', 3)", (pdf,))
            db.execute("INSERT INTO reading_positions VALUES (?, 2)", (pdf,))
            db.execute(
                "INSERT INTO question_history (book_id, question, page, engine, claims) "
                "VALUES (?, 'Why?', NULL, 'PDF', '[]')",
                (pdf,),
            )
            db.execute(
                "INSERT INTO passages VALUES (?, 2, 'Intro', "
                "'The scheduler appears in the PDF too.')",
                (pdf,),
            )
        epub_book = self.import_topics()
        books = {book["id"]: book for book in self.library.books()}
        self.assertEqual(
            (books[pdf]["format"], books[pdf]["last_page"], books[pdf]["pages"]),
            ("pdf", 2, 3),
        )
        self.assertEqual(books[epub_book["id"]]["format"], "epub")
        self.assertNotIn("contents", self.library.book(pdf))
        # An entry saved before related passages existed reads without them.
        self.assertEqual(
            self.library.question_history(pdf),
            [
                {
                    "id": 1,
                    "question": "Why?",
                    "page": None,
                    "engine": "PDF",
                    "claims": [],
                }
            ],
        )
        # Each book searches only its own passages.
        self.assertEqual(
            [hit["page"] for hit in self.library.find(pdf, "scheduler")["results"]],
            [2],
        )
        self.assertEqual(
            self.library.find(epub_book["id"], "appears in the PDF")["total"], 0
        )
        self.assertEqual(self.library.find(pdf, "lowest virtual runtime")["total"], 0)
        self.assertEqual(
            [
                hit["page"]
                for hit in self.library.find(epub_book["id"], "lowest virtual runtime")[
                    "results"
                ]
            ],
            [self.location_of(epub_book["id"], "Scheduling")],
        )
        self.assertTrue(self.library.delete_book(epub_book["id"]))
        self.assertEqual([book["id"] for book in self.library.books()], [pdf])
        self.assertEqual(self.library.find(pdf, "scheduler")["total"], 1)

    def test_reimporting_the_same_file_keeps_links_history_and_position(self):
        book = self.import_topics()
        sockets = self.location_of(book["id"], "Sockets")
        before = request(
            "GET", f"/api/books/{book['id']}/epub/locations/{sockets}"
        ).json()
        request("PUT", f"/api/books/{book['id']}/position", json={"page": sockets})
        request(
            "POST",
            f"/api/books/{book['id']}/history",
            json={
                "question": "What does accept return?",
                "page": sockets,
                "engine": "Ollama",
                "claims": [{"text": "A new socket.", "pages": [sockets]}],
            },
        )
        again = request(
            "POST", "/api/books", files={"file": ("copy.epub", self.data)}
        ).json()
        self.assertEqual(again["id"], book["id"])
        self.assertEqual(again["last_page"], sockets)
        after = request(
            "GET", f"/api/books/{book['id']}/epub/locations/{sockets}"
        ).json()
        self.assertEqual(after, before)
        self.assertEqual(
            [entry["page"] for entry in self.library.question_history(book["id"])],
            [sockets],
        )

    def test_a_deleted_book_reimports_with_the_same_locations(self):
        book = self.import_topics()

        def snapshot() -> dict:
            with self.library.connect() as db:
                return {
                    table: db.execute(
                        f"SELECT * FROM {table} WHERE book_id = ? ORDER BY 2, 3",
                        (book["id"],),
                    ).fetchall()
                    for table in (
                        "epub_locations",
                        "epub_anchors",
                        "epub_contents",
                        "epub_page_markers",
                    )
                }

        before = {
            table: [tuple(row) for row in rows] for table, rows in snapshot().items()
        }
        self.assertTrue(before["epub_page_markers"])
        self.assertTrue(self.library.delete_book(book["id"]))
        self.assertEqual(self.import_topics()["id"], book["id"])
        after = {
            table: [tuple(row) for row in rows] for table, rows in snapshot().items()
        }
        # Saved Markdown links (?book=…&page=N) open the same text.
        self.assertEqual(after, before)

    def test_questions_find_the_location_that_answers_them(self):
        book = self.import_topics()
        for question, heading in (
            ("How does the scheduler pick the next thread?", "Scheduling"),
            ("What happens on a page fault?", "Virtual Memory"),
            ("What do huge pages reduce?", "Virtual Memory"),
            ("What does a listening socket accept?", "Sockets"),
            ("What do Linux namespaces isolate?", "Namespaces"),
        ):
            with self.subTest(question=question):
                response = request(
                    "POST", f"/api/books/{book['id']}/ask", json={"text": question}
                ).json()
                top = response["passages"][0]
                self.assertEqual(top["page"], self.location_of(book["id"], heading))
                self.assertEqual(top["section"], heading)
                self.assertIn("evidence_token", response)

    def test_location_scoped_questions_use_only_that_location(self):
        book = self.import_topics()
        memory = self.location_of(book["id"], "Virtual Memory")
        response = request(
            "POST",
            f"/api/books/{book['id']}/ask",
            json={"text": "Explain this list", "page": memory},
        ).json()
        self.assertTrue(response["passages"])
        self.assertEqual(
            {passage["page"] for passage in response["passages"]}, {memory}
        )
        text = "\n".join(passage["excerpt"] for passage in response["passages"])
        # List items reach the evidence with their markers, in reading order.
        self.assertIn("- Translation lookaside buffers cache translations.", text)
        self.assertLess(text.index("Translation"), text.index("Huge pages"))

    def test_internal_links_and_contents_point_at_real_blocks(self):
        book = self.import_topics()
        response = request("GET", f"/api/books/{book['id']}").json()
        scheduling = self.location_of(book["id"], "Scheduling")
        first = response["contents"][0]
        self.assertEqual(
            (first["title"], first["location"]), ("Scheduling", scheduling)
        )
        sockets = self.location_of(book["id"], "Sockets")
        content = self.library.epub_location(book["id"], sockets)
        links = [
            run["link"]
            for block in content["blocks"]
            for run in block.get("content", [])
            if "link" in run
        ]
        self.assertEqual(links, [{"location": scheduling, "block": 0}])
        self.assertEqual(len(response["contents"]), len(TOPIC_CHAPTERS))
        for entry in response["contents"]:
            with self.subTest(entry=entry["title"]):
                target = self.library.epub_location(book["id"], entry["location"])
                self.assertIn(entry["block"], target["block_indices"])

    def test_semantic_index_covers_every_location(self):
        from backend.semantic_index import SemanticIndexer

        class Embeddings:
            def digest(self) -> str:
                return "sha256:fake"

            def embed(self, texts: list[str]) -> list[list[float]]:
                return [[1.0, float(len(text)), 0.5] for text in texts]

        book = self.import_topics()
        indexer = SemanticIndexer(self.library, Embeddings(), "fake:1")
        indexer.set_enabled(True)
        indexer.build(book["id"])
        self.assertTrue(indexer.work_once())
        self.assertFalse(indexer.work_once())
        status = indexer.status(book["id"])
        assert status is not None
        self.assertEqual(status["status"], "complete")
        with self.library.connect() as db:
            pages = {
                row[0]
                for row in db.execute(
                    "SELECT DISTINCT page FROM semantic_vectors WHERE book_id = ?",
                    (book["id"],),
                )
            }
        self.assertEqual(pages, set(range(1, book["pages"] + 1)))

    def test_file_names_are_not_used_as_image_descriptions(self):
        from backend.epub_content import ContentCleaner

        cleaner = ContentCleaner(1, {"r1": (4, 3)})
        blocks = cleaner.blocks(
            [
                {"type": "image", "resource": "r1", "alt": "1.png"},
                {"type": "image", "resource": "r1", "alt": " cover_image.JPEG "},
                {"type": "image", "resource": "r1", "alt": "Figure 1.png shows a cell"},
                {
                    "type": "paragraph",
                    "content": [
                        {"image": "r1", "alt": "icon.svg"},
                        {"image": "r1", "alt": "   "},
                        {"text": "x"},
                    ],
                },
            ]
        )
        self.assertEqual(
            [block.get("alt") for block in blocks[:3]],
            ["", "", "Figure 1.png shows a cell"],
        )
        self.assertEqual(blocks[3]["content"][:2], [{"image": "r1", "alt": ""}] * 2)

    def test_publisher_page_markers_reach_the_reader_in_reading_order(self):
        def page(label: str) -> str:
            return f'<span epub:type="pagebreak" title="{label}"/>'

        data = make_epub(
            [
                (
                    "front.xhtml",
                    f"{page('xiii')}<h1>Preface</h1><p>{FILLER}</p>"
                    f"{page('xiv')}<p>More preface. {FILLER}</p>",
                ),
                # The body restarts at 1 and skips page 3.
                (
                    "ch1.xhtml",
                    f"{page('1')}<h1>One</h1><p>{FILLER}</p>{page('2')}<p>Two. {FILLER}</p>"
                    f"{page('4')}<p>Four.</p>",
                ),
                ("notes.xhtml", f"{page('1')}<h1>Notes</h1><p>{FILLER}</p>"),
            ]
        )
        book = self.library.import_epub(BytesIO(data), "book.epub")
        markers = request("GET", f"/api/books/{book['id']}").json()["page_markers"]
        self.assertEqual(
            [marker["label"] for marker in markers], ["xiii", "xiv", "1", "2", "4", "1"]
        )
        places = [(marker["location"], marker["block"]) for marker in markers]
        self.assertEqual(places, sorted(places))
        # Each marker opens on the block that starts its page.
        for marker in markers:
            content = request(
                "GET", f"/api/books/{book['id']}/epub/locations/{marker['location']}"
            ).json()
            self.assertIn(marker["block"], content["block_indices"])
        first = request(
            "GET", f"/api/books/{book['id']}/epub/locations/{markers[0]['location']}"
        ).json()
        index = first["block_indices"].index(markers[0]["block"])
        self.assertEqual(first["blocks"][index]["content"], [{"text": "Preface"}])
        # Books without markers send an empty list, so the control stays hidden.
        plain = self.library.import_epub(BytesIO(make_epub()), "plain.epub")
        self.assertEqual(
            request("GET", f"/api/books/{plain['id']}").json()["page_markers"], []
        )
