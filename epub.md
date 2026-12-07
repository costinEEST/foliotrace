# EPUB support for Foliotrace

Add reflowable EPUB 2 and EPUB 3 books alongside PDFs. Readers can import a book,
browse Contents, find text, ask questions about the book or current location,
and open a citation at its source. Use Foliotrace's typography for the first
release. Fixed-layout EPUBs, protected content, publisher styling, embedded
fonts, audio and video are outside this release.

## Locations and citations

- Keep the existing integer page fields and `?book=…&page=…` links for
  compatibility. For EPUB, the integer is a stable, 1-based location ID.
  Display **Location 12** and **This location** throughout the UI, including
  reading position, history, citations and Markdown exports. PDF numbering and
  deep links keep their current behavior.
- Split linear spine content in reading order at structural boundaries,
  targeting about 2,000 characters for ordinary prose. Preserve headings,
  lists, tables, figures and code blocks as complete structures where
  practical. Apply separate hard input limits for unusually large blocks.
  Locations are independent of viewport and text size. Index multiple
  search passages per location using the existing passage pipeline.
- Treat EPUB `page-list` entries and page-break markers as optional navigation
  metadata. Keep their source labels and exact anchor targets where available.
  An EPUB page list can refer to a print edition or boundaries defined by the
  publisher for the EPUB. It does not determine the app's location count.
  [EPUB 3.3 page-list specification](https://www.w3.org/TR/epub-33/#sec-nav-pagelist)
- Persist the location boundaries and anchor mapping. Reimporting identical
  bytes reuses the saved locations and preserves links and history. Version
  the derived location format and decide how to preserve old location IDs
  before introducing any future resplitting. A different edition or file has
  its own content hash and library entry.

## 1. Storage and import

1. Migrate `books.format` with `pdf` as the default. Update book inserts to
   name their columns, so existing import paths and old databases continue to
   work. Store EPUB creators, ordered locations, Contents entries and
   resource metadata with the book. Include all EPUB data in deletion,
   rollback and interrupted-delete recovery. Keep the existing PDF range
   endpoint and recovery for legacy PDF deletion filenames.
2. Use Python's ZIP reader and a hardened XML parser to read
   `META-INF/container.xml`, the OPF package and the spine. Resolve EPUB 3
   navigation first and EPUB 2 NCX as a fallback. Build anchor mappings
   relative to the file containing each link. Preserve chapters without
   headings and use chapter or section titles for search when available.
   Treat non-linear spine items as auxiliary material, such as linked
   footnotes, outside the default reading sequence. Define and test the
   behavior when a link points to auxiliary content or a missing target.
3. Detect formats from the upload contents on the server. An EPUB is a ZIP
   with the EPUB mimetype and valid package structure. Apply the same
   detection and limits to both existing import routes. Preserve the
   streaming progress protocol with format-neutral events and useful errors.
   Extract and validate before publishing the original and derived records.
   Test duplicate imports, failures and concurrent retries.
4. Save sanitized location content and derive searchable text from the same
   representation. This keeps search snippets and highlight anchors tied to
   what the reader actually sees. OCR stays on the PDF path. Report
   unsupported fixed-layout or image-only books explicitly.

## 2. EPUB content and resource boundary

- Treat the archive, XML, XHTML and all referenced resources as untrusted.
  Enforce limits on entry count, individual entries, total expanded bytes
  and generated content. Check bytes actually read as well as ZIP metadata.
  Read entries in place. Reject unsafe paths, duplicate normalized names
  and ambiguous references. Disable DTDs, entity resolution and external
  fetching when parsing XML.
- Render allowlisted document structure using app styles. Prefer structured
  content rendered by controlled components. If using sanitized XHTML,
  select and review the sanitizer, enforce a strict tag and attribute
  allowlist, and keep a single rendering boundary. Remove scripts, event
  handlers, forms, frames, publisher CSS, and external resource URLs.
  Rewrite recognized internal links and namespace anchors so book content
  cannot collide with app IDs or navigation.
- Serve a limited set of validated raster images through opaque,
  book-scoped resource IDs. Check the actual media type and image dimensions,
  send the correct content type and keep `nosniff`. Leave SVG, fonts,
  arbitrary ZIP members and remote resources outside the first release.
- Reject protected reading content with a clear message. An
  `encryption.xml` entry can also describe font obfuscation. An EPUB with
  readable content and only obfuscated fonts can use Foliotrace's fonts.
  [EPUB 3.3 font obfuscation](https://www.w3.org/TR/epub-33/#sec-font-obfuscation)

## 3. API, answers and reader

- Include `format` in book responses. Add a location endpoint for sanitized
  content and a resource endpoint keyed by book and resource ID. Offer the
  original EPUB as an attachment. Keep the PDF endpoint's inline and range
  behavior for existing clients.
- Share the current Find, retrieval, semantic indexing, resume, history and
  citation machinery. Audit format-specific shortcuts, answer prompts,
  position validation, errors and history engine labels. Use stored
  `dc:creator` metadata for the EPUB author shortcut. Answer a question about
  the number of EPUB locations as such. A location count cannot answer a
  question about the printed edition's page count.
- Add a dedicated EPUB reader behind the book-format switch. Share only the
  navigation and highlighting interfaces the readers need. Use text size
  and readable column width for EPUB. Keep keyboard navigation, focus,
  responsive reflow and selectable text. Open citations at their location
  and highlight a uniquely identifiable passage, with a location-level
  fallback. Contents and internal links should jump to their stored
  anchors, including when those anchors share a location.
- Update the file picker, drop and paste rules, progress copy, library rows,
  reader controls, export labels and original-file action. Ship EPUB upload
  support together with the reader so an imported EPUB can immediately be
  opened. Evaluate lazy-loading PDF.js separately if bundle size warrants it.

## 4. Verification and rollout

Start with the additive schema and a small end-to-end vertical slice that
imports, opens, searches and cites one EPUB. Then add Contents and resource
coverage, test protected and malformed inputs, and document supported EPUBs.
Keep public EPUB import disabled until the security boundary and reader are
in place.

- Use generated fixtures for EPUB 2 and 3, including headingless chapters,
  nested links, same-location fragments, page markers, images, unsafe
  markup, invalid archives, exceeded limits and protected content.
- Exercise migration from an existing PDF library, duplicate import,
  interrupted save and delete recovery, mixed-format navigation, and
  reimport preserving existing EPUB links.
- Add a small EPUB retrieval fixture or a separate EPUB benchmark. The
  existing PDF benchmark expects a specific PDF and remains useful as a
  regression check. Verify book- and location-scoped answers and the
  Markdown citation round trip.
- Smoke-test a real reflowable EPUB and a PDF side by side. Check Contents,
  Find, question scope, highlight fallback, resume, keyboard navigation,
  and mobile reflow. Confirm the EPUB reader makes zero external resource
  requests.
