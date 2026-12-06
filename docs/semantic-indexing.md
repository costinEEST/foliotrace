# Semantic indexing and hybrid answers (experimental)

Foliotrace can embed every search passage of a book with a local Ollama
embedding model, in the background, while you keep reading. A finished index
can then be used for whole-book answers, with a hybrid of BM25 and semantic
search. Both are opt-in. **Find in book**, **This page** questions and
answers taken from the PDF's metadata always use the original methods.

The [retrieval evaluation](retrieval-evaluation.md) explains the tradeoff: on
the benchmark book, a hybrid of BM25 and `qwen3-embedding:0.6b` found more
reader-worded answers, but building the vectors took 53 minutes on a CPU-only
Intel Mac, and each question waits for its own embedding.

## Turn it on and build an index

```sh
# Once: download the embedding model (639 MB).
ollama pull qwen3-embedding:0.6b
```

1. Start Foliotrace as usual. Use `FOLIOTRACE_EMBEDDING_MODEL` to pick another
   installed embedding model.
2. Open **Settings** and select **Build semantic indexes with Ollama**. The
   setting is stored in the library database and is off by default.
3. Open the library, select the book and choose **Build semantic index**.
4. The progress bar under the book shows indexed passages out of the book's
   total. Choose **Pause indexing** or **Resume indexing** at any time.

| State | Shown as | Button |
| --- | --- | --- |
| `queued` | Waiting for another book, or waiting until the setting is on | Pause indexing |
| `running` | Indexing · 120 / 1,144 passages | Pause indexing |
| `paused` | Pausing after this batch, then Paused | Resume indexing |
| `failed` | Stopped, with the reason and the command that fixes it | Resume indexing |
| `complete` | Ready, or Built with another model | Check semantic index |

## How a build behaves

- **One job at a time.** A single worker thread embeds one book. Other builds
  wait in the queue, in the order they were requested. A book never has more
  than one job: building a queued or running book again changes nothing.
- **Batches.** The worker sends 8 passages per Ollama request. Each batch is
  saved in one SQLite transaction with the job's progress, so the saved
  vectors always match the progress shown.
- **Restart and resume.** If FastAPI stops during a batch, that batch is lost.
  On the next start, jobs that were running are queued again. When indexing
  is on, they continue after the last saved batch.
- **Pause.** Pausing takes effect when the batch in flight ends. That batch is
  kept.
- **Answers first.** While an Ollama answer is being written, the worker
  starts no new batch. A batch already in flight still finishes.
- **Turning the setting off** queues the running job again after its current
  batch. It continues when the setting is turned back on.
- **Cache identity.** A job records a fingerprint of the book's passages, the
  model tag, the installed model's digest and the passage text format. It is
  the same fingerprint the retrieval evaluator uses. When a build starts or
  resumes and the fingerprint differs, the saved vectors are deleted and the
  build starts from the first passage. A model change detected during an
  embedding request discards that batch and asks you to resume. Re-importing
  a book with changed passage text invalidates its vectors immediately.
  Active builds are queued again. Other builds wait for **Resume indexing**.
  A finished book's model is checked when you choose **Check semantic index**.
- **Ollama problems.** If Ollama is not running, the job fails with "Ollama is
  not running at http://127.0.0.1:11434. Open the Ollama app or run: ollama
  serve." A missing model gives "Run: ollama pull qwen3-embedding:0.6b". The
  saved batches are kept, so **Resume indexing** continues where it stopped.
- **Deleting a book** removes its job and vectors in the same transaction as
  the rest of the book. The worker saves a batch only while the job row it
  started from still exists. A batch that finishes after the deletion is
  discarded, even if the same PDF has been imported and queued again.

## Hybrid answers

Select **Use hybrid search for answers** in **Settings**. It is separate from
**Build semantic indexes with Ollama**, so you can build an index first and
use it later. It is stored in the library database and is off by default.

For a whole-book question, Foliotrace:

