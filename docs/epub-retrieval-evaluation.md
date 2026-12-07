# EPUB retrieval benchmark

This benchmark measures where whole-book search finds the right evidence in
an EPUB, especially when a reader's wording differs from the book's. It
complements the [PDF retrieval benchmark](retrieval-evaluation.md), which
needs a specific commercial PDF. Everything this one needs is in the
repository.

It measures and does not change anything: production ranking, the PDF
benchmark and the app's settings are untouched. The run uses a scratch
library, never your own.

## Fixture

[`benchmarks/epub-retrieval/book.md`](../benchmarks/epub-retrieval/book.md) is
*Keeping Small Web Services Running*, a short operations handbook written for
this benchmark by Foliotrace contributors and dedicated to the public domain
(CC0 1.0). It is synthetic: no text was copied from another book.

The evaluator builds it into an EPUB 3 with one spine document per section,
a navigation document, a table, lists and code. The build is byte-identical
on every machine, because ZIP entries are stored uncompressed with a fixed
timestamp. Every report records the EPUB's SHA-256, the location splitter
version and the passage index version, so results from a different fixture
or splitter are easy to spot.

| Property | Value |
| --- | --- |
| Fixture SHA-256 | `6e7a79ca1bb83433ef1bad71de9691e2259b78ea302c677f15fafcdf9b8508c0` |
| Locations | 52 (50 sections; two sections span two locations) |
| Indexed passages | 108 |
| Non-linear documents | 1 (notes) |

Besides the sections the questions are about, the book contains
near-neighbour sections, such as read replicas next to backups and canary
deploys next to feature flags. It also has short chapter summaries and a
glossary that repeat topic names, as real technical books do. These give
keyword search realistic wrong answers to rank.

## Questions and expected evidence

[`benchmarks/epub-retrieval/cases.json`](../benchmarks/epub-retrieval/cases.json)
annotates the expected evidence by section id. The evaluator resolves each
section to the stable EPUB locations its document was split into, and reports
both.

| Set | Questions | What it tests |
| --- | ---: | --- |
| Book wording | 16 | Exact terms from the section, such as "token bucket" or "SIGTERM" |
| Reader wording | 16 | The same 16 sections, described the way someone who hasn't read them would ask, avoiding their key terms |
| Two sections | 2 | Questions that need evidence from two sections; both must be in the top five |
| Held out | 8 | Reader-worded questions about 7 sections no other whole-book question covers, plus the daylight-saving part of the scheduled-jobs section |
| One location | 6 | Questions asked with the "This location" scope, each with the phrase that answers it |
| Unsupported | 6 | Questions the book cannot answer, each listing sections that look related (decoys) |

The held-out set was written, with its expected evidence, in the same edit as
the other questions and before the first benchmark run. Don't tune ranking
against it. To test a tuned ranking honestly, add a new held-out set first.

One change was made after the first run. That run used a 27-location version
of the book, where BM25 found every question in its top five, because five
locations were a fifth of the book. Before any hybrid or answer run, 25
near-neighbour sections and chapter summaries were added. No question or
expected evidence changed; the new sections were only added to the
unsupported questions' decoy lists. The held-out BM25 results on the smaller
book had been seen by then.

## Measurements

- **Top 1 and top 5:** the rank at which the full location ranking first
  contains every evidence group. Top 5 matches the five passages the answer
  model receives.
- **MRR:** mean reciprocal rank over the full ranking; a question whose
  evidence never appears counts 0.
- **Latency:** the wall time of the call the app makes for answer evidence:
  `Library.search` for BM25, and `HybridRetriever.retrieve` for hybrid,
  including embedding the question through Ollama.
- **Highlight anchors:** how many evidence passages' highlight anchors occur,
  after whitespace normalization, in the stored text for the location.
  This checks anchor text. Browser highlighting also depends on rendered
  text and an unambiguous match.
- **One location:** whether the scoped evidence includes the answering passage,
  and the keyword rank of that passage within the location.
