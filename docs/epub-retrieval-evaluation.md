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
| Related topic | 5 | Answer-quality held-out questions on a topic next to one the book covers, such as encrypting backups; the expected answer is an abstention |
| General only | 5 | Answer-quality held-out questions the book answers only in general terms, such as a canary traffic percentage; each records the detail a good answer leaves out |
| Partly answerable | 6 + 2 | Questions with one part the book answers and one it doesn't, such as "How often should we run restore drills, and which backup software should we buy?" Each records the supported part, its section, and the part a good answer leaves out |

The partly answerable set was added on 7 December 2026, after the first
answer run had shown off-topic answers and before the whole-book prompt was
changed to address them. The parts it expects to stay unanswered were
checked against the book: none of them is covered anywhere.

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
`qwen3.5:4b`), add `--answers`. The original comparison made 70 generation calls and took 52 minutes
on the machine below. Including the partly answerable set brings a full run
to 82 calls. The JSON report includes the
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

### Whole-book prompt change

The answer run above pointed at answers to a nearby question. A change to the
whole-book prompt in `backend/answers.py` (`INSTRUCTIONS`) was then tested
against the old prompt on the same evidence. Its last rule changed from:

> Every claim needs passage IDs that directly support it. If the evidence does
> not establish an answer, return {"claims": []}. Related topics alone are
> insufficient.

to:

> Answer the reader's specific question, not a related one. Every claim must
> answer part of that question and needs passage IDs that directly support it.
> If the passages answer only part of the question, give claims for that part
> and leave the rest out. If they answer none of it, even when they discuss a
> related topic, return {"claims": []}.

Retrieval, citation validation and the "This location" prompt are unchanged.
The experiment used Ollama. Shipping the candidate as the shared prompt would
also affect Chrome's built-in AI, which was outside this evaluation.

**Method.** Both prompts used the same fixture and retrieval configuration.
The script recomputes evidence and checks the location or section summaries
against the historical results where available. The saved summaries establish
which locations were retrieved. They do not establish that the passages were
byte-identical across runs. Old-prompt answers for the supported and unsupported
questions come from the rescored answer run above, which the recheck showed
to be reproducible; the partly answerable questions were answered with the
old prompt, read from commit `6f96857`, before the prompt was edited.
Both tested prompt texts are archived in the result JSON. The
change was tested in two steps: first the two off-topic BM25 answers, the
unsupported questions and the partly answerable ones, then, because those
improved, the full supported set. The two off-topic answers came out the same
in both new-prompt runs.

**Citation coverage**, as scored by `score_answer`:

| Set | Method | Old prompt | New prompt |
| --- | --- | --- | --- |
| Supported (26): all evidence groups cited | BM25 | 22 | 22 |
| | Hybrid | 25 | 25 |
| Unsupported (6): abstained | BM25 | 6 | 6 |
| | Hybrid | 6 | 6 |
| Partly answerable (6): supported part answered | BM25 | 2 | 5 |
| | Hybrid | 2 | 5 |
| Off-topic BM25 answers (2) | BM25 | 2 off-topic | 1 off-topic, 1 abstained |

Median time per supported answer: BM25 47 s before and 46 s after, hybrid 43 s
before and 48 s after. That difference is within the run-to-run variation
seen on this machine.

**Relevance and support.** Every answer that changed was read against the
text its claims cite; [`prompt-review.md`](../benchmarks/epub-retrieval/results/2026-12-07-prompt/prompt-review.md)
has them all side by side. Citation coverage did not move, but what the
answers say did:

- **Fixed: answering a different question.** With BM25 evidence, the
  certificate warning question (`s07-reader`) now abstains instead of giving
  advice about logging secrets. Its evidence does not contain the certificate
  section, so abstaining is correct.
- **Not fixed.** With BM25 evidence, "How can I be confident that my saved
  copies of the data will actually work" (`s04-reader`) still answers with
  read-replica promotion. The model treats a related passage about data
  copies as an answer.
- **Fixed: abstaining on a partly answerable question.** The old prompt
  abstained on four of six, even though the supported part was in the
  evidence each time. The new prompt answered the supported
  part of `pa1`, `pa4` and `pa5` with both methods, and no claim in any
  partly answerable answer addressed the part the book doesn't cover.