1. Answers questions about the title, author or other PDF metadata directly,
   as before, without embedding anything.
2. Checks that the book has a finished index for the configured model, whose
   fingerprint matches the book's current passages and the installed model's
   digest.
3. Embeds the question with the same model and query template the evaluator
   uses (`Instruct: Given a question about a book, retrieve the passages that
   answer it`), with a 3-second limit. Set
   `FOLIOTRACE_QUERY_EMBED_TIMEOUT` to change it. The request keeps the model
   loaded for 15 minutes.
4. Ranks every passage by cosine similarity, ranks the book's pages by BM25,
   and merges the two page rankings with reciprocal rank fusion (k = 60), the
   evaluator's method. Ties go to the earlier page.
5. Returns up to five pages. Each page keeps the passage that ranked it
   highest, with that passage's anchors, so citations highlight the same text
   they would with BM25. BM25 wins a tie between the two passages.

Overview questions ("what is this book about?") keep their BM25 retrieval.
A question with no searchable terms still returns no evidence, so the app
abstains instead of guessing.

### Fallback to BM25

The question uses BM25 instead, and the answer panel shows "Used keyword
search." with the reason, when:

| Reason | Message |
| --- | --- |
| `no_index` | This book has no semantic index yet. |
| `incomplete` | This book's semantic index isn't finished. |
| `stale` | This book's semantic index is out of date. Check it under the book in the library. |
| `other_model` | This book's semantic index was built with another model. |
| `indexing` | Ollama is busy building a semantic index. |
| `offline` | Ollama isn't running. |
| `missing_model` | The embedding model isn't installed in Ollama. |
| `timeout` | Embedding the question took too long. |
| `error` | Ollama couldn't embed the question. |

While this server is building any book's index, questions fall back at once
instead of queueing behind a batch. Before that rule, 8 of 10 questions asked
during a build waited the full 3 seconds and then fell back. Another program
using the same Ollama server can still make a question wait up to the limit.

A long answer from `qwen3.5:4b` can push the embedding model out of memory.
On the test Mac, which was using 17 GB of swap, the first query embedding
after a two-minute answer took 1.8–2.9 s instead of 0.3 s, so 4 of 5
follow-up questions fell back on timeout. When hybrid search is on and no
index is being built, Foliotrace now embeds a throwaway query in the
background as soon as an Ollama answer ends, with a 60-second limit, so the
model is back in memory by the time the reader asks again. A question asked
within a few seconds of the previous answer can still fall back.

### Cancellation

**Stop searching** is shown while the question is being embedded. Stopping,
or closing the page, closes the `/ask` request. The server cancels the
embedding request and answers with status 499.

### One set of evidence per question

`/ask` returns the passages with a `retrieval` object and an `evidence_token`
(HMAC-SHA256 over the book, question and passages, with a key made when the
server starts). The app sends them back as `evidence` with `/answer`. The
server checks the token and answers from exactly those passages, so Chrome's
on-device model, Ollama and every retry use the same passages and citation
IDs, even if the index or Ollama changes in between. Changes to the signed
evidence or a server restart invalidate the token. The next attempt returns
status 409 and asks the reader to submit the question again.

## API

| Method and path | Purpose |
| --- | --- |
| `GET /api/semantic-index` | Both settings (`enabled`, `hybrid`), the configured model and every book's job. |
| `PUT /api/semantic-index` | `{"enabled": true}`, `{"hybrid": true}`, or both. |
| `POST /api/books/{id}/semantic-index` | Queue a build, or resume a paused, failed or finished one. Status 409 while the setting is off. |
| `POST /api/books/{id}/semantic-index/pause` | Pause after the current batch. |

Each job reports `status`, `indexed`, `total`, `model`, `error` and
`working`. `working` is true while the worker handles the job, including
preparing passages, waiting for an answer, and finishing a batch after a pause.

## Measurements