- **Unsupported:** whether retrieval supplied evidence at all, and whether a
  related-looking section was among it. This is reported separately from
  whether the answer model abstained.
- **Answers (`--answers`):** the answer model's outcome for every non-book
  question: `cited` (all required evidence groups are represented),
  `partly cited`, `cited elsewhere`, `abstained` or `error`. Scoring
  measures where the answer cited. Claim accuracy requires review against
  the cited text. For unsupported questions, the expected outcome is
  `abstained`.

The `semantic` rows rank by the embedding alone. Production never answers
from that ranking; it is shown to explain the hybrid results.

## Reproduce

Run from the repository root after the [manual setup](../README.md#manual-setup).

```sh
# BM25 only. Needs nothing but the Python environment; takes a few seconds.
uv run --locked python -m backend.evaluate_epub_retrieval --no-hybrid
```

For hybrid retrieval, start Ollama and install the app's embedding model. The
evaluator uses the app's own semantic indexer and hybrid retriever, with the
same model the app uses (`FOLIOTRACE_EMBEDDING_MODEL`, by default
`qwen3-embedding:0.6b`).

```sh
ollama pull qwen3-embedding:0.6b
foliotrace_epub_eval=$(mktemp -d)
uv run --locked python -m backend.evaluate_epub_retrieval \
  --data-dir "$foliotrace_epub_eval/library" \
  --json "$foliotrace_epub_eval/run-1.json"
```

The first run embeds the 108 passages (89 s on the machine below). A second
run with the same `--data-dir` reuses compatible vectors. Use an empty
directory on the first run. Subsequent runs accept the directory initialized
by this benchmark. Without Ollama or the model, the evaluator prints why
and measures BM25 only.

The app gives up on a question's embedding after 3 seconds and falls back to
BM25. The benchmark waits up to 30 seconds (`--query-timeout`), so a slow
first embedding doesn't turn a hybrid measurement into a BM25 one. If a
hybrid query still falls back, the benchmark exits with the reason so
its ranking cannot be counted as a hybrid result.

To also measure the answer model (`FOLIOTRACE_OLLAMA_MODEL`, by default
`qwen3.5:4b`), add `--answers`. A full comparison makes 70 generation
calls and took 52 minutes on the machine below. The JSON report includes the
retrieved passages and the generated claims for review.

```sh
ollama pull qwen3.5:4b
uv run --locked python -m backend.evaluate_epub_retrieval \
  --data-dir "$foliotrace_epub_eval/library" --answers \
  --json "$foliotrace_epub_eval/run-2-answers.json"
```

The offline tests use a fake embedder, so Ollama can stay off:

```sh
uv run --locked python -m unittest tests.test_evaluate_epub_retrieval
```

## Results

Measured on 7 December 2026 on a 16 GB Intel MacBook Pro (Core i7-9750H),
Ollama 0.40.10 on CPU, `qwen3-embedding:0.6b` (digest `ac6da0df…`), answer
model `qwen3.5:4b`.

### Whole-book retrieval

Each cell shows top 1 · top 5 · MRR.

| Set | BM25 | Hybrid | Embeddings only |
| --- | --- | --- | --- |
| Book wording (16) | 16 · 16 · 1.000 | 16 · 16 · 1.000 | 16 · 16 · 1.000 |
| Reader wording (16) | 5 · 14 · 0.520 | 10 · 16 · 0.773 | 10 · 13 · 0.720 |
| Two sections (2) | 0 · 2 · 0.500 | 0 · 2 · 0.500 | 0 · 2 · 0.500 |
| Held out (8) | 6 · 7 · 0.812 | 7 · 8 · 0.938 | 6 · 8 · 0.823 |
| All (42) | 27 · 39 · 0.758 | 33 · 42 · 0.878 | 32 · 39 · 0.836 |

| Method | Median latency | p95 latency |
| --- | ---: | ---: |
| BM25 | 1.9 ms | 2.5 ms |
| Hybrid | 561 ms | 629 ms |

All 208 BM25 and 210 hybrid highlight anchors occur in their location's text.

**BM25 misses**, all reader-worded:

- "How can I be confident that my saved copies of the data will actually
  work…" ranks the backups section 8th, behind read replicas, data retention
  and locks, which share "data" and "copies".
- "Visitors get a security warning saying our site isn't safe anymore…" ranks
  the certificate section 8th. The question shares no distinctive word with
  it; on-call handover and dependency updates rank first.
- Held-out "the hard drive filled up with old text output from the app" ranks
  the log rotation section 6th, behind caching and CDN sections.

**Hybrid** recovers all three (to ranks 3, 5 and 2) and moves 10 more
reader-worded or held-out questions up. No question leaves the top five, and
none moves down except one: "The platform keeps restarting all my app
instances whenever the database blips" drops from 1st to 2nd.

**Embeddings alone** would regress two questions out of the top five (that
same health-check question to 7th, and "a burst of failed requests every time
we release a new version" to 6th). The release question matches the deploy
strategies section by meaning, while keywords find graceful shutdown. Fusion
keeps both strengths, which supports the app's choice to fuse rather than
replace BM25.

Both two-section questions find both sections in the top five, but never
both at rank 1, as expected for questions that need two places.

### One location

The scoped search included the answering passage for all 6 questions. Keyword
rank within the location was 1 for 4 and 2 for 2. Locations in this book hold
2 to 5 passages and the scoped search sends up to 5, so this set confirms the
path works; it would only separate methods in books with longer locations.

### Unsupported questions

In this run, both methods returned five passages for each unsupported
question. In 5
of 6, a related-looking section was in that evidence: for example, the
payment-provider question got the webhooks section, which mentions payment
providers, and the email authentication question got the DNS section, which
mentions MX and TXT records. Whether the answer model then abstains is
a separate measurement.

### Answer-model evaluation

The `--answers` run finished on 7 December 2026 (52 minutes, 70 generation
calls, no errors). It started before the stricter scoring in `b6c425d`, so its
saved claims were rescored with the current `score_answer`. The current
retriever reproduced the saved location rankings, unsupported section lists
and scoped results. The original report records those summaries and the
claims. The review excerpts come from the reproduced retrieval. Rescoring changed one outcome: the health check and
graceful shutdown question (`c2-two-sections`) went from `cited` to `partly cited` with both
methods.

| Outcome | BM25 evidence | Hybrid evidence |
| --- | ---: | ---: |
| Unsupported questions abstained | 6/6 | 6/6 |
| Cited every required evidence group (26 supported questions) | 22/26 | 25/26 |
| Partly cited (a two-section question) | 1 | 1 |
| Cited only other sections | 2 | 0 |
| Abstained on a supported question | 1 | 0 |
| Median time per answer | 46 s | 42 s |

With the "This location" scope, the model cited the location for 5 of 6
questions and abstained on 1, in a median of 19.2 s.

Every claim was then read against the passage it cites. The claims that cite
the expected location quote or closely paraphrase that passage, so the cited
text supports them. One is weaker than its score: with hybrid evidence, the
certificate warning question (`s07-reader`) got "A renewed certificate was
written to disk but never loaded because the web server was not reloaded."
The passage mentions that only as one problem an outside probe catches. Its
main point, that the certificate expired, is not in the answer.

The failures, and where each one comes from:

| Question | Evidence | Outcome | Cause |
| --- | --- | --- | --- |
| `s04-reader`, saved copies of the data | BM25 | Cited read replicas: "Promote a replica in another region…" | Retrieval missed the backups section. The model then answered from a related section instead of abstaining. The claim is true to its passage but does not answer the question. |
| `s07-reader`, security warning | BM25 | Cited structured logging: "Keep personal data and secrets out of logs…" | Retrieval missed the certificate section. The model made a claim unrelated to the question instead of abstaining. |
| `h4`, disk filled with old output | BM25 | Abstained | Retrieval missed the log rotation section. Abstaining was the right response to that evidence. |
| `c2-two-sections`, readiness check during shutdown | Both | Cited graceful shutdown only | Both sections were in the evidence. The answer covers the readiness step from the shutdown section and omits the separate health-check citation required by the benchmark. |
| `p6`, deleting a log file doesn't free space | One location | Abstained | The answering sentence ("deleting it does not free the space") was in the evidence. The model overlooked it, probably because the question says "free any disk". |

The three cases where the model went wrong with the evidence it had
(`s04-reader` and `s07-reader` with BM25, and `p6`) were generated again
with the same evidence and gave the same result, at the app's temperature of 0.

Hybrid supplied all required evidence for the supported questions in this
run. The two off-topic BM25 answers came from retrieval misses and answered
a nearby topic. The model also abstained on all six deliberately unsupported
questions even though five had a related section in the evidence.

### Saved results

The evaluation artifacts are in
[`benchmarks/epub-retrieval/results/2026-12-07/`](../benchmarks/epub-retrieval/results/2026-12-07/):

- `run-1-retrieval.json`: the BM25 and hybrid retrieval run.
- `run-2-answers.json`: the answer run as recorded.
- `run-2-answers-rescored.json`: the same claims scored with the current
  evidence groups. Each answer keeps `outcome_before` and lists which evidence
  groups were in the evidence.
- `answer-review.md`: every claim next to the passages it cites.
- `recheck.json`: the three model failures, generated again.
- `rescore.py` and `recheck.py`: the scripts that produced the last three.
  They take the repository path, the benchmark's `--data-dir` and file paths
  as arguments. Run the hybrid retrieval command first to prepare the
  benchmark library for rescoring.

A new `--answers` run with the current code scores against evidence groups
directly. To reproduce this historical rescore after preparing the benchmark
library with the hybrid retrieval command above:

```sh
results_dir=benchmarks/epub-retrieval/results/2026-12-07
uv run --locked python -I "$results_dir/rescore.py" "$PWD" \
  "$foliotrace_epub_eval/library" "$results_dir/run-2-answers.json" \
  "$foliotrace_epub_eval/rescored.json" "$foliotrace_epub_eval/answer-review.md"
uv run --locked python -I "$results_dir/recheck.py" "$PWD" \
  "$foliotrace_epub_eval/library" "$foliotrace_epub_eval/recheck.json"
```

### Limits

- One synthetic book, and the same author wrote the book and the questions.
  Real books have longer locations, more sections and less regular wording.
- The sets are small: one question is about 4 percentage points in the supported set
  and 17 percentage points in the unsupported set.
- The unsupported questions are clearly outside the book. Questions that the
  book answers only partly, which are more likely to produce overconfident
  answers, are not tested.
- One answer model (`qwen3.5:4b`) at temperature 0, on CPU.
- Scoring counts cited locations. Whether a claim is supported by its cited
  text was judged by one reviewer reading `answer-review.md`, not
  automatically.
- Hybrid was measured with a 30 s embedding timeout. In the app, hybrid is
  opt-in and falls back to BM25 when the index is missing or a question takes
  more than 3 s to embed, so readers see the BM25 column in those cases.
- Highlighting was checked as anchor text against stored location text, not
  in a browser.

## Decision

Keep the current EPUB ranking for this fixture. Hybrid retrieval put the expected
evidence in the top five for all 42 questions, and its answers cited that
evidence for 25 of 26 supported questions.

The next change belongs in answer generation: make whole-book answers abstain
when the passages are about a related topic but do not answer the question.
Both wrong answers in this run did that, and both are reproducible. They
appeared with BM25 evidence in the original run and the recheck. BM25 is the
default and also serves as the fallback when hybrid search is unavailable. Measure the change with this benchmark's
`--answers` run: `s04-reader` and `s07-reader` with BM25 evidence should
abstain, while the 6 unsupported abstentions and the 22 BM25 and 25 hybrid
fully cited answers stay as they are. Before changing the prompt, add a
separate set of partly answerable questions and annotate which parts the
book supports.

Evaluate citation highlighting separately in the browser.