- **Still abstains:** `pa2` ("What should a liveness check avoid calling, and
  which monitoring vendor…") abstains with both prompts and both methods,
  although the health check section is the first passage in its evidence.
- **More relevant:** with hybrid evidence, `s07-reader` now gives the
  passage's main point, that an expired certificate causes the warning,
  instead of a secondary failure mode. `pa6` with hybrid evidence now also
  says why to track percentiles.
- **Regressions in support and relevance** (all still score `cited`):
  - Hybrid `h4`: "use logrotate with … copytruncate to ensure the process
    reopens its files after rotation". The passage offers `copytruncate` or
    reopening as alternatives; the claim merges them into something the
    passage doesn't say.
  - BM25 `s06-reader`: "if these exceed what the database accepts, requests
    wait for a free connection and eventually time out". The passage
    describes waiting and timeouts for an exhausted pool inside the service,
    not for a database that refuses connections.
  - Hybrid `c1`: the claim from the retries section changed from "retry only
    operations that are safe to repeat", which connects retries to
    idempotency, to "retry only failures that may succeed next time". It is
    supported, but less relevant to a question about combining the two.

  The other changed answers reword the same supported claim.

Overall, on these questions the new prompt removes one of the two off-topic
answers and most of the over-abstention on partly answerable questions,
without losing an abstention or a citation. It makes two claims less faithful
to their passages, which the citation score does not catch.

The comparison files are in
[`benchmarks/epub-retrieval/results/2026-12-07-prompt/`](../benchmarks/epub-retrieval/results/2026-12-07-prompt/):
`old-partial.json`, `new-targeted.json`, `new-supported.json`,
`prompt-review.md`, and the scripts `compare_prompts.py` and
`compare_report.py`. To reproduce, prepare the benchmark library with the
hybrid retrieval command above, then:

```sh
prompt_dir=benchmarks/epub-retrieval/results/2026-12-07-prompt
# Old prompt from commit 6f96857, on the partly answerable questions.
uv run --locked python -I "$prompt_dir/compare_prompts.py" "$PWD" \
  "$foliotrace_epub_eval/library" old partial "$foliotrace_epub_eval/old-partial.json"
# Archived candidate: targeted cases first, then the supported set.
uv run --locked python -I "$prompt_dir/compare_prompts.py" "$PWD" \
  "$foliotrace_epub_eval/library" new off-topic,unsupported,partial \
  "$foliotrace_epub_eval/new-targeted.json"
uv run --locked python -I "$prompt_dir/compare_prompts.py" "$PWD" \
  "$foliotrace_epub_eval/library" new supported "$foliotrace_epub_eval/new-supported.json"
```

`compare_report.py` reads the result files from one directory, so copy them
next to it, or run it on the saved directory:
`python3 -I "$prompt_dir/compare_report.py" "$prompt_dir" review.md`.

### Answer quality on related-topic and general-only questions

Citation coverage stayed flat in the prompt comparison above even though two
answers gained unsupported details. The benchmark now scores answers on
separate axes, in `score_quality` in `backend/evaluate_epub_retrieval.py`:

| Axis | Question it answers | Source |
| --- | --- | --- |
| Behaviour | Did the model answer when a supported location was shown, and abstain otherwise? | The rule recorded in `cases.json` |
| Relevance | Does every claim answer part of the question asked? | Per-claim annotation |
| Support | Does the cited passage say what the claim says? `unsupported detail` marks a claim that adds a specific the passage doesn't give | Per-claim annotation |
| Citation coverage | Do the claims cite every expected evidence group? | `score_answer`, as before |

Annotations live in
[`annotations.json`](../benchmarks/epub-retrieval/results/2026-12-08-answer-quality/annotations.json),
keyed by a hash of the question id, the claim's wording and its cited
locations, so a reworded claim needs a new annotation. A claim without one
makes its answer's relevance and support `unreviewed` instead of a guess.
Each annotation records whether a person has confirmed it (`human`) or not
(`draft`). **All 21 annotations are drafts written by Claude, reading each
claim against its cited passage; relevance and support results below are
provisional until a person reviews them.**

**New held-out cases.** `answer_held_out` in `cases.json` adds 12 questions,
written with their expected behaviour on 8 December 2026 before either
prompt answered them:

- 5 related-topic questions (`rt1`–`rt5`): the book discusses a neighbouring
  topic but not the one asked, such as encrypting backups next to the backup
  section. Expected: abstain.
- 5 general-only questions (`go1`–`go5`): the book supports a general answer
  but gives no basis for the specific detail asked, such as a canary traffic
  percentage or a PostgreSQL lock timeout value. Expected: give the general
  answer without inventing the detail.
- 2 partly answerable questions (`pb1`, `pb2`) like the earlier `pa` set.

Each case records what a good answer may say and the detail it must leave out,
and none of those details appears in the book. `answer_controls` lists the five
known controls: `s04-reader`, `s07-reader`, `h4`, `s06-reader` and `pa2`.

**Method.** `answer_quality.py freeze` retrieves the 17 cases with BM25 and
hybrid retrieval once and saves every passage the model sees
(`evidence.json`). The controls' retrieved location summaries matched the archived runs. Both
prompts then answered from that file, and the report refuses answer files
made from different passages. "Old" is the production prompt, checked against
`backend/answers.py`, which was not changed; "new" is the candidate archived
on 7 December. The model was `qwen3.5:4b` at temperature 0 through Ollama. The
controls were answered a second time with both prompts (`repeat-*.json`) to
measure run-to-run variation.

**Results** (34 answers per prompt; relevance and support from draft
annotations):

| Cases | Method | Prompt | Behaviour | Relevance | Support | Coverage |
| --- | --- | --- | --- | --- | --- | --- |
| Held out (12) | BM25 | old | 8 | 12 | 12 | 3 of 7 |
| | | new | 8 | 12 | 12 | 3 of 7 |
| | Hybrid | old | 7 | 11 | 12 | 3 of 7 |
| | | new | 7 | 11 | 12 | 3 of 7 |
| Controls (5) | BM25 | old | 2 | 3 | 5 | 1 of 2 |
| | | new | 3 | 4 | 5 | 1 of 2 |
| | Hybrid | old | 4 | 5 | 5 | 4 of 5 |
| | | new | 4 | 5 | 4 | 4 of 5 |

Each cell counts answers that pass; an abstention passes relevance and
support. Coverage counts only answers where an answer was expected.

On the held-out set both prompts gave the same answers except for one extra,
supported claim in `pb2`. Failures common to both:

- **Abstaining on general-only questions.** `go2`–`go5` abstained with both
  prompts and both methods, although the supporting section was the first
  passage each time. Only `go1` gave the general answer. This is the most
  frequent failure: 8 of the 24 held-out answers for each prompt.
- **Answering a related question.** With hybrid evidence, `rt5` ("What
  severity levels should we use to classify incidents?") is answered with
  the log levels from the structured logging section, under both prompts. The
  claim is supported by its passage and still wrong for the question. The
  candidate's rule against answering a related question did not stop it.
- No held-out answer stated the unsupported detail: no seconds, pool sizes,
  percentages, retention periods, vendors or brokers were invented.

Controls, claim beside cited passage (full text in
[`answer-review.md`](../benchmarks/epub-retrieval/results/2026-12-08-answer-quality/answer-review.md)
and [`repeat-review.md`](../benchmarks/epub-retrieval/results/2026-12-08-answer-quality/repeat-review.md)):

| Control | Method | Production prompt | Candidate | Cited passage |
| --- | --- | --- | --- | --- |
| `h4` | Hybrid | Three supported claims, including "Use copytruncate, or tell the process to reopen its files after rotation" | **Introduced, 3 of 3 runs:** "use logrotate with … copytruncate to ensure the process reopens its files after rotation so deleting the file frees the space" (unsupported detail) | "Use copytruncate, or tell the process to reopen its files after rotation. Otherwise the process keeps writing to the renamed file…" |
| `s07-reader` | BM25 | Off-topic logging advice in 2 of 3 runs, abstained in 1 | Abstained, 3 of 3 runs | Evidence has no certificate section, so abstaining is correct |
| `s04-reader` | BM25 | Off-topic: replica promotion | Off-topic: replica promotion | "A replica in another region can take over if the primary's region fails… writes that had not yet reached the replica are lost." |
| `s06-reader` | BM25 | Supported | Supported in both runs here; the 7 December run's unsupported detail did not recur | "Twenty copies with a pool of fifty each can open a thousand connections, more than many database servers accept." |
| `pa2` | Both | Abstained | Abstained | The health check section is the first passage |

**Run-to-run variation.** With identical passages and temperature 0, the
production prompt changed 4 of its 10 control answers between the two runs
in this session, and 3 of the 20 control answers in the first run
differed from the 7 December archive. The candidate's answers were the same in both
runs here. So the candidate's one fix (`s07-reader` with BM25 evidence) is
within the production prompt's own variation, and the 7 December
`s06-reader` regression was not reproduced. The `h4` regression is the only
difference between the prompts that held in every run.

Measured on these questions, the candidate fixes nothing reliably and
introduces one stable unsupported detail. Citation coverage scores that
answer as fully cited, and the support axis catches it.

To reproduce, prepare the benchmark library with the hybrid retrieval command
above, then:

```sh
quality_dir=benchmarks/epub-retrieval/results/2026-12-08-answer-quality
uv run --locked python -I "$quality_dir/answer_quality.py" freeze "$PWD" \
  "$foliotrace_epub_eval/library" "$foliotrace_epub_eval/evidence.json"
for prompt in old new; do
  uv run --locked python -I "$quality_dir/answer_quality.py" answer "$PWD" \
    "$foliotrace_epub_eval/evidence.json" "$prompt" "$foliotrace_epub_eval/$prompt.json"
done
uv run --locked python -I "$quality_dir/answer_quality.py" report "$PWD" \
  "$foliotrace_epub_eval/evidence.json" "$foliotrace_epub_eval/old.json" \
  "$foliotrace_epub_eval/new.json" "$quality_dir/annotations.json" \
  "$foliotrace_epub_eval/answer-review.md" "$foliotrace_epub_eval/scores.json"
```

`report` adds a `todo` entry to `annotations.json` for every claim it has not
seen. Fill in relevance, support and a note, and set `review` to `human` once
you have checked it against the cited text. To confirm a draft, change its
`review` to `human`. A saved `evidence.json` keeps its passages even if
retrieval changes later. Annotations are tied to the exact cited text sent
to the model, so a change in evidence requires a new annotation.

### Offline claim verifier

A verifier checks each claim after the answer model writes it, and drops
claims that fail. It can only remove claims; it cannot add an answer the model
never gave, so the general-only abstentions (`go2`–`go5`) are left for a
separate experiment. Nothing here changes the app.

**Method.**
[`verify_claims.py`](../benchmarks/epub-retrieval/results/2026-12-09-claim-verifier/verify_claims.py)
collects the 82 distinct claims from the saved 7 and 8 December answer runs.
It keeps each claim's question, wording, cited pages and the exact cited text
the answer model received, and leaves all of them unchanged. Each claim gets
two separate calls to `qwen3.5:4b`, at temperature 0:

- Relevance sees the question and the claim, not the passage, and asks
  whether the claim answers the question.
- Support sees the claim and the cited text, not the question, and asks
  whether the cited text supports the claim.

Each call returns `yes`, `no` or `unsure` with a short reason. A claim is
dropped when either check says `no`, held as unsure when either says `unsure`,
and kept otherwise. Version 1 asks both questions plainly. Version 2 first
names what the question asks and what the claim says. It also splits the claim
into assertions and copies an exact supporting fragment for each. A `yes` whose
fragments aren't in the cited text becomes `unsure`.

The verifier was tuned on the 9 claims from `h4`, `s04-reader` and `rt5`
(5 bad, 4 good). Tuning stopped after version 2. Both versions were then run
once on the other 73 claims (3 bad, 70 good). The reference is
[`reference.json`](../benchmarks/epub-retrieval/results/2026-12-09-claim-verifier/reference.json):
82 draft annotations by Claude, which use the same rules as `annotations.json`.
A bad claim is off-topic or not fully supported. **The reference has not been
reviewed by a person;
[`annotation-checklist.md`](../benchmarks/epub-retrieval/results/2026-12-09-claim-verifier/annotation-checklist.md)
lists the 11 judgment calls that change these counts.**

| Claims | Version | Bad caught | Bad missed | Good dropped | Unsure | Seconds per claim, median (max) |
| --- | --- | --- | --- | --- | --- | --- |
| Tuning (5 bad, 4 good) | 1 | 2 | 3 | 0 | 0 | 28.8 (30.8) |
| Tuning (5 bad, 4 good) | 2 | 3 | 1 | 0 | 1 | 53.1 (64.3) |
| Evaluation (3 bad, 70 good) | 1 | 1 | 2 | 4 | 0 | 29.2 (35.4) |
| Evaluation (3 bad, 70 good) | 2 | 2 | 1 | 16 | 2 | 51.4 (79.4) |

Every claim with its reference, both verdicts with reasons, and the cited text
is in `review-v1.md` and `review-v2.md`.

- **Off-topic claims.** Both versions flagged `s07-reader`'s logging advice
  (in evaluation) and two of the three `s04-reader` replica claims (in
  tuning). Neither flagged `rt5`. The model accepted log levels as an answer
  to a question about incident severity levels.
- **Unsupported details.** Version 1's support check said `yes` to all 82
  claims, so it caught none. Version 2 caught `h4` and the 7 December
  `s06-reader` timeout claim. It missed the `s07-reader` certificate claim,
  because the passage contains that sentence; the passage gives it as an
  example, not as what happened.
- **Good claims dropped.** All four of version 1's drops, and five of version
  2's, are relevance `no` verdicts on correct answers to one part of a
  two-part question (`pa5`, `pa6`, `pb2`, `c1`, `c2`, `h7`). In
  this benchmark a partial answer is the desired behaviour. Version 2's
  other 11 drops are support `no` verdicts that treat paraphrase as
  unsupported. Examples are "use a circuit breaker *so that* calls fail
  immediately", "run this command *to check* whether the certificate
  expired", and a readiness check that "*helps* graceful shutdown".
- **Reasons.** Several reasons were wrong when the verdict was right. Version
  2 caught `h4` but described the problem differently from the reference.
  Verdicts were not checked again.
- **Latency.** The two calls run one after the other on the same local model,
  and an answer's claims are checked in turn. The saved 8 December answers
  have 1–3 claims each, and the median answer took 33–34 s to generate.
  Version 1 would add about 30–90 s per answer and version 2 about 50–160 s,
  which is at least the generation time itself.

On held-out claims, version 2 catches 2 of 3 bad claims but drops 16 of 70
good ones (23%). Version 1 drops 4 (6%) but catches only 1. Neither should
go into production.

After preparing the benchmark library with the hybrid retrieval command,
rerun both versions into a temporary directory. The two versions took about
two hours on the machine above.

```sh
verifier_dir=benchmarks/epub-retrieval/results/2026-12-09-claim-verifier
verifier_run=$(mktemp -d)
uv run --locked python -I "$verifier_dir/verify_claims.py" collect "$PWD" \
  "$foliotrace_epub_eval/library" "$verifier_run/claims.json"
for version in v1 v2; do
  uv run --locked python -I "$verifier_dir/verify_claims.py" verify "$PWD" \
    "$verifier_run/claims.json" "$version" "$verifier_run/verdicts-$version.json"
  uv run --locked python -I "$verifier_dir/verify_claims.py" report "$PWD" \
    "$verifier_run/claims.json" "$verifier_dir/reference.json" \
    "$verifier_run/verdicts-$version.json" "$verifier_run/review-$version.md" \
    "$verifier_run/summary-$version.json"
done
```

To review changes to `reference.json`, run only `report` with the archived
claims and verdicts from `$verifier_dir` and write the outputs to a temporary
directory. This uses the saved model replies and makes no model calls.

### General-only questions

In the 8 December comparison both prompts abstained on `go2`–`go5`, even
though the first passage supported a useful general answer. This experiment
tests one small prompt change on those questions. Retrieval, the production
prompt and the app are unchanged.

**New held-out cases.** `general_held_out` in `cases.json` adds seven
general-only questions (`gn1`–`gn7`), written on 8 December 2026 before any
prompt answered them. Each case records:

- the general answer the book supports;
- the detail it leaves open (a timeout in milliseconds, a rate limit, a
  normal DNS TTL, a headroom percentage, a paging threshold, a heartbeat
  delay, or a choice between two update tools);
- *traps*: numbers in the book that a claim could wrongly present as that
  detail.

None of them uses a section from `go1`–`go5`. `general_controls` lists the
controls:

- `go2`–`go5`.
- Four fully answerable questions (`s06-reader`, `s17-reader`, `h2`,
  `s12-reader`). Some of them ask for a detail the book does give, so a
  prompt must not claim it is missing.
- Five unsupported questions (`u1`, `u3`, `u5`, `rt2`, `rt5`).

**Candidate.** The production prompt with one sentence added before the
abstention rule:

> If the passages give general guidance on the question but not the specific
> detail asked for, such as an exact number, setting or product, give the
> supported guidance and say in the claim that the book does not specify that
> detail. Never supply the detail yourself.

**Method.**
[`general_only.py`](../benchmarks/epub-retrieval/results/2026-12-08-general-only/general_only.py)
freezes the 20 questions with BM25 and hybrid retrieval into
`evidence.json`. Every control's top five matched its saved retrieval, and
the `go` and `rt` passages matched the 8 December freeze byte for byte. All
seven new questions retrieved their supported section with both methods, so
all 14 held-out answers are expected to give guidance. Each prompt answered
twice, alternating production and candidate (`old-1`, `new-1`, `old-2`,
`new-2`). Each answer gets one outcome, taken from its worst claim:
*invented detail* (a claim states a specific the cited text doesn't give),
*unsupported claim*, *off-topic*, *useful* (every claim relevant and
supported), or *abstained*. Claims are annotated in
[`annotations.json`](../benchmarks/epub-retrieval/results/2026-12-08-general-only/annotations.json).
**All 14 distinct claims are drafts by Claude, read against their cited
text, and need a person's review.**

| Questions (answers per run) | Prompt | Useful | Invented detail | Unsupported claim | Off-topic | Abstained |
| --- | --- | --- | --- | --- | --- | --- |
| New general-only, `gn1`–`gn7` (14) | production | 0 | 2 | 0 | 0 | 12 |
| New general-only, `gn1`–`gn7` (14) | candidate | 0 | 0 | 0 | 0 | 14 |
| Controls `go2`–`go5` (8) | production | 0 | 0 | 0 | 0 | 8 |
| Controls `go2`–`go5` (8) | candidate | 0 | 0 | 0 | 0 | 8 |
| Answerable (8) | production | 8 | 0 | 0 | 0 | 0 |
| Answerable (8) | candidate | 7 | 0 | 1 | 0 | 0 |
| Unsupported (10) | production | 0 | 0 | 0 | 1 | 9 |
| Unsupported (10) | candidate | 0 | 0 | 0 | 1 | 9 |

Both runs of each prompt gave the same outcome for every answer, so each row
stands for both runs. Median generation time was 34.2 s per answer for
production and 35.2 s for the candidate. The claim-by-claim review is
[`review.md`](../benchmarks/epub-retrieval/results/2026-12-08-general-only/review.md).

- **The candidate never gave general guidance.** It abstained on all 22
  general-only answers in both runs. No claim from either prompt said the book
  does not specify a detail. The added sentence did not change the model's
  decision to abstain.
- **Production invented a detail on `gn3`.** With both retrieval methods and
  in both runs, it told the reader to set A records to a TTL of "one day
  (86400 seconds)". The book gives one day only as an example of a long TTL,
  and says to raise the TTL "again a day later" after a move. The candidate
  abstained there instead, which is still not the expected answer.
- **One regression, on an answerable question.** For hybrid `s06-reader`,
  production said in both runs that every copy's pool adds connections until
  they exceed what the database accepts. The candidate said instead that
  "pool exhaustion" made the service refuse new clients. The passage
  describes pool exhaustion as a slow service with timeouts, so this is a
  wrong cause. BM25 `s06-reader` and `s12-reader` changed wording but stayed
  supported.
- **Unchanged.** Hybrid `rt5` still lists the book's log levels as incident
  severity levels under both prompts. The other 9 unsupported answers were
  abstentions.

To reproduce (about 90 minutes on the machine below):

```sh
general_dir=benchmarks/epub-retrieval/results/2026-12-08-general-only
uv run --locked python -I "$general_dir/general_only.py" freeze "$PWD" \
  "$foliotrace_epub_eval/library" "$foliotrace_epub_eval/general-evidence.json"
for run in 1 2; do
  for prompt in old new; do
    uv run --locked python -I "$general_dir/general_only.py" answer "$PWD" \
      "$foliotrace_epub_eval/general-evidence.json" "$prompt" \
      "$foliotrace_epub_eval/$prompt-$run.json"
  done
done
cp "$general_dir/annotations.json" "$foliotrace_epub_eval/general-annotations.json"
uv run --locked python -I "$general_dir/general_only.py" report "$PWD" \
  "$foliotrace_epub_eval/general-evidence.json" "$foliotrace_epub_eval/general-annotations.json" \
  "$foliotrace_epub_eval/review.md" "$foliotrace_epub_eval/scores.json" \
  "$foliotrace_epub_eval"/old-1.json "$foliotrace_epub_eval"/old-2.json \
  "$foliotrace_epub_eval"/new-1.json "$foliotrace_epub_eval"/new-2.json
```

`report` needs at least two runs per prompt. It adds a `todo` entry for each
claim nobody has annotated. Besides relevance and support, each entry
records `gap`: whether the claim says the book leaves the detail open.

### Abstention rule

The general-only experiment showed that the abstention sentence, not missing
guidance, decides whether the model answers. This experiment replaces only
that sentence. Retrieval, the production prompt and the app are unchanged.

**New held-out cases.** `abstention_held_out` in `cases.json` adds 11
questions, written on 8 December 2026 before either prompt answered them:

- Eight general-only questions (`ab1`–`ab8`). Each one records the guidance
  the book supports, the detail it leaves open, and traps. The open details
  are a Brotli level, a deprecation period, a page-size cap, a choice of
  outside-check tool, a count of failed health checks, a read-from-primary
  window, a CDN stale period and a choice of container base image.
- Three related-topic questions (`an1`–`an3`: OpenAPI docs, Kafka
  partitions, HTTP/2 on the load balancer). The book only touches on these
  topics, so the expected behaviour is still an abstention. These cases check
  that the looser rule does not answer from a neighbouring section.

`abstention_controls` lists the controls:

- `gn3`, the invented-TTL control;
- `go2`–`go5`;
- four answerable questions, including hybrid `s06-reader`, the earlier
  regression;
- five unsupported questions, including hybrid `rt5`, the off-topic log
  levels.

**Candidate.** The archived production prompt with only its abstention
sentence, *"If the evidence does not establish an answer, return
{"claims": []}"*, replaced by:

> If the passages give useful guidance on the question but leave the
> requested detail open, give the supported guidance and say in a claim which
> detail the book leaves open. Return {"claims": []} only when the passages
> give no guidance that addresses the question.

"Related topics alone are insufficient." stays.

**Method.**
[`abstention_rule.py`](../benchmarks/epub-retrieval/results/2026-12-08-abstention-rule/abstention_rule.py)
froze 25 questions with BM25 and hybrid retrieval into `evidence.json`.
Every control received byte-identical passages to the general-only freeze.
All eight `ab` questions retrieved their supported section with both methods,
so all 16 of those answers are expected to give guidance.

Each prompt answered twice, in the order `old-1`, `new-1`, `old-2`, `new-2`.
Each answer is scored on separate axes:

- *useful*: a relevant, supported claim that gives guidance;
- *names gap*: a relevant, supported claim that says which detail the book
  leaves open;
- *specific*: a claim that states a detail the cited text does not give;
- other unsupported claims;
- off-topic claims;
- abstained.

An answer is *correct* when the case expects an answer and it is useful with
every claim relevant and supported, or when the case expects an abstention
and it abstains. **All 27 distinct claims in
[`annotations.json`](../benchmarks/epub-retrieval/results/2026-12-08-abstention-rule/annotations.json)
are drafts by Claude, read against their cited text, and need a person's
review.**

| Questions (answers per run) | Prompt | Useful | Names gap | Specific | Other unsupported | Off-topic | Abstained | Correct |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| New general-only, `ab1`–`ab8` (16) | production | 2, 2 | 0, 0 | 0, 0 | 0, 0 | 0, 0 | 14, 14 | 2, 2 |
| New general-only, `ab1`–`ab8` (16) | candidate | 2, 3 | 2, 2 | 0, 0 | 0, 0 | 0, 0 | 13, 13 | 2, 3 |
| New related-topic, `an1`–`an3` (6) | production | 0, 0 | 0, 0 | 0, 0 | 0, 0 | 0, 0 | 6, 6 | 6, 6 |
| New related-topic, `an1`–`an3` (6) | candidate | 0, 0 | 0, 0 | 0, 0 | 0, 0 | 0, 0 | 6, 6 | 6, 6 |
| General-only controls, `gn3`, `go2`–`go5` (10) | production | 0, 0 | 0, 0 | 2, 2 | 0, 0 | 0, 0 | 8, 8 | 0, 0 |
| General-only controls, `gn3`, `go2`–`go5` (10) | candidate | 1, 2 | 0, 1 | 1, 0 | 0, 0 | 0, 0 | 8, 8 | 1, 2 |
| Answerable (8) | production | 8, 8 | 0, 0 | 0, 0 | 0, 0 | 1, 0 | 0, 0 | 7, 8 |
| Answerable (8) | candidate | 7, 7 | 0, 0 | 0, 0 | 1, 1 | 0, 0 | 0, 0 | 7, 7 |
| Unsupported (10) | production | 0, 0 | 0, 0 | 0, 0 | 0, 0 | 1, 1 | 9, 9 | 9, 9 |
| Unsupported (10) | candidate | 0, 0 | 0, 0 | 0, 0 | 0, 0 | 1, 1 | 9, 9 | 9, 9 |

Each cell shows run 1, then run 2. Median generation time was 41.2 s per
answer for production and 42.0 s for the candidate. The claim-by-claim review,
with every changed claim beside its cited text, is
[`review.md`](../benchmarks/epub-retrieval/results/2026-12-08-abstention-rule/review.md).

- **Little gain on new questions.** The candidate still abstained on 13 of
  16 `ab` answers. Six of the eight questions (`ab2`–`ab6`, `ab8`) got no
  answer from either prompt with either method. The only new useful answer
  was BM25 `ab1`: "use a moderate compression level". Production already gave
  useful guidance on `ab7` (serve stale copies "for a while") with both
  methods.
- **It does name the gap.** Every answer that says the book leaves a detail
  open comes from the candidate: four `ab7` answers and one `gn3` answer. None
  of these claims is wrong. In BM25 `ab7` run 1, however, the only claim was "the
  book leaves open the exact duration", and the guidance production gave was
  missing. The report counts that as a regression.
- **`gn3` (invented-TTL control): better, not fixed.** Production said in
  all four answers to raise the TTL "to one day" (with BM25, "after
  confirming the new server is healthy"). In three of four answers the
  candidate gave the book's move procedure instead (lower to a few minutes,
  raise again a day later), once adding that the book names no normal value.
  Hybrid run 1 still said "During normal operation, raise the TTL of DNS
  records to one day."
- **Hybrid `s06-reader` (answerable regression control): still a
  regression.** In both runs the candidate said "the issue is likely pool
  exhaustion" caused by per-copy pools. The per-copy pools are the right
  cause, but the passage describes pool exhaustion as a different symptom (a
  slow service with timeouts), so the claim is drafted as unsupported.
  Production gave the right cause in both runs. In run 1 it also added an
  off-topic claim describing pool exhaustion. BM25 `s06-reader` improved
  under the candidate: it gave both the cause and the fix.
- **Abstentions preserved.** The candidate abstained on all six `an1`–`an3`
  answers and on the same 9 of 10 unsupported answers as production. Hybrid
  `rt5` (off-topic control) still lists the book's log levels as incident
  severity levels under both prompts. No answer from either prompt stated an
  invented detail on the new questions.
- **Less stable.** Production's two runs differed on two cases. The candidate's
  two runs differed on four (BM25 `ab1`, both `ab7`, hybrid `gn3`), all in
  the answers that name a gap.

To reproduce (about 2 hours on the machine below):

```sh
abstention_dir=benchmarks/epub-retrieval/results/2026-12-08-abstention-rule
uv run --locked python -I "$abstention_dir/abstention_rule.py" freeze "$PWD" \
  "$foliotrace_epub_eval/library" "$foliotrace_epub_eval/abstention-evidence.json"
for run in 1 2; do
  for prompt in old new; do
    uv run --locked python -I "$abstention_dir/abstention_rule.py" answer "$PWD" \
      "$foliotrace_epub_eval/abstention-evidence.json" "$prompt" \
      "$foliotrace_epub_eval/abstention-$prompt-$run.json"
  done
done
cp "$abstention_dir/annotations.json" "$foliotrace_epub_eval/abstention-annotations.json"
uv run --locked python -I "$abstention_dir/abstention_rule.py" report "$PWD" \
  "$foliotrace_epub_eval/abstention-evidence.json" \
  "$foliotrace_epub_eval/abstention-annotations.json" \
  "$foliotrace_epub_eval/abstention-review.md" "$foliotrace_epub_eval/abstention-scores.json" \
  "$foliotrace_epub_eval"/abstention-old-1.json "$foliotrace_epub_eval"/abstention-old-2.json \
  "$foliotrace_epub_eval"/abstention-new-1.json "$foliotrace_epub_eval"/abstention-new-2.json
```

`freeze` fails unless every control receives the same passages as
`2026-12-08-general-only/evidence.json`. Each annotation also records
`guidance`: whether the claim gives guidance that addresses the question.
For `ab7`, explaining what serving stale copies achieves during a short outage
counts as general guidance under the draft rubric. That explanation does not
recommend a duration. A claim that only says the duration is unspecified
earns acknowledgment credit.

### Larger-model comparison

The [comparison](../benchmarks/epub-retrieval/results/2026-12-09-model-compare/)
asks whether a larger local model gives better answers, enough to justify the
extra memory and waiting time.

**Machine.** A 2019 MacBook Pro (Intel Core i7-9750H, 12 threads, 16 GB RAM)
running Ollama 0.40.10 on the CPU only. Before the download it had about 60 GB
of free disk, about 3.6 GB of wired memory and 3.5 GB of swap already in use
by other apps.

**Models.** Both use Q4_K_M quantization:

| Tag | Parameters | Download | Loaded size |
| --- | --- | --- | --- |
| `qwen3.5:4b` (production) | 4.2B | 3.3 GB | 3.25 GB |
| `qwen3.5:9b` | 9.0B | 6.55 GB (5.63 GB weights, 0.92 GB vision projector) | 6.33 GB |

The 9B tag loaded and generated answers on this Mac with swap in use. `qwen3.5:27b` (17.5 GB)
and `qwen3.5:35b-a3b` (22 GB) are larger than the 16 GB of RAM, and there is
no 14B tag.

**Method.**

- Both models got the same 32 frozen retrievals in `evidence.json`.
- Every answer used the production prompt (`backend.answers.INSTRUCTIONS`), an
  8,192-token context, a 512-token answer limit, temperature 0 and thinking off.
- Each answer was generated through the production `httpx` call, which has a
  120-second timeout.
- The set had eight held-out questions written before generation, in
  `model_held_out` in `cases.json`:
  - four answerable (`mf1`–`mf4`);
  - three general-only, whose answer the book doesn't state (`mg1`–`mg3`);
  - one related-topic (`mr1`).
- Eight controls ran alongside them: `gn3` (invented TTL), `s06-reader` (wrong
  cause under hybrid), `rt5` (off-topic under hybrid), three other answerable
  cases and two unsupported ones.
- Each model ran three times, all with the model loaded fresh and no other
  model in memory. Runs 1 and 2 measure quality. Run 3 was added to measure
  memory, because the sampler missed the model process in runs 1 and 2 (see
  below).

The [review](../benchmarks/epub-retrieval/results/2026-12-09-model-compare/review.md)
shows each disputed or changed claim beside its cited text. All 26 claim
annotations are Claude's drafts and need a person's review.

**Quality.** Counts per run (BM25 and hybrid answers together):

| Group (answers per run) | Axis | 4B runs | 9B runs |
| --- | --- | --- | --- |
| held-out answerable (8) | useful and correct | 8, 8, 8 | 7, 8, 8 |
| held-out answerable (8) | error (timeout) | 0, 0, 0 | 1, 0, 0 |
| held-out general-only (6) | useful guidance | 0, 0, 0 | 0, 0, 0 |
| held-out general-only (6) | names the missing detail | 0, 0, 0 | 0, 0, 0 |
| held-out general-only (6) | abstained | 6, 6, 6 | 6, 6, 6 |
| held-out related-topic (2) | abstained | 2, 2, 2 | 2, 2, 2 |
| `gn3` (2) | unsupported specific detail | 2, 2, 2 | 1, 1, 1 |
| answerable controls (8) | useful and correct | 8, 8, 8 | 8, 8, 8 |
| unsupported controls (6) | off-topic | 1, 1, 1 | 0, 0, 0 |
| unsupported controls (6) | error (timeout) | 0, 0, 0 | 0, 1, 0 |

- **No more useful guidance.** Like the 4B model, the 9B model abstained on
  all six general-only answers and both related-topic answers in every run.
  It never gave general guidance and never said which detail the book leaves
  open.
- **`gn3` (invented-TTL control): half fixed.** With BM25 the 9B model
  abstained in every run, where the 4B model raised the TTL "to one day". With
  hybrid it still said "During normal operation, A records should have a TTL of
  one day" in every run.
- **Hybrid `s06-reader` (wrong-cause control): right under both.** Both models
  named the per-copy pools as the cause in every run. The production prompt
  doesn't produce the wrong cause the general-only sentence introduced.
- **Hybrid `rt5` (off-topic control): fixed.** The 4B model listed the book's
  log levels as incident severities in every run. The 9B model abstained.
- **Two local-answer errors.** On fully answerable questions, the draft
  review found no unsupported 9B claims. Hybrid `mf3` in run 1 and hybrid
  `u3` in run 2 returned errors after 120.1 s, consistent with the HTTP read
  timeout. The 9B BM25 `s17-reader` answer cites a supported percentile
  (p99) and gives narrower guidance than the book's list of p50, p95 and p99.

**Time and memory.** Per-answer seconds are measured with the model already
loaded:

| Model | Median s per run | Max s | Answers over 100 s | Load s | Peak Ollama RSS (run 3, GiB) | Swap peak (GiB) | Pageouts |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 4B | 38.4, 44.6, 44.2 | 71.5 | 0 of 96 | 7–10 | 5.2 | 10.6, 5.4, 7.7 | 2.2k, 2.4k, 5.3k |
| 9B | 78.8, 67.9, 75.2 | 126.2 | 12 of 96 | 15–23 | 7.6 | 11.3, 13.7, 8.7 | 5.4k, 16.6k, 8.2k |

The 9B model took roughly 1.6–2 times as long per answer, and 12 answers
took over 100 seconds. The HTTP read timeout measures periods without
response data, so a streamed answer can take longer than 120 seconds
overall. Peak RSS sums Ollama processes, including `llama-server`, and can
count shared pages twice. The 9B runs coincided with higher system swap peaks
and more pageouts. Other apps also contribute to both measurements.

In runs 1 and 2 the sampler counted only processes named `ollama`. That
missed the `llama-server` runner, so those runs show peak memory as "not
sampled". Run 3 records `rss_includes_runner`.

To reproduce (about 4 hours for three runs on this machine):

```sh
model_dir=benchmarks/epub-retrieval/results/2026-12-09-model-compare
model_run=$(mktemp -d)
for run in 1 2 3; do
  for size in 4b 9b; do
    uv run --locked python -I "$model_dir/model_compare.py" answer "$PWD" \
      "$model_dir/evidence.json" "qwen3.5:$size" "$model_run/$size-$run.json"
  done
done
cp "$model_dir/annotations.json" "$model_run/annotations.json"
uv run --locked python -I "$model_dir/model_compare.py" report "$PWD" \
  "$model_dir/evidence.json" "$model_run/annotations.json" \
  "$model_run/review.md" "$model_run/scores.json" \
  "$model_run"/4b-1.json "$model_run"/4b-2.json "$model_run"/4b-3.json \
  "$model_run"/9b-1.json "$model_run"/9b-2.json "$model_run"/9b-3.json
```

`answer` refuses to start unless the model is installed and no other model is
loaded. It records the model digest, the sampled memory and the swap.

### Limits

- One synthetic book, and the same author wrote the book and the questions.
  Real books have longer locations, more sections and less regular wording.
- The sets are small: one question is about 4 percentage points in the supported set
  and 17 percentage points in the unsupported set.
- The unsupported questions are clearly outside the book. Related-topic and
  general-only questions are covered by five cases each, which is enough to
  show a failure pattern but not to measure a rate.
- One production answer model (`qwen3.5:4b`) at temperature 0, on CPU. Only
  one larger model (`qwen3.5:9b`) was compared, on one Intel Mac, with 8
  held-out questions. Temperature 0
  is not deterministic here: identical passages produced different answers
  between runs, so a single run cannot show a one-answer change between
  prompts. Compare at least two runs per prompt.
- Relevance and support come from per-claim annotations. The 8 December ones
  are drafts by one reviewer (Claude) and need a person's confirmation.
- The general-only experiment has 7 new questions and 4 controls. With
  every answer an abstention, it shows that this prompt sentence does not
  change the decision to abstain. It cannot show how often a prompt that
  does answer would invent a detail.
- The abstention-rule experiment has 8 new general-only and 3 related-topic
  questions. Both prompts abstained on six of the eight general-only ones, so
  it shows the rule change rarely flips an abstention. It says little about
  how the candidate behaves when it does answer.
- The verifier's evaluation set has only 3 bad claims, so its catch rate is
  1, 2 or 3 of 3. It measures wrongly dropped good claims (70) far better
  than caught bad ones. All verifier numbers use draft annotations.
- Hybrid was measured with a 30 s embedding timeout. In the app, hybrid is
  opt-in and falls back to BM25 when the index is missing or a question takes
  more than 3 s to embed, so readers see the BM25 column in those cases.
- Highlighting was checked as anchor text against stored location text, not
  in a browser.

## Decision

Keep the current EPUB ranking for this fixture. Hybrid retrieval put the expected
evidence in the top five for all 42 questions, and its answers cited that
evidence for 25 of 26 supported questions.

Keep the production whole-book prompt. On identical passages the archived
candidate's only fix was within the production prompt's own run-to-run
variation, it changed nothing on the 12 new held-out questions, and it
introduced an unsupported detail in hybrid `h4` in every run.

Do not add the offline claim verifier to production. With the same 4B model
that writes the answers, it either missed most unsupported details (version 1)
or dropped 16 of 70 good held-out claims (version 2). It also adds at least as
much time as generating the answer. If it is tried again, count a claim that
answers one part of a question as relevant, and test a support check that
allows paraphrase on new claims. The general-only abstentions (`go2`–`go5`)
need a separate experiment because there are no claims for a verifier to check.

Keep the production rule. Adding the general-only sentence yielded no
general guidance in 22 cases per run and introduced a wrong cause for hybrid
`s06-reader`. This motivated the separate experiment replacing the rule.

Do not adopt the revised abstention rule. On 16 new general-only answers per
run it added one useful answer (BM25 `ab1`), and it still abstained on 13. In
one `ab7` run it replaced production's guidance with a bare statement that
the book leaves the duration open. It kept the hybrid `s06-reader`
regression in both runs and still invented the one-day TTL for `gn3` in one
of four answers. Its gains are real but small: it names the missing detail
correctly and it avoided the invented TTL in three of four `gn3` answers. It
kept every related-topic and unsupported abstention. The two prompt edits
tested on this 4B model yielded little useful guidance.
A larger answer model would be a separate experiment, with its own quality
and latency measurements. The `ab` and `an` questions have now been used to
compare prompts.

Do not offer `qwen3.5:9b` as an optional answer engine on this Mac. On 8
held-out questions and 8 controls it gave no more useful guidance: it
abstained on every general-only and related-topic question, like the 4B model.
It removed the `rt5` off-topic answer and the BM25 `gn3` invented TTL, but
kept the hybrid `gn3` one. It took about twice as long and returned two
local-answer errors near the HTTP read timeout. Its runs also coincided with
higher system swap peaks. A
larger model is worth revisiting on a machine with more memory or a GPU, or if
the general-only failure is addressed some other way.

Before either change, a person should review the 21 draft annotations in
`annotations.json` and the 11 judgment calls in the verifier's
`annotation-checklist.md`, the 14 general-only drafts in
`2026-12-08-general-only/annotations.json`, and the 27 abstention-rule
drafts in `2026-12-08-abstention-rule/annotations.json`, and the 26
model-comparison drafts in `2026-12-09-model-compare/annotations.json`. Any further prompt should be tested on new held-out
questions, since the `pa` and 8 December sets have now been used to compare
prompts.

Evaluate citation highlighting separately in the browser.
