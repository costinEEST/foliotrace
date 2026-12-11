# Foliotrace

Search your books. Verify every hit on the original page.

Foliotrace indexes PDF and reflowable EPUB text and can use local OCR for scanned PDF pages.
Citations open the source in a side-by-side reader. Import, storage,
and search run locally.
**Ask book** generates cited answers with Chrome AI or Ollama.

## Table of contents

- [Run locally](#run-locally)
  - [Start with tools already installed](#start-with-tools-already-installed)
  - [Manual setup](#manual-setup)
  - [Check, stop, and restart the local server](#check-stop-and-restart-the-local-server)
- [Import and read books](#import-and-read-books)
  - [EPUB locations](#epub-locations)
  - [PDF numbering](#pdf-numbering)
  - [Highlights and notes](#highlights-and-notes)
  - [Local storage](#local-storage)
    - [Database schema](#database-schema)
  - [Back up and move your library](#back-up-and-move-your-library)
  - [Semantic index (experimental)](#semantic-index-experimental)
  - [Local-only access](#local-only-access)
- [Ask questions](#ask-questions)
- [Develop and check](#develop-and-check)
  - [Evaluate retrieval](#evaluate-retrieval)
    - [Compare keyword, embedding, and hybrid retrieval](#compare-keyword-embedding-and-hybrid-retrieval)
- [Inspiration](#inspiration)

## Run locally

[Download the Foliotrace source ZIP](https://github.com/costinEEST/foliotrace/archive/refs/heads/main.zip),
extract it into a folder of your choice, and open the launcher from the extracted
folder. Git is optional for this setup.

| Operating system | How to start |
| --- | --- |
| macOS | Double-click [LaunchFoliotrace.command](LaunchFoliotrace.command) in Finder. |
| Windows | Double-click [LaunchFoliotrace.cmd](LaunchFoliotrace.cmd) in Explorer. Missing tools are installed through [Winget](https://learn.microsoft.com/en-us/windows/package-manager/winget/). |
| Linux | Open a terminal in the extracted folder and run `sh scripts/setup.sh`. |

From a terminal in the project folder, run `./LaunchFoliotrace.command` on
macOS or `.\LaunchFoliotrace.cmd` on Windows.

The launcher reuses compatible tools when available and installs missing uv,
Node.js/npm, and Ollama. uv provides Python 3.14, then the app launcher builds
Foliotrace, checks free space, pulls a missing Ollama model, and runs a short
structured-answer probe. It opens Foliotrace in Google Chrome when installed.
Otherwise it tries the system default, then another installed browser.
On macOS or Linux, run `sh scripts/setup.sh --default-browser` to skip the
Chrome preference. Windows and Linux installers may ask for administrator
approval.
The first run downloads several gigabytes. Keep the launcher window open
while using the app. A browser bookmark can reopen
<http://127.0.0.1:8000> while Foliotrace is running. Starting the app requires
opening the local launcher.

On macOS or Linux, `sh scripts/setup.sh --no-ollama` skips Ollama setup.
Use it if you want to test Chrome AI without installing the fallback model.
Tesseract is optional for scanned PDFs and can be installed separately.

The shell installer targets x64 and ARM64 macOS and Linux. Its downloaded
Linux Node.js binary targets glibc-based distributions. For Alpine or other
unusual environments, use a compatible Node.js installation on PATH and check
the native Python and Ollama dependencies separately. On Windows, extract the
project to a writable folder on a local drive before running the launcher.
Paths may contain spaces. A clean native Windows or Linux install has yet to
be verified.

On macOS and Linux, setup prints the path to a separate log for each run.
Find the logs in `$XDG_DATA_HOME/foliotrace/logs`, or in
`~/.local/share/foliotrace/logs` if `XDG_DATA_HOME` is unset or relative. The log captures
installer and app output and identifies the failed step with recovery advice.
The shell launcher hands off to `scripts/local.py` once uv can provide Python;
the Python launcher uses Node.js via `npx` to build the frontend.

The Unix launchers have the executable bit set. If an archive or file copy
lost that bit, run `chmod +x LaunchFoliotrace.command scripts/setup.sh` from
the project folder, or run `sh scripts/setup.sh` directly. Windows runs the
`.cmd` launcher through Explorer.

### Start with tools already installed

Install uv and Node.js 26. uv uses the Python 3.14 series specified in
`.python-version` and downloads it if needed. Install Ollama for model answers
and optionally Tesseract for scanned PDFs.
[uv installation](https://docs.astral.sh/uv/getting-started/installation/) ·
[Node.js downloads](https://nodejs.org/en/download) ·
[Ollama downloads](https://ollama.com/download)

From the repository root, run the launcher in macOS or Linux Terminal, or in
Windows PowerShell:

```sh
uv run --no-project --python 3.14 python scripts/local.py start
```

It checks the prerequisites, installs the locked backend and frontend
dependencies, builds the frontend, starts Ollama if needed, downloads the
configured model if missing, and serves Foliotrace at <http://127.0.0.1:8000>.
Add `--open-browser` to launch a browser, `--no-ollama` to skip managing Ollama,
or `--port 8001` to choose another port. Add `--check-model` for the
structured-answer probe used by the first-run launchers. Ctrl+C stops the app
and any Ollama process started by the launcher. See the
[machine and model checks](docs/local-models.md#check-a-new-machine).

### Manual setup

The commands below show the individual steps. The launcher reads the pinned
pnpm version from `frontend/package.json` and runs it through `npx`.

```sh
# Install the Python dependencies pinned in uv.lock.
uv sync --locked

# Install the exact frontend dependencies from pnpm-lock.yaml.
npx -y pnpm@12.26.0 --dir frontend install --frozen-lockfile

# Build the files that FastAPI serves from frontend/dist.
npx -y pnpm@12.26.0 --dir frontend build

# Start the local app and leave this terminal running.
uv run --locked uvicorn backend.main:app
```

Open <http://127.0.0.1:8000>.

### Check, stop, and restart the local server

If the terminal that started Foliotrace is still open, press **Ctrl+C** there.
Otherwise, find the process listening on port `8000`. Substitute your port if
you started Foliotrace on a different one.

**macOS and Linux**

```sh
lsof -nP -iTCP:8000 -sTCP:LISTEN
# Replace 12345 with the listener's PID and check that it is Foliotrace.
ps -p 12345 -o pid,ppid,command
# Stop the verified Uvicorn process gracefully.
kill -TERM 12345
```

On Linux, use `ss -ltnp 'sport = :8000'` if `lsof` is unavailable. If you
started Uvicorn with `--reload`, stop its verified parent reloader if it still
owns the listener.

**Windows PowerShell**

```powershell
Get-NetTCPConnection -LocalPort 8000 -State Listen | Select-Object LocalAddress, OwningProcess
# Replace 12345 with OwningProcess and check the command line.
Get-CimInstance Win32_Process -Filter 'ProcessId = 12345' | Select-Object CommandLine
Stop-Process -Id 12345
```

Run the listener check again to confirm the port is free. To restart, reopen
the launcher you used originally or run the manual start command from the
project root. Rebuild the frontend first if you changed its source files.

```sh
uv run --locked uvicorn backend.main:app
```

Open <http://127.0.0.1:8000> to verify the app is running.

## Import and read books

### EPUB locations

Choose, drop, or paste a reflowable EPUB. Contents entries and internal links
can open specific blocks. Find and answer citations open stable, numbered
locations. Changing the text size or column width keeps those locations
and links intact. Use **Download EPUB** to save a copy of the original file.

#### Publisher pages

When an EPUB has publisher page markers, the reader shows which publisher
pages the current location covers, such as **Publisher pages 63–67**, and adds
a **Publisher page** field. Type a label as the book prints it, such as `214`,
`xiv`, or `p. 65`, and press Enter to open the block where that page starts.
Labels are matched without regard to case or spacing.

The markers come from the book's page list or page-break markup. They can
stand for a print edition's pages or for boundaries the publisher defined, so
they can skip numbers or repeat. When a label appears more than once, such as
front matter and notes that both restart at 1, choose the destination from
the list. When a label is missing, the nearest pages with the same numbering
are offered. Locations remain the position Foliotrace saves, cites and links
to. A jump adds `&block=` to the address, so Back, Forward and shared links
return to the same place. Books without markers don't show the field.

Foliotrace uses its own typography and supports local raster images.
Fixed-layout, image-only, and DRM-protected EPUBs are outside the supported
formats. OCR is available for PDFs.

### PDF import

Choose, drop, or paste a PDF. Foliotrace uses the embedded text where
available and runs local OCR on pages with no text or only recognized
archive footers when Tesseract is installed.

```sh
# Install Tesseract with English OCR on macOS.
brew install tesseract

# Check which recognition languages are available.
tesseract --list-langs
```

English (`eng`) is the default. Set `FOLIOTRACE_OCR_LANGUAGE` when starting
FastAPI to use other installed languages, such as `ron+eng` for Romanian and
English. Upload the same file again to add OCR to a previously imported book
or to apply a new language setting. Re-upload books imported with an older OCR
version to add word positions for citation highlights. Foliotrace refreshes the
existing book's search index and retains the original PDF and citation links.

Books up to 512 MB can be imported. Set `FOLIOTRACE_MAX_UPLOAD_MB` when
starting FastAPI to change the limit. The app checks the file size before
uploading, and the server refuses larger requests with status 413.

Import progress counts processed pages and reaches 100% once the book and its
search index are saved. The reader tracks two stages, getting the page data
and rendering the page. Both progress bars have accessible labels and stage
descriptions, and PDF import announces when it completes.

Use **Find in book** in the library panel to search for a word or phrase.
The first 100 matches appear in page order alongside the total count.
The last word can be unfinished, so `decorat`
finds `decorated`, and related word forms match, so `decorator` also finds
`decorators`. Section titles alone don't count as matches. Choose a result to
open its page with the passage highlighted and the matching words marked.

Each book reopens at the page you last read, and the library lists that page.
A link with a `page` parameter, a reload, Back and Forward, and citations
always open the page they name instead.

### PDF numbering

Citations use the physical, 1-based PDF page as their destination. Use
**Settings → Page numbering** to display embedded PDF labels in citations.
These often correspond to printed pages.
When a label is unavailable, the citation displays the physical page.
Embedded labels can be inspected in the reader alongside the physical page.
Click a citation to open its page. When Foliotrace can uniquely locate the
passage in the PDF text, it highlights the match and scrolls it into view.
Use **Read page text** above the preview to read or copy the PDF text or saved
OCR text for the current page.
On scanned pages, a unique match in the OCR text uses the saved word positions
to highlight the passage. Ambiguous or unmatched passages open at the cited page.

### Highlights and notes

Select text in the reader (the PDF page, **Page text**, or an EPUB location),
then choose **Highlight** in the reader bar. Add an optional note and choose
**Save highlight**, or press Escape to cancel. Highlights are saved in the
local library and marked in green whenever their page or location is open.

The **Highlights** list in the library shows the open book's highlights in
reading order. Choose one to open its page or location with the quote
highlighted, or use **Edit note** (or **Add note**) and **Delete**. Each
highlight keeps the quote, its physical PDF page or EPUB location, about 80
characters of text on either side to tell repeated quotes apart, and for EPUBs
the block it starts in. If the quote can no longer be matched exactly, the page
or location still opens and the reader says that the exact highlight couldn't
be restored. Deleting a book deletes its highlights. A highlight must fit on
one page or location and is at most 2,000 characters.

On scanned PDF pages, select the text in **Page text**. The highlight is
marked on the page image using the OCR word positions saved when the book was
imported, as cited passages are. Foliotrace doesn't run OCR again to show a
highlight. If a page has no saved word positions, or the quote and its
surrounding words occur more than once, the page isn't marked. The highlight
still keeps its quote, note and link, and opening it says that the exact
highlight couldn't be restored.

Keyboard users can select text with caret browsing (F7 in Chrome), Tab to
**Highlight**, and press Enter.

Choose **Export highlights as Markdown** to download the open book's
highlights as `<title> highlights.md`. The file has the book title, then each
highlight in reading order: a heading that links back to its PDF page or EPUB
location (and EPUB block) in Foliotrace, the full quote, and its note if it has
one. Markdown characters in titles, quotes and notes are escaped so they read
as written, as in **Copy as Markdown**. Links open while Foliotrace is running
at the same address.

Use **Search highlights and notes** in the library to find saved quotes and
notes in every book. It matches the text you type as written, ignoring case,
spacing and curly quotes, and doesn't use AI or the book text that **Find in
book** searches. Each result shows the book title, the page or location, the
quote and the note, with the match marked. Choose a result to open its book at
the highlight; if the exact quote can't be restored, the reader says so. The
results stay in place, so you can open another without searching again, and
they update when you rename or delete a book or change a highlight. The first
100 matches are shown.

### Local storage

Foliotrace uses **SQLite** through Python's built-in `sqlite3` module, with
**FTS5** for keyword search. The database is a file on the same machine
and filesystem as the FastAPI backend. FastAPI opens the file in-process
and creates its tables automatically. The browser accesses the library
through FastAPI. The app uses SQLite's default connection and journaling
settings.

- `.foliotrace/library.sqlite3`, relative to the repository root, stores the
  book catalog, page labels, extracted page text, and search indexes.
- `.foliotrace/<sha256>.pdf` and `.foliotrace/<sha256>.epub` store original books alongside the database.

Use **Rename** and **Delete** under the open book in the library. A new
title is kept when the same book is imported again. Deleting asks for
confirmation, then removes the library's copy. A single database
transaction removes its pages, OCR words, search indexes, semantic index,
reading position, saved answers and highlights:

- The book is first renamed to `<sha256>.<format>.deleted`. If another program has
  it open, nothing is removed and the app asks you to close it and try again.
- If the database step fails, the original file is renamed back and the book stays whole.
- If removing the renamed file fails after the book is gone, FastAPI removes
  the file the next time it starts.

Each book gets its own paragraph and code search index on the first search.
Foliotrace builds it from the stored page text, so existing PDFs can be searched
without re-importing them.

Whole-book questions rank passages with BM25 over the question's words and
over pairs of adjacent question words. A pair is included as a phrase only
when it occurs in the body of at least two passages. This limits the influence
of rare incidental phrases such as "object after", while each individual
search term can still match.

To keep the database and original books in another directory, set `FOLIOTRACE_DATA`
when starting the app.

```sh
# Use the specified directory for this instance's library.
FOLIOTRACE_DATA="/path/to/folio-library" uv run --locked uvicorn backend.main:app
```

Verified printed-page mappings are future work.

#### Database schema

| Table | Columns | Role |
| --- | --- | --- |
| `books` | `id TEXT PRIMARY KEY`, `title TEXT NOT NULL`, `pages INTEGER NOT NULL`, `format TEXT NOT NULL DEFAULT 'pdf'` | One row per imported book, keyed by its SHA-256 hash. The count is physical pages for PDFs and locations for EPUBs. |
| `pages` | `book_id TEXT NOT NULL`, `page INTEGER NOT NULL`, `label TEXT` | One row per PDF page or EPUB location, with a composite primary key of `(book_id, page)` and an optional embedded PDF label. |
| `book_ocr` | `book_id TEXT PRIMARY KEY`, `language TEXT NOT NULL`, `layout_version INTEGER NOT NULL` | Records the OCR language and word-position format used by the last completed OCR import. |
| `ocr_pages` | `book_id TEXT NOT NULL`, `page INTEGER NOT NULL`, `words TEXT NOT NULL` | Stores recognized words and normalized bounding boxes as JSON, keyed by book and physical page. |
| `question_history` | `id INTEGER PRIMARY KEY`, `book_id TEXT NOT NULL`, `question TEXT NOT NULL`, `page INTEGER`, `engine TEXT NOT NULL`, `claims TEXT NOT NULL`, `related TEXT` | Stores answer claims and citations as JSON. Saved abstentions keep up to three related passages as JSON. A null page means whole-book scope. An index on `(book_id, id DESC)` supports newest-first history. |
| `reading_positions` | `book_id TEXT PRIMARY KEY`, `page INTEGER NOT NULL` | The last PDF page or EPUB location read in each book. It survives reimporting the same file. |
| `highlights` | `id INTEGER PRIMARY KEY`, `book_id TEXT NOT NULL`, `page INTEGER NOT NULL`, `quote TEXT NOT NULL`, `prefix TEXT NOT NULL`, `suffix TEXT NOT NULL`, `note TEXT NOT NULL`, `block INTEGER`, `created TEXT NOT NULL` | Saved highlights by physical PDF page or EPUB location, with the text around each quote and an optional note. `block` is the EPUB block the quote starts in. An index on `(book_id, page, id)` supports reading order. |
| `passages` (FTS5) | `book_id`, `page`, `section`, `body` | Stores searchable text by PDF page or EPUB location. FTS5 indexes `section` and `body`. |
| `epub_books` | `book_id`, `creators`, `language`, `location_version` | EPUB metadata and location format version. |
| `epub_locations` | `book_id`, `location`, `linear`, `href`, `content` | Structured content by location, with spine source and reading-order flag. |
| `epub_anchors` | `book_id`, `href`, `fragment`, `location`, `block` | Maps an EPUB source anchor to a reader location and block. |
| `epub_contents` | `book_id`, `position`, `depth`, `title`, `location`, `block` | Ordered Contents entries and their targets. |
| `epub_page_markers` | `book_id`, `position`, `label`, `location`, `block` | Publisher page labels and the location and block where each page starts, for **Publisher page** navigation. |
| `epub_resources` | `book_id`, `resource`, `path`, `media_type`, `width`, `height` | Validated local images and dimensions. |
| `book_passages_v2_<hash>` (FTS5, one per book) | `page`, `ordinal`, `section`, `body` | Derived paragraph and code passages. Search ranks `section` and `body` within this book. |
| `app_settings` | `key TEXT PRIMARY KEY`, `value TEXT NOT NULL` | App-wide settings stored on the server. `semantic_indexing` is `on` or `off`; a missing row means off. |
| `semantic_jobs` | `id INTEGER PRIMARY KEY`, `book_id TEXT NOT NULL UNIQUE`, `status TEXT NOT NULL`, `indexed INTEGER NOT NULL`, `total INTEGER NOT NULL`, `model TEXT NOT NULL`, `fingerprint TEXT`, `error TEXT` | At most one embedding job per book: `queued`, `running`, `paused`, `failed` or `complete`, with the passages saved so far and the cache identity of those vectors. |
| `semantic_vectors` | `book_id TEXT NOT NULL`, `position INTEGER NOT NULL`, `page INTEGER NOT NULL`, `vector BLOB NOT NULL` | One unit-length float32 vector per passage, in passage order, with a composite primary key of `(book_id, position)`. |

`pages.book_id`, `book_ocr.book_id`, `ocr_pages.book_id`, `question_history.book_id`, `reading_positions.book_id`, `highlights.book_id`, `passages.book_id`, `semantic_jobs.book_id`, and `semantic_vectors.book_id` reference the book ID in application
code. The schema uses 1-based physical page numbers throughout. The per-book
index name uses a SHA-256 hash of the book ID, and the index is built from
`passages` on first search.

### Back up and move your library

A backup is one ZIP file with the whole library: the original PDFs and EPUBs,
titles, highlights and notes, saved answers, reading positions, settings, page
text, OCR text and word positions, and semantic indexes. A restored library
uses its OCR without Tesseract. It can reuse semantic indexes when the
embedding model and its digest match. Otherwise, build them again from the
library panel.

Run these commands from the repository root. Back up the library in
`FOLIOTRACE_DATA`, or `.foliotrace` when it isn't set:

```sh
uv run --locked python -m backend.backup create ~/foliotrace-backup.zip
```

Add `--from /path/to/folio-library` to back up another folder. You can back
up while Foliotrace is running. The backup uses a consistent SQLite snapshot.
When moving to another machine, stop Foliotrace before the final
backup so that later changes aren't left behind. The command never replaces an
existing file. If a book in the snapshot disappears before it is copied,
the command stops and asks you to try again.

Check a backup after copying it to the new machine. Verification uses
temporary space for the database and leaves the archive and library untouched:

```sh
uv run --locked python -m backend.backup verify ~/foliotrace-backup.zip
```

Restore it into a folder that doesn't exist yet, then start Foliotrace with
that folder:

```sh
uv run --locked python -m backend.backup restore ~/foliotrace-backup.zip --to ~/folio-library
FOLIOTRACE_DATA="$HOME/folio-library" uv run --locked uvicorn backend.main:app
```

In Windows PowerShell:

```powershell
uv run --locked python -m backend.backup create "$HOME\foliotrace-backup.zip"
uv run --locked python -m backend.backup verify "$HOME\foliotrace-backup.zip"
uv run --locked python -m backend.backup restore "$HOME\foliotrace-backup.zip" --to "$HOME\folio-library"
$env:FOLIOTRACE_DATA = "$HOME\folio-library"
uv run --locked uvicorn backend.main:app
```

Restore checks the whole backup in a temporary sibling folder before
publishing the completed library. The backup must contain exactly the books
its database lists, and each book's SHA-256 must
match its ID. The database must pass SQLite's integrity check, and its
highlight, answer and reading-position counts must match the backup's
manifest. A damaged, incomplete or unexpected backup stops with the reason,
and the destination folder isn't created. Restore never writes into an
existing folder, so your current library stays as it was. The destination
filesystem must support an atomic move that refuses to overwrite an existing
directory. Open a PDF and an EPUB in the restored library and check a
highlight, a saved answer and a reading position before retiring the old
library.

The ZIP isn't encrypted. It contains readable copies of your books, notes and
answers, so store it as carefully as the library itself.

For the hosted Windows test workflow, see
[Verify backups on GitHub Actions](docs/windows-backup-verification.md).

### Semantic index (experimental)

Foliotrace can embed each book's search passages with a local Ollama model in
the background. A finished index can then be used for whole-book answers.
Both settings are off by default, and BM25 stays the default retrieval.

1. Pull the embedding model once: `ollama pull qwen3-embedding:0.6b`. Set
   `FOLIOTRACE_EMBEDDING_MODEL` when starting the app to use another one.
2. Open **Settings** and select **Build semantic indexes with Ollama**.
3. Open a book and choose **Build semantic index** under it in the library.
   Progress shows indexed passages out of the book's total.
4. Choose **Pause indexing** to stop after the current batch, and
   **Resume indexing** to continue from the last saved batch.

- One book is indexed at a time. Further builds wait in a queue.
- Vectors are saved in batches of 8 passages. If the app stops, the build
  resumes after the last saved batch when the app starts again.
- Indexing waits before its next batch while an Ollama answer is being
  written. Reading, Find in book and keyword search keep running.
- If Ollama isn't running or the model is missing, the build stops, keeps its
  progress and shows the command that fixes it. Choose **Resume indexing**
  afterwards.
- A change to the book's passages, the model name or the installed model's
  digest discards the saved vectors and starts again. Choose **Check semantic
  index** on a finished book after updating the model.
- Turning the setting off stops after the current batch. Queued books continue
  when it is turned back on.
- Deleting a book removes its job and vectors in the same transaction. A
  batch that finishes later is discarded.

On the 16 GB Intel MacBook Pro, with Ollama on CPU, a 670-page book took
about 53 minutes.

To use the index, open **Settings** and select **Use hybrid search for
answers**. Whole-book questions then embed the question (with a 3-second
limit) and merge the BM25 and semantic page rankings. **Find in book**,
**This page** questions and answers taken from the PDF's metadata are
unchanged. When the book has no finished, current index, Ollama is
unavailable or busy indexing, or the question takes too long to embed, the
question uses keyword search and the answer panel says why. On the benchmark
book, hybrid search found the evidence for 16 more of 44 reader-worded
questions, with no losses, and added about 0.9 s to each question. See
[Semantic indexing](docs/semantic-indexing.md) for the API, measurements and
limits.

### Local-only access

Foliotrace has no accounts. By default FastAPI listens on loopback, and the app
also checks the destination host and the browser origin.

- The `Host` header must name a loopback address, such as `127.0.0.1`,
  `localhost` or `[::1]`. Other names receive status 400, which blocks DNS
  rebinding attacks.
- Requests that change data (`POST`, `PUT`, `PATCH` and `DELETE`) are refused with status 403
  when the browser reports another origin. Command-line tools such as `curl`
  send no `Origin` header and are allowed.
- Questions, answer requests and history writes have a 1 MB body limit.
  PDF imports use `FOLIOTRACE_MAX_UPLOAD_MB`.
- App pages, PDFs, and local-access errors forbid framing (`X-Frame-Options: DENY` and
  `frame-ancestors 'none'`), so another website cannot load Foliotrace in a
  hidden frame and trick a click. Responses also send
  `X-Content-Type-Options: nosniff`.

To reach the app through another host name, such as a name in `/etc/hosts`,
list it in `FOLIOTRACE_ALLOWED_HOSTS`, separated by commas.

```sh
# Accept requests addressed to foliotrace.lan as well as loopback addresses.
FOLIOTRACE_ALLOWED_HOSTS="foliotrace.lan" uv run --locked uvicorn backend.main:app
```

## Ask questions

Open a book and select **Ask book**. On a compatible Google Chrome profile,
Foliotrace prefers Chrome's on-device model. When the model needs a one-time
download, Foliotrace tries Ollama first. If Ollama fails, the answer panel offers
Chrome AI setup when available. Choose **Stop answering** to cancel an active
request and keep the question and its retry options. To prefer Ollama for future questions, choose it under
**Settings → Answer engine**.

Other browsers and Chrome profiles where the model is unavailable use Ollama
with `qwen3.5:4b` by default. If Ollama is offline, start it and use
**Retry with Ollama**. The submitted question, page scope, and evidence stay
visible. If the launcher’s model check fails, the PDF library still opens
and can guide you to Chrome setup. Citations link to the original PDF pages.

Answers stream as they are written. The panel first reports that the model is
reading the evidence, which takes the longest on a cold model, then shows a
**Draft answer** with the text so far. Sources and citation links appear once
the answer is complete and its citation IDs match retrieved passages. Only the
completed answer is saved. Open the cited page to check whether the passage
supports the claim. When the model finds no answer but the search found
passages, **Related passages** lists up to three of them with their sections.
Each link opens the passage in the reader, with highlighting when available.
Stopping discards the draft and closes the request to Ollama, as does closing
the page.

`POST /api/books/{id}/answer` returns newline-delimited JSON
(`application/x-ndjson`): `{"type": "delta", "text": …}` events carry the
model's raw JSON output, then the stream ends with one
`{"type": "answer", "claims": […]}` or `{"type": "error", "message": …}`
event. Unknown books and pages outside the book fail with 404 or 422 before the
stream starts.

A whole-book question retrieves its evidence once. `POST /api/books/{id}/ask`
returns the passages, a `retrieval` object (`method`, `fallback`, `message`)
and a signed `evidence_token`. The app sends both back as `evidence` with
`/answer`, so Chrome, Ollama and every retry cite the same passages with the
same IDs. Evidence that was changed or signed by an earlier server run gets
status 409. Requests without `evidence` retrieve it again.

Choose **This page** to ask about the physical PDF page shown next to the
option. The question uses the indexed text from that page, including OCR text
when available. The submitted page stays fixed if you navigate while the answer
loads. **Whole book** is the default.

If your browser supports speech recognition, select **Dictate question** and
allow microphone access. Speak in your browser's preferred language, then
review the text in the question field before submitting. Dictation appends
to your draft. Your browser may send audio to its speech recognition service.

In Firefox, enable **Speech recognition** under **Settings → AI Controls**
and approve the first-use model download and microphone permission. Wait until
Foliotrace says **Listening** before speaking. Firefox processes speech on
your device. See [Mozilla's speech recognition troubleshooting guide](https://support.mozilla.org/en-US/kb/speech-recognition-firefox).

Foliotrace saves answers with claims in the local library database. It also
saves a "Not enough evidence" answer when the search found related passages,
together with up to three of them. Use **Past questions** to reopen an answer
with its original citations and engine, or a saved abstention with its original
related passages, without searching again. You can also delete an entry. Each
book has its own history.

Choose **Copy as Markdown** below an answer to copy the question, the book
title, each claim with numbered citations, and a **Sources** list naming every
cited page. Each page shows its printed label, when available, and its PDF page.
Citations link back to the page in Foliotrace on this computer. The export
escapes Markdown syntax in the question, answer, and book metadata.

The [local model guide](docs/local-models.md) covers setup, laptop compatibility,
the model comparison, and answer evaluation. It also documents
[Qwen4-35B-A3B as a future candidate](docs/local-models.md#future-candidate-for-more-capable-laptops-and-desktops)
for more capable laptops and desktops.

The [browser AI guide](docs/browser-ai.md) covers Chrome and Edge setup,
DevTools checks, and browser support for the on-device answer engine.

## Develop and check

After installing the dependencies above, run these commands from the repository
root in separate terminals. Stop any previous FastAPI server on port 8000 first.

```sh
# Terminal 1. Run the API and reload when Python files change.
uv run --locked uvicorn backend.main:app --reload

# Terminal 2. Run the frontend and forward API requests to port 8000.
npx -y pnpm@12.26.0 --dir frontend dev
```

Open the address Vite prints for live frontend updates.

| Command | Purpose |
| --- | --- |
| `npx -y pnpm@12.26.0 --dir frontend lint` | Lint the frontend with Oxlint. Warnings fail the command. |
| `npx -y pnpm@12.26.0 --dir frontend test` | Test frontend helpers, such as the Markdown answer format and streamed answer drafts, with Node's test runner. |
| `npx -y pnpm@12.26.0 --dir frontend check` | Check the Svelte app and type-check the Node-based frontend tests. |
| `uv run --locked ruff check backend` | Lint the Python backend. |
| `uv run --locked ruff format --check backend` | Verify backend formatting without writing changes. |
| `uv run --locked ruff format backend` | Apply Ruff formatting to the backend. |
| `uv run --locked ty check` | Type-check the backend. |
| `uv run --locked python -m unittest discover -s tests` | Test answer handling, citation validation and local-only access without running Ollama. |

Ruff is installed as a development dependency through uv. Its configuration
in `pyproject.toml` targets Python 3.14 and includes import sorting,
Python upgrade checks, and bugbear rules.

### Evaluate retrieval

Run the top-five evaluation with the same 670-page copy of *Effective Python,
3rd Edition* used to verify the citations. Pass the path to your copy.

```sh
# Replace the placeholder with the path to your copy. Keep the quotes for spaces.
uv run --locked python -m backend.evaluate_retrieval "/path/to/Effective Python.pdf"
```

The evaluation creates a temporary library and reports the expected and returned
physical PDF pages for the ranked passages. It exits with status 1 if any positive
case misses required evidence. The unsupported question is reported separately
so unrelated keyword matches are visible. Pass `--data-dir /path/to/eval-index`
to reuse the evaluation index across runs.

The same run then measures retrieval misses. It asks about 28 items twice: once
in the book's wording and once in a reader's own words, which avoid the item's
key terms. A question is found when a page of its item is among the five pages
search returns. Each miss gets one of two causes:

- **Ranking miss:** the item's pages share a distinctive question word, one on
  at most 5% of the book's indexed pages, yet keyword search ranks them below
  the top five. These are candidates for testing ranking changes.
- **Vocabulary gap:** the item's pages share no distinctive indexed word with
  the question. These are candidates for testing query expansion or embeddings.

The report lists each miss, the best matching PDF page in the item, its rank,
and any distinctive shared words. The index matches section headings as well
as passage text. Pass `--json run.json` to save the case-by-case results and
benchmark settings. These cases are measurements and do not affect the exit status.

Measurements with BM25 keyword search, before and after ignoring word pairs
the book uses only once:

| Run | Wording | Found first | In top five | Mean reciprocal rank | Ranking misses | Vocabulary gaps |
| --- | --- | --- | --- | --- | --- | --- |
| Before | Book | 23/28 | 28/28 | 0.899 | 0 | 0 |
| Before | Reader | 7/28 | 15/28 | 0.415 | 4 | 9 |
| After | Book | 23/28 | 28/28 | 0.899 | 0 | 0 |
| After | Reader | 9/28 | 16/28 | 0.460 | 3 | 9 |

The best matching item page moved up for 8 of the 56 queries, including one
ranking miss that entered the top five. None moved down. The six original
checks returned the same pages. Three ranking misses remain.

The reader questions deliberately avoid the book's terms, so this is a stress
test on one book. A hit means an item page was retrieved. It does not measure
whether the answer engine used the right passage or gave a correct answer.

#### Evaluate EPUB retrieval

The [EPUB retrieval benchmark](docs/epub-retrieval-evaluation.md) uses a
synthetic, public-domain book in the repository, so it needs no copy of a
commercial book. It measures BM25 and, when the embedding model is installed,
the app's hybrid retrieval on the same questions.

```sh
uv run --locked python -m backend.evaluate_epub_retrieval --no-hybrid
```

#### Compare keyword, embedding, and hybrid retrieval

See the [retrieval evaluation guide](docs/retrieval-evaluation.md) for the full
developer workflow, including how to verify rankings across repeat runs.

The optional experiment compares the app's BM25 ranking with cosine similarity
from an Ollama embedding model and reciprocal rank fusion of the two page
rankings (`k=60`). It covers the 56 wording queries, 16 held-out reader
questions, and the six original evidence checks. It does not call an answer
model or change how the app searches.

```sh
# Pull the additional model once. Keep the report and index outside the app library.
ollama pull qwen3-embedding:0.6b
uv run --locked python -m backend.evaluate_embeddings "/path/to/Effective Python.pdf" \
  --data-dir /tmp/foliotrace-embedding-index \
  --json-dir /tmp/foliotrace-embedding-report
```

The first run embeds the book's indexed passages. Later runs reuse the vector
index when the model digest and indexed passages match. The reports
(`bm25.json`, `embeddings.json`, and `hybrid.json`) include per-query evidence,
rank, top-five hits, changes from BM25, and timing. For the six original
checks, a hit requires all evidence groups to be present in the top five.
Query latency includes scoring the full page ranking and, where applicable,
embedding the query via Ollama. Hybrid latency adds the measured times for
both ranks and fusion, as if run serially.

On a 16 GB Intel MacBook Pro using Ollama on CPU with
`qwen3-embedding:0.6b`, the first full run produced these top-five hits and
mean reciprocal ranks:

| Method | Book wording | Reader wording | Held-out reader | Original checks |
| --- | ---: | ---: | ---: | ---: |
| BM25 | 28/28 · 0.899 | 16/28 · 0.460 | 7/16 · 0.308 | 6/6 · 0.625 |
| Embeddings | 28/28 · 1.000 | 25/28 · 0.685 | 14/16 · 0.812 | 6/6 · 0.625 |
| Hybrid | 28/28 · 0.982 | 26/28 · 0.669 | 13/16 · 0.611 | 6/6 · 0.750 |

Hybrid recovered ten reader-worded misses and six held-out misses while
preserving all BM25 top-five hits. Embeddings alone did better on held-out
questions overall and lost two of BM25's reader-worded hits. These are retrieval
results on one book.

The model occupied 639 MB on disk. Embedding 2,321 passages took 53 minutes
and produced a 10.7 MB vector index. In the first warm query run, median/p95 latency was
6.9/17.6 ms for BM25, 633/1,057 ms for embeddings, and 640/1,076 ms for hybrid.
The cached rerun matched every query's rank and top-five pages, but 13 embedding
requests took at least 10 seconds. Hybrid median/p95 was 672 ms/55 seconds in
that run, so the first run's latency is not a reliable upper bound.
The retrieval gains justify an opt-in trial. Keep BM25 as the default until
indexing can run in the background and the gains are confirmed on more books.

## Inspiration

Foliotrace was inspired by Book Brain’s approach to building a local, searchable
library from books. [Book Brain](https://github.com/xjli1972/book-brain)
