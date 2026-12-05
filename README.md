# Foliotrace

Search your books. Verify every hit on the original page.

Foliotrace indexes embedded PDF text and can use local OCR for scanned pages.
Citations open the original PDF in a side-by-side reader. Import, storage,
and search run locally.
**Ask book** generates cited answers with Chrome AI or Ollama.

## Table of contents

- [Run locally](#run-locally)
- [Import and read PDFs](#import-and-read-pdfs)
  - [PDF numbering](#pdf-numbering)
  - [Local storage](#local-storage)
    - [Database schema](#database-schema)
- [Ask questions](#ask-questions)
- [Develop and check](#develop-and-check)
  - [Evaluate retrieval](#evaluate-retrieval)
- [Inspiration](#inspiration)

## Run locally

Install uv and Node.js 26. uv uses the Python 3.14 series specified in
`.python-version` and downloads it if needed. The commands below use `npx` to
run the project's pinned pnpm version. If you already have pnpm 12.26.0,
you can use `pnpm` in place of `npx -y pnpm@12.26.0`.

Run these commands from the repository root.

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

## Import and read PDFs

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

Import progress counts processed pages and reaches 100% once the book and its
search index are saved. The reader tracks two stages, getting the page data
and rendering the page. Both progress bars have accessible labels and stage
descriptions, and PDF import announces when it completes.

### PDF numbering

Citations use the physical, 1-based PDF page as their destination. The reader can
display embedded PDF page labels, which often correspond to printed pages.
When a label is unavailable, the citation displays the physical page.
Embedded labels can be inspected in the reader alongside the physical page.
Click a citation to open its page. When Foliotrace can uniquely locate the
passage in the PDF text, it highlights the match and scrolls it into view.
On scanned pages, a unique match in the OCR text uses the saved word positions
to highlight the passage. Ambiguous or unmatched passages open at the cited page.

### Local storage

Foliotrace uses **SQLite** through Python's built-in `sqlite3` module, with
**FTS5** for keyword search. The database is a file on the same machine
and filesystem as the FastAPI backend. FastAPI opens the file in-process
and creates its tables automatically. The browser accesses the library
through FastAPI. The app uses SQLite's default connection and journaling
settings.

- `.foliotrace/library.sqlite3`, relative to the repository root, stores the
  book catalog, page labels, extracted page text, and search indexes.
- `.foliotrace/<sha256>.pdf` stores each original PDF alongside the database.

Each book gets its own paragraph and code search index on the first search.
Foliotrace builds it from the stored page text, so existing PDFs can be searched
without re-importing them.

To keep the database and PDFs in another directory, set `FOLIOTRACE_DATA`
when starting the app.

```sh
# Use the specified directory for this instance's library.
FOLIOTRACE_DATA="/path/to/folio-library" uv run --locked uvicorn backend.main:app
```

Verified printed-page mappings are future work.

#### Database schema

| Table | Columns | Role |
| --- | --- | --- |
| `books` | `id TEXT PRIMARY KEY`, `title TEXT NOT NULL`, `pages INTEGER NOT NULL` | One row per imported PDF. The ID is the file's SHA-256 hash and `pages` is the physical page count. |
| `pages` | `book_id TEXT NOT NULL`, `page INTEGER NOT NULL`, `label TEXT` | One row per physical page, with a composite primary key of `(book_id, page)` and an optional embedded PDF label. |
| `book_ocr` | `book_id TEXT PRIMARY KEY`, `language TEXT NOT NULL`, `layout_version INTEGER NOT NULL` | Records the OCR language and word-position format used by the last completed OCR import. |
| `ocr_pages` | `book_id TEXT NOT NULL`, `page INTEGER NOT NULL`, `words TEXT NOT NULL` | Stores recognized words and normalized bounding boxes as JSON, keyed by book and physical page. |
| `passages` (FTS5) | `book_id`, `page`, `section`, `body` | Stores embedded or OCR text by physical page for indexing. FTS5 indexes `section` and `body`. |
| `book_passages_v1_<hash>` (FTS5, one per book) | `page`, `ordinal`, `section`, `body` | Derived paragraph and code passages. Search ranks `section` and `body` within this book. |

`pages.book_id`, `book_ocr.book_id`, `ocr_pages.book_id`, and `passages.book_id` reference the book ID in application
code. The schema uses 1-based physical page numbers throughout. The per-book
index name uses a SHA-256 hash of the book ID, and the index is built from
`passages` on first search.

## Ask questions

Open a book and select **Ask book**. On a compatible Google Chrome profile,
Foliotrace prefers Chrome's on-device model. When the model needs a one-time
download, Foliotrace shows the retrieved passages and asks before starting
setup. You can answer with Ollama while setup is pending or retry with Ollama
if Chrome AI fails.

Other browsers and Chrome profiles where the model is unavailable use Ollama
with `qwen3.5:4b` by default. If Ollama is offline, start it and use
**Retry with Ollama**. The submitted question, page scope, and evidence stay
visible. Citations link to the original PDF pages.

Choose **Current page** to ask about the physical PDF page shown next to the
option. The question uses the indexed text from that page, including OCR text
when available. The submitted page stays fixed if you navigate while the answer
loads. **Whole book** is the default.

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
| `npx -y pnpm@12.26.0 --dir frontend check` | Check Svelte components and TypeScript with `svelte-check`. |
| `uv run --locked ruff check backend` | Lint the Python backend. |
| `uv run --locked ruff format --check backend` | Verify backend formatting without writing changes. |
| `uv run --locked ruff format backend` | Apply Ruff formatting to the backend. |
| `uv run --locked ty check` | Type-check the backend. |
| `uv run --locked python -m unittest discover -s tests` | Test answer handling and citation validation without running Ollama. |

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

## Inspiration

Foliotrace was inspired by Book Brain’s approach to building a local, searchable
library from books. [Book Brain](https://github.com/xjli1972/book-brain)
