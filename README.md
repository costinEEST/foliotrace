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
  - [Ollama commands](#ollama-commands)
  - [Check laptop compatibility](#check-laptop-compatibility)
- [Develop and check](#develop-and-check)
  - [Evaluate retrieval](#evaluate-retrieval)
  - [Evaluate generated answers](#evaluate-generated-answers)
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

Ollama is optional for PDF search and required for generated answers. Open a
book and select **Ask book** once the local model is ready.
Foliotrace shows matching passages while the model works. When there is
insufficient evidence, it says so. If Ollama is unavailable, the retrieved
passages stay visible.

The backend sends retrieved passages to Ollama on `127.0.0.1:11434`. It validates
the model's citation IDs against those passages before linking to the physical
PDF pages. Set `FOLIOTRACE_OLLAMA_MODEL` before starting FastAPI to use another
installed structured-output chat model.

For an exception question with one clearly matching traceback, Foliotrace
can show the example and its exact exception type directly from the cited page.

### Ollama commands

Start the Ollama app or run `ollama serve` in a separate terminal if you use
the CLI. Run `ollama list` to verify that the server responds. Download
`qwen3.5:4b` only if it is missing from the list.

| Command | Purpose |
| --- | --- |
| `ollama --version` | Check the installed Ollama version. |
| `ollama serve` | Start the local server from the CLI. |
| `ollama list` | List models downloaded to this computer. |
| `ollama pull qwen3.5:4b` | Download the default model used by Foliotrace. |
| `ollama ps` | See loaded models and their CPU or GPU usage. |

### Check laptop compatibility

The benchmark checks whether the laptop can generate short local answers at a
useful speed.

On macOS, check the OS version, CPU, and memory, then compare them with
[Ollama's macOS requirements](https://docs.ollama.com/macos). Ollama supports
macOS 14 or newer. It can use CPU and GPU on Apple silicon and runs on the CPU
on Intel Macs.

```sh
sw_vers
uname -m
system_profiler SPHardwareDataType
```

From the repository root, run the benchmark and check where the model ran.
Use `--model <name>` to test another installed chat model.

```sh
uv run --locked python -m backend.benchmark_ollama
ollama ps
```

The script sends a short sample passage to the local Ollama server and reports
total time, model load time, output tokens per second, and whether the answer
includes the requested passage ID. The first run includes model load time if
the model is unloaded. The repeat run reuses the loaded model. Use the repeat
time to judge follow-up latency and the first time to judge startup latency.

On a six-core Intel Core i7 Mac with 16 GB of RAM, the model took **19.3 s**
on a cold run and **7.8 s** on a warm run with a 2,048-token context. Both
answers explained iterator length checking correctly and omitted the citation.
This short benchmark measures a single prompt. Longer passages or answers can
take more time.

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

### Evaluate generated answers

Start Ollama with the model used by the app. Run the evaluation against the same
*Effective Python* PDF used for the retrieval checks.

```sh
uv run --locked python -m backend.evaluate_answers "/path/to/Effective Python.pdf"
```

The evaluation uses the **Ask book** backend and prints each answer, its physical
PDF citations, and elapsed time. It checks that the iterator and insertion
questions contain the expected terms in claims citing pages 108 and 529,
respectively, and that the Flask-to-FastAPI question receives no claims.
The command exits with status 1 if any case fails or Ollama is unavailable.
These checks cover specific wording and sources on this sample. On a
CPU-only laptop, allow a few minutes for all three answers.

Use `--data-dir /path/to/eval-index` to share a cached index with the retrieval
evaluation. The default temporary library isolates the benchmark from the
other books in your library.

## Inspiration

Foliotrace was inspired by Book Brain’s approach to building a local, searchable
library from books. [Book Brain](https://github.com/xjli1972/book-brain)
