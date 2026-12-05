# Foliotrace

Search your books. Verify every hit on the original page.

The first version indexes PDFs with a native text layer and finds passages for a
question about the selected book. Citations open the original PDF in a
side-by-side reader. Import, storage, and search run locally.
With Ollama running, **Ask book** also generates an answer with clickable citations.

## Table of contents

- [Run locally](#run-locally)
- [Import and read PDFs](#import-and-read-pdfs)
  - [PDF numbering](#pdf-numbering)
  - [Local storage](#local-storage)
- [Ask questions with Ollama](#ask-questions-with-ollama)
- [Develop and check](#develop-and-check)
  - [Evaluate retrieval](#evaluate-retrieval)
- [Inspiration](#inspiration)

## Run locally

Install uv and Node.js 26. uv uses the Python 3.14 series specified in
`.python-version` and downloads it if needed. The frontend uses pnpm 12.26.0.
If pnpm is unavailable, replace `pnpm` below with `npx -y pnpm@12.26.0`.

Run these commands from the repository root.

```sh
uv sync --locked
pnpm --dir frontend install --frozen-lockfile
pnpm --dir frontend build
uv run --locked uvicorn backend.main:app
```

Open <http://127.0.0.1:8000>.

## Import and read PDFs

Choose, drop, or paste a PDF with searchable text.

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
Image-only pages and unmatched passages open at the cited page.

### Local storage

Uploaded PDFs and the SQLite index live in `.foliotrace/` by default. Set
`FOLIOTRACE_DATA` to use another directory.

Retrieval uses keyword search. Verified printed-page mappings and OCR are future
work.

## Ask questions with Ollama

Start Ollama with the default `qwen3.5:4b` model, open a book, and select
**Ask book**. Matching passages stay visible while the model works or if
Ollama is unavailable. Citations link to the original PDF pages.

The [local model guide](docs/local-models.md) covers setup, laptop compatibility,
the model comparison, answer evaluation, and the proposed Qwen4 CUDA setup.

## Develop and check

After installing the dependencies above, start FastAPI and Vite in separate
terminals for live frontend development. Open the address Vite prints.
Vite serves the frontend directly during development.

| Command | Purpose |
| --- | --- |
| `uv run --locked uvicorn backend.main:app --reload` | Run FastAPI and reload when Python files change. |
| `pnpm --dir frontend dev` | Run Vite with live updates and proxy API requests to FastAPI on port 8000. |
| `pnpm --dir frontend lint` | Lint the frontend with Oxlint. Warnings fail the command. |
| `pnpm --dir frontend check` | Check Svelte components and TypeScript with `svelte-check`. |
| `pnpm --dir frontend build` | Build the frontend into `frontend/dist` for FastAPI to serve. |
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
uv run --locked python -m backend.evaluate_retrieval "/path/to/Effective Python.pdf"
```

The evaluation creates a temporary library and reports the expected and returned
physical PDF pages. It exits with status 1 if any positive case misses required
evidence. The unsupported question is reported separately so unrelated keyword
matches are visible. Pass `--data-dir /path/to/eval-index` to reuse the evaluation
index across runs.

## Inspiration

Foliotrace was inspired by Book Brain’s approach to building a local, searchable
library from books. [Book Brain](https://github.com/xjli1972/book-brain)
