# Reproduce the retrieval benchmarks

Run these commands from the repository root. Start with the Python setup in
[Manual setup](../README.md#manual-setup). The commands below use a macOS or
Linux shell.

For EPUBs, see the [EPUB retrieval benchmark](epub-retrieval-evaluation.md),
which uses a synthetic book stored in the repository.

## Prepare a scratch library

Use the same 670-page copy of *Effective Python, 3rd Edition* as the benchmark.
Both evaluators check the file's SHA-256 because the expected physical page
numbers depend on this exact PDF.

```sh
# Replace the placeholder with your copy. Keep the quotes around paths.
foliotrace_pdf="/path/to/Effective Python.pdf"
foliotrace_eval_dir=$(mktemp -d)
printf 'Evaluation directory: %s\n' "$foliotrace_eval_dir"

# Run the BM25 checks and save all 56 wording cases.
uv run --locked python -m backend.evaluate_retrieval "$foliotrace_pdf" \
  --data-dir "$foliotrace_eval_dir/index" \
  --json "$foliotrace_eval_dir/bm25-baseline.json"
```

The six original evidence checks determine the exit status of this command.
Keep the scratch directory to reuse the extracted text. In a new shell, set
`foliotrace_eval_dir` to the path printed above.

## Run and repeat the embedding experiment

Use the existing Ollama service on `127.0.0.1:11434`. If it is stopped, start
it with `ollama serve` in a separate terminal. See [Local models](local-models.md)
for setup and compatibility checks.

```sh
ollama pull qwen3-embedding:0.6b
ollama list
# Inspect the installed model size and digest.
curl -fsS http://127.0.0.1:11434/api/tags

uv run --locked python -m backend.evaluate_embeddings "$foliotrace_pdf" \
  --model qwen3-embedding:0.6b \
  --data-dir "$foliotrace_eval_dir/index" \
  --json-dir "$foliotrace_eval_dir/run-1"

# Run during or shortly after the benchmark to inspect CPU or GPU placement.
ollama ps

# Reuse the same vector index and save a separate report for comparison.
uv run --locked python -m backend.evaluate_embeddings "$foliotrace_pdf" \
  --model qwen3-embedding:0.6b \
  --data-dir "$foliotrace_eval_dir/index" \
  --json-dir "$foliotrace_eval_dir/run-2"
```

The first vector build took 53 minutes on the 16 GB Intel MacBook Pro. Use
the same data directory and model tag to reuse the cache. A change to the
model digest or indexed passages triggers a rebuild. The evaluator saves a
new vector cache after a complete build, so an interrupted first build starts
over. Use a fresh scratch directory to measure build time again.

Each run writes `bm25.json`, `embeddings.json`, and `hybrid.json`. Read
`changes_from_bm25` in the embedding and hybrid reports to see which cases
entered or dropped out of the top five. A completed embedding run reports
the original checks as metrics. Inspect those results when making a shipping
decision.

## Verify the rerun

Compare ranks and the actual top-five pages. Matching aggregate scores alone
can hide changes to individual results. The command also prints latency
from each run, which can vary even when rankings match.

```sh
uv run --locked python - "$foliotrace_eval_dir/run-1" "$foliotrace_eval_dir/run-2" <<'PY'
import json
import sys
from pathlib import Path

first, second = map(Path, sys.argv[1:])
matched = True
for method in ("bm25", "embeddings", "hybrid"):
    before = json.loads((first / f"{method}.json").read_text(encoding="utf-8"))
    after = json.loads((second / f"{method}.json").read_text(encoding="utf-8"))
    for key in ("pdf_sha256", "passage_index_version", "model_digest", "rrf_k", "top_k"):
        if before["settings"][key] != after["settings"][key]:
            raise SystemExit(f"{method}: setting {key} differs between runs")
    for left, right in zip(before["results"], after["results"], strict=True):
        if any(left[key] != right[key] for key in ("set", "item", "question", "evidence")):
            raise SystemExit(f"{method}: queries or evidence differ between runs")
        if (left["rank"], left["top_pages"]) != (right["rank"], right["top_pages"]):
            matched = False
            print(f"{method}: changed rank or pages for {left['question']}")
    print(f"{method}: {len(after['results'])} queries, latency {before['latency']} → {after['latency']}")

sys.exit(0 if matched else 1)
PY
```

For code changes, the offline tests use a fake embedder. Ollama can stay off
while running them.

```sh
uv run --locked python -m unittest discover -s tests -p 'test_evaluate_*.py'
uv run --locked ruff check backend scripts tests
uv run --locked ty check
uv run --locked python -m unittest discover -s tests
```