Measured on the 16 GB Intel MacBook Pro (i7-9750H) with Ollama 0.40 on CPU,
`qwen3-embedding:0.6b` and `qwen3.5:4b`, using a scratch library and a
292-page book (*The Art of Writing Made Simple*, 1,144 passages).

| What | Result |
| --- | --- |
| PDF import | 16 s |
| Index build, wall clock | 29 min, including one restart, one pause and three answers it waited for |
| Throughput while running | about 0.65–0.7 passages/s (8 passages per batch, roughly 12 s a batch) |
| Stored vectors | 1,144 × 1,024 float32 values, 4.7 MB in `library.sqlite3` |
| Restart mid-build | 152 passages saved before the stop. It resumed at 152 and the next batch saved 152–159, with no gaps or repeats. |
| Pause | Settled 2–4 s after the click. The batch in flight was saved. |
| Missing model (real Ollama) | Failed with the `ollama pull` command, and kept 176 saved passages |
| Deleting the book mid-batch | Job, vectors, book rows and PDF removed. Nothing reappeared after the batch in flight ended. |

Requests to FastAPI while indexing, 20 rounds each (median / max ms):

| Request | Idle | Indexing |
| --- | ---: | ---: |
| BM25 search (`/ask`) | 10.4 / 67.6 | 11.9 / 14.4 |
| Find in book | 6.7 / 8.1 | 7.5 / 11.3 |
| PDF range read, 256 KB | 6.4 / 9.7 | 7.2 / 10.1 |
| Book list | 2.9 / 3.1 | 3.7 / 4.5 |

pdf.js page work (operator list and text for 30 pages, in Node; median /
90th percentile / max ms): 258 / 315 / 516 idle, 254 / 485 / 706 during
indexing. The typical page is unchanged, and the slowest pages take up to
about 1.5× longer.

Streamed Ollama answers with `qwen3.5:4b` loaded (first token / total):

| Question | Idle | Indexing |
| --- | ---: | ---: |
| How should a beginner plan an essay? | 65.6 / 66.5 s | 65.7 / 66.7 s |
| What does the author say about using adjectives? | 56.0 / 66.4 s | 55.6 / 66.8 s |

During each answer the build stopped advancing, then continued afterwards.
The in-app browser reported the page as hidden, so rendered frame times in the
browser were not measured.

### Hybrid answers

Same Mac and models. The benchmark book is *Effective Python* (670 pages); the
other books are *The Art of Writing Made Simple* (292 pages) and the STM32U5
Nucleo-144 user manual UM2861 (52 pages, 271 passages, indexed in about
7 minutes).

**Retrieval benchmark.** The 78 queries from the
[retrieval evaluation](retrieval-evaluation.md), run through the app's own
path (`HybridRetriever` with the real query embedder and 3-second limit).
In an independent rerun through `/ask` with real Ollama, the app and
evaluator fusion returned the same ordered top five for all 78 queries
when they used the same query vectors. None fell back. Compared with the
saved evaluator run, 63 of 78 ordered lists were identical, and all four
sets reproduced the top-five hit counts below. The MRR figures are from
the saved evaluator run.

| Set | BM25 found in top 5 (MRR) | Hybrid found in top 5 (MRR) |
| --- | --- | --- |
| Book wording, 28 | 28 (0.899) | 28 (0.982) |
| Reader wording, 28 | 16 (0.460) | 26 (0.669) |
| Held-out reader wording, 16 | 7 (0.308) | 13 (0.611) |
| Exact-term checks, 6 | 6 (0.625) | 6 (0.750) |

Hybrid found 16 answers BM25 missed (reader items 17, 26, 36, 38, 39, 84,
100, 104, 106, 115; held-out 14, 29, 61, 113, 118, 124) and lost none. It
still misses reader items 40 and 58 and held-out item 8, which embeddings
alone find, and held-out items 5 and 81, which no method finds.

**Warm `/ask` latency** over HTTP, 20 questions each, no index building
(median / 95th percentile / max ms):

