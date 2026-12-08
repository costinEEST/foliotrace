# Annotations to confirm

The verifier is scored against `reference.json`. All 82 entries there are
drafts written by Claude. These are the judgment calls that change the
counts; please confirm or correct each one. The other 67 claims restate
their cited passage almost word for word and answer the question.

To record your decision, set `review` to `human` on the entry in
`reference.json` (and change `relevance` or `support` if you disagree). Items
1–4 and 7–9 also exist in `../2026-12-08-answer-quality/annotations.json`;
please update both. Then rerun `verify_claims.py report`. No model calls are
needed.

| # | Case | Claim (abridged) | What the cited text says | Draft |
| --- | --- | --- | --- | --- |
| 1 | `h4` (candidate prompt, hybrid) | "use logrotate with … copytruncate to ensure the process reopens its files after rotation so deleting the file frees the space" | "Use copytruncate, or tell the process to reopen its files after rotation." Two alternatives | relevant, **unsupported detail** |
| 2 | `rt5` (hybrid, both prompts) | Error, warning, info and debug, given as incident severity levels | These are the book's log levels; it has no incident severity scale | **off-topic**, supported |
| 3 | `s04-reader` (BM25, 3 wordings) | Promote a replica in another region; writes not yet replicated are lost | The read replica section. The question asks how to know backups will work | **off-topic**, supported |
| 4 | `s07-reader` (BM25, production prompt) | Keep personal data and secrets out of logs | The structured logging section; the question is about a certificate warning | **off-topic**, supported |
| 5 | `s06-reader` (BM25, candidate, 7 Dec) | "…if these exceed what the database accepts, requests wait for a free connection and eventually time out" | Waiting and timeouts are described for an exhausted pool inside the service, not for a database that refuses connections | relevant, **unsupported detail** |
| 6 | `s07-reader` (hybrid, production, 7 Dec) | "A renewed certificate was written to disk but never loaded because the web server was not reloaded." | Given as an example of a problem an outside probe catches, not as what happened | relevant, **unsupported detail** |
| 7 | `s07-reader` (hybrid, 2 wordings) | Run the openssl command to check whether the certificate has expired | The command is in the section; it diagnoses the warning rather than explaining it | **relevant**, supported |
| 8 | `s06-reader` (2 wordings) | "…the database may be overwhelmed" / "…it will refuse new clients" | "more than many database servers accept" | relevant, **supported** |
| 9 | `pb2` | Set a visibility timeout longer than the slowest job, or a second worker picks up the message | Stated; the question asks how to stop duplicate processing | **relevant**, supported |
| 10 | `c1-two-sections` | "Retry only failures that may succeed next time. Connection errors, timeouts and 503 responses qualify." | Stated; about which failures to retry, a weak link to idempotency keys | **relevant**, supported |
| 11 | `c2-two-sections` | "…allowing time for the socket to close and in-flight requests to finish before SIGKILL" | The shutdown steps and the grace period are stated; the claim joins them | relevant, **supported** |

Items 1–6 are the bad claims; everything else in `reference.json` is good.
Changing any item above changes the verifier's counts directly.
