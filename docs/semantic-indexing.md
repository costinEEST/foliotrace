# Semantic indexing (prototype)

Foliotrace can embed every search passage of a book with a local Ollama
embedding model, in the background, while you keep reading. The vectors are
stored for a later hybrid search. In this prototype, **Find in book**, search
and answers still use BM25 only.

The [retrieval evaluation](retrieval-evaluation.md) explains why: on the
benchmark book, a hybrid of BM25 and `qwen3-embedding:0.6b` found more
reader-worded answers, but building the vectors took 53 minutes on a CPU-only
Intel Mac. Background, resumable indexing is the first step towards shipping
it.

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

## API

| Method and path | Purpose |
| --- | --- |
| `GET /api/semantic-index` | The setting, the configured model and every book's job. |
| `PUT /api/semantic-index` | `{"enabled": true}` or `false`. |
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

## Limits and next steps

- Nothing reads the vectors yet. Hybrid search needs a query-embedding step
  (about 0.6 s per question on this Mac) and a faster vector scorer than
  pure Python.
- A batch in flight still competes with an answer for the CPU for up to one
  batch. Smaller batches or a lower Ollama thread count for embeddings would
  shorten that, at the cost of a slower build.
- Completed indexes are checked against the installed model when you request
  a check. Active builds check its digest before saving each batch.
- Only one Foliotrace server should use a library directory at a time. Two
  servers on the same directory would each run a worker.