| Book | BM25 | Hybrid |
| --- | ---: | ---: |
| Effective Python | 16 / 38 / 48 | 955 / 1,060 / 1,119 |
| Art of Writing | 12 / 20 / 101 | 881 / 945 / 955 |
| STM32 manual | 12 / 16 / 67 | 854 / 888 / 933 |

None of these 60 hybrid questions fell back. In process, without HTTP,
hybrid retrieval took a median of 610 ms (BM25: 7 ms). Most of that is the
query embedding; scoring the book's 2,321 vectors in pure Python is the rest.

**Long stalls.** Two situations made questions wait the full 3 seconds and
then fall back. Both now fall back or recover without waiting:

- While an index was building (in another server on the same Ollama), 8 of 10
  questions waited 3 s. A server that is building an index now falls back at
  once with `indexing`.
- After a 1–2 minute answer from `qwen3.5:4b`, 4 of 5 follow-up questions
  timed out, because the embedding model had been paged out. With the
  warm-up after each answer, 6 of 6 follow-ups asked 10 s after the previous
  answer took 240–652 ms, with no fallbacks.

**Real answers** from `qwen3.5:4b`, BM25 evidence compared with hybrid
evidence. Every claim was checked against the passage it cites.

| Book and question | BM25 | Hybrid |
| --- | --- | --- |
| EP: pre-fill some parameters of a function | Abstained (wrong pages) | `functools.partial` pinning `base=math.e`, p. 199. Supported. |
| EP: money amounts give wrong cents | Abstained | IEEE 754 error, p. 550; use `Decimal`, p. 551. Supported. |
| EP: sanity checks that crash | Abstained | Use `assert` to verify assumptions, p. 435. Supported. |
| EP: what does `bisect_left` return | Correct, pp. 529–530 | Same answer, p. 529 |
| EP: Kubernetes ingress (not in the book) | Abstained | Abstained |
| Art of Writing: plan an essay | Abstained | Abstained |
| Art of Writing: using adjectives | Sparing but not a blanket rule, p. 106. Supported. | "Use adjectives with economy", p. 111. Supported, but a quoted rule list, a thinner answer. |
| Art of Writing: letters less stiff | Abstained | Abstained |
| Art of Writing: boiling point (not in the book) | Abstained | Abstained |
| STM32: jumper for ST-LINK USB power | Cites 5V_STLK and 5V_CHGR [9-10], pp. 17 and 21; never gives the 5V_STLK setting | JP6 on [1-2], p. 18. Supported, and the correct answer. |
| STM32: measure current consumption | JP5 with an ammeter, p. 25. Supported. A second claim says "pin 2 of JP5", but the manual says JP4 pin 2. | Same evidence and answer |
| STM32: what is JP2 for | T_NRST reset link, pp. 7 and 9. Supported. | Same |
| STM32: retail price (not in the manual) | Abstained | Abstained |

Hybrid evidence gave four answers BM25 couldn't, kept the exact-term answers,
and abstained on all three out-of-scope questions. One unsupported detail
(JP5 for JP4) came from the answer model, not from retrieval: both methods
returned the same passages. Several BM25 abstentions are on reader-worded
questions, which matches the benchmark. A highlight can be a neighbouring
sentence of the cited passage: on p. 199 it is the sentence after the
`base=math.e` example.

## Limits and next steps

- Hybrid search adds about 0.9 s to each whole-book question on this Mac,
  most of it embedding the question. The vectors of the last book asked
  about stay in memory (4.7 MB for 1,144 passages).
- Hybrid search cannot run while this server builds an index, because both
  need the same Ollama model on a CPU.
- A batch in flight still competes with an answer for the CPU for up to one
  batch. Smaller batches or a lower Ollama thread count for embeddings would
  shorten that, at the cost of a slower build.
- Completed indexes are checked against the installed model when you request
  a check. Active builds check its digest before saving each batch.
- Only one Foliotrace server should use a library directory at a time. Two
  servers on the same directory would each run a worker.
