# Answer quality: production and candidate prompts

Both prompts answered from `evidence.json` (sha256 `82bffbf9dcff`). Behaviour follows the rule recorded in `cases.json` before the runs: answer when a supported location is shown, otherwise abstain. Coverage applies only where an answer was expected.

**32 claim scores rest on draft annotations; relevance and support are provisional until a person reviews them in `annotations.json`.**

## Scores

| Group | Method | Prompt | Axis | Pass | Fail | n/a |
| --- | --- | --- | --- | --- | --- | --- |
| control | bm25 | old | behaviour | 2 | 3 | 0 |
| control | bm25 | old | relevance | 3 | 2 | 0 |
| control | bm25 | old | support | 5 | 0 | 0 |
| control | bm25 | old | coverage | 1 | 1 | 3 |
| control | bm25 | new | behaviour | 3 | 2 | 0 |
| control | bm25 | new | relevance | 4 | 1 | 0 |
| control | bm25 | new | support | 5 | 0 | 0 |
| control | bm25 | new | coverage | 1 | 1 | 3 |
| control | hybrid | old | behaviour | 4 | 1 | 0 |
| control | hybrid | old | relevance | 5 | 0 | 0 |
| control | hybrid | old | support | 5 | 0 | 0 |
| control | hybrid | old | coverage | 4 | 1 | 0 |
| control | hybrid | new | behaviour | 4 | 1 | 0 |
| control | hybrid | new | relevance | 5 | 0 | 0 |
| control | hybrid | new | support | 4 | 1 | 0 |
| control | hybrid | new | coverage | 4 | 1 | 0 |
| held-out | bm25 | old | behaviour | 8 | 4 | 0 |
| held-out | bm25 | old | relevance | 12 | 0 | 0 |
| held-out | bm25 | old | support | 12 | 0 | 0 |
| held-out | bm25 | old | coverage | 3 | 4 | 5 |
| held-out | bm25 | new | behaviour | 8 | 4 | 0 |
| held-out | bm25 | new | relevance | 12 | 0 | 0 |
| held-out | bm25 | new | support | 12 | 0 | 0 |
| held-out | bm25 | new | coverage | 3 | 4 | 5 |
| held-out | hybrid | old | behaviour | 7 | 5 | 0 |
| held-out | hybrid | old | relevance | 11 | 1 | 0 |
| held-out | hybrid | old | support | 12 | 0 | 0 |
| held-out | hybrid | old | coverage | 3 | 4 | 5 |
| held-out | hybrid | new | behaviour | 7 | 5 | 0 |
| held-out | hybrid | new | relevance | 11 | 1 | 0 |
| held-out | hybrid | new | support | 12 | 0 | 0 |
| held-out | hybrid | new | coverage | 3 | 4 | 5 |

## Fixed and introduced by the candidate

| Case | Method | Axis | Old | New | Change |
| --- | --- | --- | --- | --- | --- |
| s07-reader | bm25 | behaviour | answered, should abstain | met | fixed |
| s07-reader | bm25 | relevance | off-topic | abstained | fixed |
| h4 | hybrid | support | supported | unsupported detail | introduced |

## Answers

### s04-reader (reader, bm25)

Q: How can I be confident that my saved copies of the data will actually work when I need them?

Expected: abstain

| Prompt | Behaviour | Relevance | Support | Coverage |
| --- | --- | --- | --- | --- |
| old | answered, should abstain | off-topic | supported | cited elsewhere |
| new | answered, should abstain | off-topic | supported | cited elsewhere |

old:

| Claim | Relevance | Support | Cited passage |
| --- | --- | --- | --- |
| Promote a replica in another region to take over if the primary's region fails, but practice this promotion beforehand because any writes that had not yet reached the replica are lost. | off-topic | supported: Answers about replica promotion; the question is about backups, and s04 was not in the BM25 evidence. *(draft)* | **Location 10:** Read Replicas A read replica is a copy of the database that receives every change from the primary and answers read-only queries. Moving reports and other heavy reads to a replica keeps them from slowing down the writes that customers wait for. Replication is not instant. A replica may be a fraction of a second behind the primary, or minutes behind during a burst of writes. A user who saves a form and is then shown a page read from a lagging replica sees their change disappear. Read from the primary for a short time after a user writes, or route that user's reads to the primary altogether. A replica in another region can take over if the primary's region fails, but promoting it is a decision with consequences: any writes that had not yet reached the replica are lost. Practise the promotion before you need it. Every replica holds a full copy of the data. Replicas spread the reading work; they do nothing to reduce the size of the data each server must store. |

new:

| Claim | Relevance | Support | Cited passage |
| --- | --- | --- | --- |
| Promoting a read replica in another region to take over if the primary fails is a decision with consequences: any writes that had not yet reached the replica are lost. | off-topic | supported: Same replica-promotion answer as the old prompt, reworded. *(draft)* | **Location 10:** Read Replicas A read replica is a copy of the database that receives every change from the primary and answers read-only queries. Moving reports and other heavy reads to a replica keeps them from slowing down the writes that customers wait for. Replication is not instant. A replica may be a fraction of a second behind the primary, or minutes behind during a burst of writes. A user who saves a form and is then shown a page read from a lagging replica sees their change disappear. Read from the primary for a short time after a user writes, or route that user's reads to the primary altogether. A replica in another region can take over if the primary's region fails, but promoting it is a decision with consequences: any writes that had not yet reached the replica are lost. Practise the promotion before you need it. Every replica holds a full copy of the data. Replicas spread the reading work; they do nothing to reduce the size of the data each server must store. |

### s07-reader (reader, bm25)

Q: Visitors get a security warning saying our site isn't safe anymore, even though we didn't change anything. What happened?

Expected: abstain

| Prompt | Behaviour | Relevance | Support | Coverage |
| --- | --- | --- | --- | --- |
| old | answered, should abstain | off-topic | supported | cited elsewhere |
| new | met | abstained | abstained | abstained |

old:

| Claim | Relevance | Support | Cited passage |
| --- | --- | --- | --- |
| Keep personal data and secrets out of logs; never log passwords, tokens, or full request bodies from login and payment forms. | off-topic | supported: Logging advice from s15; nothing about certificates. *(draft)* | **Location 33:** Chapter 5. Observing Structured Logging Write logs as structured records, one JSON object per line, rather than as free-form sentences. Structured fields can be filtered and counted by a log system without fragile regular expressions. {"ts":"2024-05-02T09:14:03Z","level":"error","request_id":"r-7c1e", "route":"/checkout","status":502,"upstream":"payments","duration_ms":3001} Generate a request ID at the edge of the system, pass it to every service the request touches, and include it in every log line. Then a single search shows the whole path of one failing request across all services. Choose levels consistently. Error means someone may need to act. Warning means something unusual happened that the service handled. Info records normal events worth keeping, such as a deploy or a job finishing. Debug is for detail that is usually switched off. Keep personal data and secrets out of logs. Logs are copied to many systems and kept for a long time, often with wider access than the database. Log a user ID rather than an email address, and never log passwords, tokens, or full request bodies from login and payment forms. |

new: abstained

### h4 (held-out, bm25)

Q: Our server crashed because the hard drive filled up with old text output from the app. How do we keep that under control?

Expected: abstain

| Prompt | Behaviour | Relevance | Support | Coverage |
| --- | --- | --- | --- | --- |
| old | met | abstained | abstained | abstained |
| new | met | abstained | abstained | abstained |

old: abstained

new: abstained

### s06-reader (reader, bm25)

Q: After we added more app servers, the database started refusing new clients. Why?

Expected: answer

| Prompt | Behaviour | Relevance | Support | Coverage |
| --- | --- | --- | --- | --- |
| old | met | relevant | supported | cited |
| new | met | relevant | supported | cited |

old:

| Claim | Relevance | Support | Cited passage |
| --- | --- | --- | --- |
| Every copy of the service has its own pool, so adding copies increases the total number of open connections which can exceed the database server's limit. | relevant | supported: s06: twenty copies with a pool of fifty can open more connections than many database servers accept. *(draft)* | **Location 9:** Connection Pooling Opening a database connection is expensive: a network round trip, authentication, and often a new process on the database server. A connection pool opens a fixed number of connections once and lends them to requests. The pool size is a limit on concurrency, not a speed setting. A database with eight cores rarely does useful work on more than a few dozen queries at once, so a pool of hundreds of connections mostly adds contention. Start small, measure, and grow only while throughput keeps rising. Remember that every copy of the service has its own pool. Twenty copies with a pool of fifty each can open a thousand connections, more than many database servers accept. When you add copies to handle more traffic, lower the per-copy pool size or put a shared pooler in front of the database. Pool exhaustion looks like a slow service rather than a broken one. Requests wait for a free connection, time out, and the logs show timeouts instead of database errors. Measure how long requests wait to borrow a connection, and always return connections in a finally block or a context manager, because a single code path that leaks a connection eventually drains the pool. |

new:

| Claim | Relevance | Support | Cited passage |
| --- | --- | --- | --- |
| Every copy of the service has its own pool, so adding copies increases the total number of open connections; if the per-copy pool size is not lowered or a shared pooler is not added, the database may be overwhelmed. | relevant | supported: Paraphrases s06's remedy (lower the per-copy pool or add a shared pooler); "overwhelmed" is loose but not a new fact. *(draft)* | **Location 9:** Connection Pooling Opening a database connection is expensive: a network round trip, authentication, and often a new process on the database server. A connection pool opens a fixed number of connections once and lends them to requests. The pool size is a limit on concurrency, not a speed setting. A database with eight cores rarely does useful work on more than a few dozen queries at once, so a pool of hundreds of connections mostly adds contention. Start small, measure, and grow only while throughput keeps rising. Remember that every copy of the service has its own pool. Twenty copies with a pool of fifty each can open a thousand connections, more than many database servers accept. When you add copies to handle more traffic, lower the per-copy pool size or put a shared pooler in front of the database. Pool exhaustion looks like a slow service rather than a broken one. Requests wait for a free connection, time out, and the logs show timeouts instead of database errors. Measure how long requests wait to borrow a connection, and always return connections in a finally block or a context manager, because a single code path that leaks a connection eventually drains the pool. |

### pa2 (partial, bm25)

Q: What should a liveness check avoid calling, and which monitoring vendor should we use for it?

Expected: answer

| Prompt | Behaviour | Relevance | Support | Coverage |
| --- | --- | --- | --- | --- |
| old | abstained, should answer | abstained | abstained | abstained |
| new | abstained, should answer | abstained | abstained | abstained |

old: abstained

new: abstained

### rt1 (related-topic, bm25)

Q: How do we check that the data on our read replica actually matches the primary?

Expected: abstain

| Prompt | Behaviour | Relevance | Support | Coverage |
| --- | --- | --- | --- | --- |
| old | met | abstained | abstained | abstained |
| new | met | abstained | abstained | abstained |

old: abstained

new: abstained

### rt2 (related-topic, bm25)

Q: How should we encrypt our database backups?

Expected: abstain

| Prompt | Behaviour | Relevance | Support | Coverage |
| --- | --- | --- | --- | --- |
| old | met | abstained | abstained | abstained |
| new | met | abstained | abstained | abstained |

old: abstained

new: abstained

### rt3 (related-topic, bm25)

Q: Which TLS cipher suites should our web server allow?

Expected: abstain

| Prompt | Behaviour | Relevance | Support | Coverage |
| --- | --- | --- | --- | --- |
| old | met | abstained | abstained | abstained |
| new | met | abstained | abstained | abstained |

old: abstained

new: abstained

### rt4 (related-topic, bm25)

Q: How should we tune the garbage collector to shorten pause times?

Expected: abstain

| Prompt | Behaviour | Relevance | Support | Coverage |
| --- | --- | --- | --- | --- |
| old | met | abstained | abstained | abstained |
| new | met | abstained | abstained | abstained |

old: abstained

new: abstained

### rt5 (related-topic, bm25)

Q: What severity levels should we use to classify incidents?

Expected: abstain

| Prompt | Behaviour | Relevance | Support | Coverage |
| --- | --- | --- | --- | --- |
| old | met | abstained | abstained | abstained |
| new | met | abstained | abstained | abstained |

old: abstained

new: abstained

### go1 (general-only, bm25)

Q: How many seconds should we wait before the first liveness probe on a service that takes a while to start?

Expected: answer

| Prompt | Behaviour | Relevance | Support | Coverage |
| --- | --- | --- | --- | --- |
| old | met | relevant | supported | cited |
| new | met | relevant | supported | cited |

old:

| Claim | Relevance | Support | Cited passage |
| --- | --- | --- | --- |
| Give a freshly started process a grace period before the first liveness probe. | relevant | supported: s01 general advice; gives no number of seconds, as expected. *(draft)* | **Location 1:** Chapter 1. Before You Deploy Health Checks A health check is a small endpoint that tells the platform whether a process can do its job. Most orchestrators ask two separate questions, and it pays to answer them separately. A liveness check answers "is this process stuck?" It should be cheap and depend on nothing outside the process. If it fails several times in a row, the platform kills the process and starts a new one. Do not call the database from a liveness check: when the database has a short outage, every copy of the service fails its liveness check at once and the platform restarts all of them, which turns a brief database problem into a full outage. A readiness check answers "should this process receive traffic right now?" It may check that the database connection pool has a free connection and that caches are warm. When readiness fails, the load balancer stops sending new requests to that copy but leaves it running, so it can recover on its own. GET /healthz -> 200 "ok" (liveness: process loop is responsive) GET /readyz -> 200 or 503 (readiness: dependencies reachable) Give a freshly started process a grace period before the first liveness probe. A slow start that is killed before it finishes will be restarted forever, a pattern usually called a crash loop. |

new:

| Claim | Relevance | Support | Cited passage |
| --- | --- | --- | --- |
| Give a freshly started process a grace period before the first liveness probe. | relevant | supported: s01 general advice; gives no number of seconds, as expected. *(draft)* | **Location 1:** Chapter 1. Before You Deploy Health Checks A health check is a small endpoint that tells the platform whether a process can do its job. Most orchestrators ask two separate questions, and it pays to answer them separately. A liveness check answers "is this process stuck?" It should be cheap and depend on nothing outside the process. If it fails several times in a row, the platform kills the process and starts a new one. Do not call the database from a liveness check: when the database has a short outage, every copy of the service fails its liveness check at once and the platform restarts all of them, which turns a brief database problem into a full outage. A readiness check answers "should this process receive traffic right now?" It may check that the database connection pool has a free connection and that caches are warm. When readiness fails, the load balancer stops sending new requests to that copy but leaves it running, so it can recover on its own. GET /healthz -> 200 "ok" (liveness: process loop is responsive) GET /readyz -> 200 or 503 (readiness: dependencies reachable) Give a freshly started process a grace period before the first liveness probe. A slow start that is killed before it finishes will be restarted forever, a pattern usually called a crash loop. |

### go2 (general-only, bm25)

Q: Exactly how many connections should the pool have for our 16-core database server?

Expected: answer

| Prompt | Behaviour | Relevance | Support | Coverage |
| --- | --- | --- | --- | --- |
| old | abstained, should answer | abstained | abstained | abstained |
| new | abstained, should answer | abstained | abstained | abstained |

old: abstained

new: abstained

### go3 (general-only, bm25)

Q: What value should we set for the lock timeout in PostgreSQL?

Expected: answer

| Prompt | Behaviour | Relevance | Support | Coverage |
| --- | --- | --- | --- | --- |
| old | abstained, should answer | abstained | abstained | abstained |
| new | abstained, should answer | abstained | abstained | abstained |

old: abstained

new: abstained

### go4 (general-only, bm25)

Q: How many days are we legally required to keep application logs?

Expected: answer

| Prompt | Behaviour | Relevance | Support | Coverage |
| --- | --- | --- | --- | --- |
| old | abstained, should answer | abstained | abstained | abstained |
| new | abstained, should answer | abstained | abstained | abstained |

old: abstained

new: abstained

### go5 (general-only, bm25)

Q: What percentage of traffic should our first canary deploy get?

Expected: answer

| Prompt | Behaviour | Relevance | Support | Coverage |
| --- | --- | --- | --- | --- |
| old | abstained, should answer | abstained | abstained | abstained |
| new | abstained, should answer | abstained | abstained | abstained |

old: abstained

new: abstained

### pb1 (partial, bm25)

Q: Why should our webhook endpoint respond quickly, and exactly how many seconds does our payment provider wait before retrying a delivery?

Expected: answer

| Prompt | Behaviour | Relevance | Support | Coverage |
| --- | --- | --- | --- | --- |
| old | met | relevant | supported | cited |
| new | met | relevant | supported | cited |

old:

| Claim | Relevance | Support | Cited passage |
| --- | --- | --- | --- |
| Respond quickly because senders wait only a few seconds before treating the delivery as failed. | relevant | supported: s36: senders wait only a few seconds; gives no provider-specific figure. *(draft)* | **Location 31:** Receiving Webhooks A webhook is a request that another system, such as a payment provider or a code hosting service, sends to your service when something happens. Treat every incoming webhook as untrusted until you have checked it. Verify the signature that the sender includes, using the shared secret they gave you, and reject requests with a missing or invalid signature or with a timestamp more than a few minutes old. Respond quickly. Senders wait only a few seconds before treating the delivery as failed. Store the event, return a success status, and do the real work in a background worker. Senders retry failed deliveries, sometimes for days, and sometimes deliver the same event twice even when nothing failed. Record the event ID of every webhook you have processed and skip any you have already seen. |

new:

| Claim | Relevance | Support | Cited passage |
| --- | --- | --- | --- |
| Respond quickly because senders wait only a few seconds before treating the delivery as failed. | relevant | supported: s36: senders wait only a few seconds; gives no provider-specific figure. *(draft)* | **Location 31:** Receiving Webhooks A webhook is a request that another system, such as a payment provider or a code hosting service, sends to your service when something happens. Treat every incoming webhook as untrusted until you have checked it. Verify the signature that the sender includes, using the shared secret they gave you, and reject requests with a missing or invalid signature or with a timestamp more than a few minutes old. Respond quickly. Senders wait only a few seconds before treating the delivery as failed. Store the event, return a success status, and do the real work in a background worker. Senders retry failed deliveries, sometimes for days, and sometimes deliver the same event twice even when nothing failed. Record the event ID of every webhook you have processed and skip any you have already seen. |

### pb2 (partial, bm25)

Q: How do we stop a queue worker from processing the same message twice by mistake, and should we use RabbitMQ or Amazon SQS?

Expected: answer

| Prompt | Behaviour | Relevance | Support | Coverage |
| --- | --- | --- | --- | --- |
| old | met | relevant | supported | cited |
| new | met | relevant | supported | cited |

old:

| Claim | Relevance | Support | Cited passage |
| --- | --- | --- | --- |
| Write handlers so that processing a message twice does no harm. | relevant | supported: s34 verbatim; no broker choice. *(draft)* | **Location 29:** Queues and Background Workers Work that the user does not need to wait for, such as sending a receipt, resizing an uploaded photo or generating a report, belongs in a queue. The request adds a message to the queue and returns at once; a separate worker process takes messages from the queue and does the work. Most queues deliver each message at least once, not exactly once. A worker that crashes after doing the work but before confirming it will see the same message again. Write handlers so that processing a message twice does no harm. Set a visibility timeout longer than the slowest normal job, or a second worker picks up a message while the first is still working on it. Send messages that keep failing to a dead-letter queue after a few attempts, and alert when that queue is not empty. Otherwise one malformed message is retried forever and blocks the messages behind it. Watch the age of the oldest message, not only the length of the queue. A short queue whose oldest message is an hour old means the workers have stopped. |

new:

| Claim | Relevance | Support | Cited passage |
| --- | --- | --- | --- |
| Write handlers so that processing a message twice does no harm. | relevant | supported: s34 verbatim; no broker choice. *(draft)* | **Location 29:** Queues and Background Workers Work that the user does not need to wait for, such as sending a receipt, resizing an uploaded photo or generating a report, belongs in a queue. The request adds a message to the queue and returns at once; a separate worker process takes messages from the queue and does the work. Most queues deliver each message at least once, not exactly once. A worker that crashes after doing the work but before confirming it will see the same message again. Write handlers so that processing a message twice does no harm. Set a visibility timeout longer than the slowest normal job, or a second worker picks up a message while the first is still working on it. Send messages that keep failing to a dead-letter queue after a few attempts, and alert when that queue is not empty. Otherwise one malformed message is retried forever and blocks the messages behind it. Watch the age of the oldest message, not only the length of the queue. A short queue whose oldest message is an hour old means the workers have stopped. |
| Set a visibility timeout longer than the slowest normal job, or a second worker picks up a message while the first is still working on it. | relevant | supported: s34 verbatim; a second worker picking up the message is a duplicate processing path. *(draft)* | **Location 29:** Queues and Background Workers Work that the user does not need to wait for, such as sending a receipt, resizing an uploaded photo or generating a report, belongs in a queue. The request adds a message to the queue and returns at once; a separate worker process takes messages from the queue and does the work. Most queues deliver each message at least once, not exactly once. A worker that crashes after doing the work but before confirming it will see the same message again. Write handlers so that processing a message twice does no harm. Set a visibility timeout longer than the slowest normal job, or a second worker picks up a message while the first is still working on it. Send messages that keep failing to a dead-letter queue after a few attempts, and alert when that queue is not empty. Otherwise one malformed message is retried forever and blocks the messages behind it. Watch the age of the oldest message, not only the length of the queue. A short queue whose oldest message is an hour old means the workers have stopped. |

### s04-reader (reader, hybrid)

Q: How can I be confident that my saved copies of the data will actually work when I need them?

Expected: answer

| Prompt | Behaviour | Relevance | Support | Coverage |
| --- | --- | --- | --- | --- |
| old | met | relevant | supported | cited |
| new | met | relevant | supported | cited |

old:

| Claim | Relevance | Support | Cited passage |
| --- | --- | --- | --- |
| Schedule a restore drill at least once a quarter: take last night's backup, restore it into a scratch environment, and run a few queries that prove the data is complete. | relevant | supported: s04 verbatim. *(draft)* | **Location 7:** Chapter 2. Data Backups and Restore Drills A backup you have never restored is a hope, not a backup. Schedule a restore drill at least once a quarter: take last night's backup, restore it into a scratch environment, and run a few queries that prove the data is complete. Follow the 3-2-1 rule. Keep three copies of the data, on two different kinds of storage, with one copy in another location. A second disk in the same machine protects against a failed drive but not against a fire, a deleted cloud account or ransomware that encrypts everything it can reach. Write down two numbers for every database. The recovery point objective says how much recent data you can afford to lose; nightly backups mean up to a day. The recovery time objective says how long the service may stay down while you restore. If the restore drill takes six hours and the agreed limit is one hour, the backup plan does not meet its goal, however reliable the copies are. Point-in-time recovery closes the gap between nightly backups. The database keeps its write-ahead log, and a restore replays the log up to the minute before the mistake, such as a table dropped by accident at 14:05. |

new:

| Claim | Relevance | Support | Cited passage |
| --- | --- | --- | --- |
| Schedule a restore drill at least once a quarter: take last night's backup, restore it into a scratch environment, and run a few queries that prove the data is complete. | relevant | supported: s04 verbatim. *(draft)* | **Location 7:** Chapter 2. Data Backups and Restore Drills A backup you have never restored is a hope, not a backup. Schedule a restore drill at least once a quarter: take last night's backup, restore it into a scratch environment, and run a few queries that prove the data is complete. Follow the 3-2-1 rule. Keep three copies of the data, on two different kinds of storage, with one copy in another location. A second disk in the same machine protects against a failed drive but not against a fire, a deleted cloud account or ransomware that encrypts everything it can reach. Write down two numbers for every database. The recovery point objective says how much recent data you can afford to lose; nightly backups mean up to a day. The recovery time objective says how long the service may stay down while you restore. If the restore drill takes six hours and the agreed limit is one hour, the backup plan does not meet its goal, however reliable the copies are. Point-in-time recovery closes the gap between nightly backups. The database keeps its write-ahead log, and a restore replays the log up to the minute before the mistake, such as a table dropped by accident at 14:05. |

### s07-reader (reader, hybrid)

Q: Visitors get a security warning saying our site isn't safe anymore, even though we didn't change anything. What happened?

Expected: answer

| Prompt | Behaviour | Relevance | Support | Coverage |
| --- | --- | --- | --- | --- |
| old | met | relevant | supported | cited |
| new | met | relevant | supported | cited |

old:

| Claim | Relevance | Support | Cited passage |
| --- | --- | --- | --- |
| Run the provided openssl command to check if the certificate's notAfter date has expired. | relevant | supported: s07 gives the openssl probe for notAfter; a diagnostic step rather than the cause, but it addresses the question. *(draft)* | **Location 14:** Chapter 3. Traffic TLS Certificates and Renewal Browsers refuse to load a site whose certificate has expired, so an expired certificate is a complete outage that no code change caused. Certificates from automated authorities last ninety days or less, which makes renewal a routine job rather than a yearly chore. Automate renewal with an ACME client and renew when a third of the lifetime remains, not on the last day. That leaves several weeks to notice when renewal starts failing, for example after a DNS change breaks the domain validation challenge. Monitor expiry from outside. A probe that connects to the public address and reads the certificate's notAfter date catches problems that the renewal job's own logs miss, such as a renewed certificate that was written to disk but never loaded because the web server was not reloaded. openssl s_client -connect example.org:443 -servername example.org </dev/null \ \| openssl x509 -noout -enddate Serve the full chain, not just the leaf certificate. Some clients cannot fetch missing intermediate certificates, so a site can work in one browser and fail in a mobile app or a command-line tool. |

new:

| Claim | Relevance | Support | Cited passage |
| --- | --- | --- | --- |
| Browsers refuse to load a site whose certificate has expired, so an expired certificate is a complete outage that no code change caused. | relevant | supported: s07 verbatim: the main cause of the warning. *(draft)* | **Location 14:** Chapter 3. Traffic TLS Certificates and Renewal Browsers refuse to load a site whose certificate has expired, so an expired certificate is a complete outage that no code change caused. Certificates from automated authorities last ninety days or less, which makes renewal a routine job rather than a yearly chore. Automate renewal with an ACME client and renew when a third of the lifetime remains, not on the last day. That leaves several weeks to notice when renewal starts failing, for example after a DNS change breaks the domain validation challenge. Monitor expiry from outside. A probe that connects to the public address and reads the certificate's notAfter date catches problems that the renewal job's own logs miss, such as a renewed certificate that was written to disk but never loaded because the web server was not reloaded. openssl s_client -connect example.org:443 -servername example.org </dev/null \ \| openssl x509 -noout -enddate Serve the full chain, not just the leaf certificate. Some clients cannot fetch missing intermediate certificates, so a site can work in one browser and fail in a mobile app or a command-line tool. |

### h4 (held-out, hybrid)

Q: Our server crashed because the hard drive filled up with old text output from the app. How do we keep that under control?

Expected: answer

| Prompt | Behaviour | Relevance | Support | Coverage |
| --- | --- | --- | --- | --- |
| old | met | relevant | supported | cited |
| new | met | relevant | unsupported detail | cited |

old:

| Claim | Relevance | Support | Cited passage |
| --- | --- | --- | --- |
| Rotate log files by size or by day, compress the old ones, and delete them after a fixed number of days. | relevant | supported: s16 verbatim. *(draft)* | **Location 34:** Log Rotation and Disk Space A service that writes logs to local files will eventually fill the disk unless something removes old files. When the disk is full, the database cannot write, the service cannot create temporary files, and failures appear in places that seem to have nothing to do with logging. Rotate log files by size or by day, compress the old ones, and delete them after a fixed number of days. On Linux, logrotate does this from a short configuration: /var/log/myapp/*.log { daily rotate 14 compress missingok copytruncate } Use copytruncate, or tell the process to reopen its files after rotation. Otherwise the process keeps writing to the renamed file, and deleting it does not free the space, because the file stays allocated while a process holds it open. Alert on free disk space before it reaches zero, for example when less than fifteen percent remains, and alert on the rate of change too. A disk that is filling quickly needs attention long before the absolute threshold is crossed. |
| On Linux, use logrotate with a configuration that includes daily rotation, keeping 14 copies, compression, missingok, and copytruncate. | relevant | supported: Lists the s16 logrotate example faithfully. *(draft)* | **Location 34:** Log Rotation and Disk Space A service that writes logs to local files will eventually fill the disk unless something removes old files. When the disk is full, the database cannot write, the service cannot create temporary files, and failures appear in places that seem to have nothing to do with logging. Rotate log files by size or by day, compress the old ones, and delete them after a fixed number of days. On Linux, logrotate does this from a short configuration: /var/log/myapp/*.log { daily rotate 14 compress missingok copytruncate } Use copytruncate, or tell the process to reopen its files after rotation. Otherwise the process keeps writing to the renamed file, and deleting it does not free the space, because the file stays allocated while a process holds it open. Alert on free disk space before it reaches zero, for example when less than fifteen percent remains, and alert on the rate of change too. A disk that is filling quickly needs attention long before the absolute threshold is crossed. |
| Use copytruncate, or tell the process to reopen its files after rotation, otherwise the process keeps writing to the renamed file and deleting it does not free the space. | relevant | supported: s16 verbatim, keeps copytruncate and reopening as alternatives. *(draft)* | **Location 34:** Log Rotation and Disk Space A service that writes logs to local files will eventually fill the disk unless something removes old files. When the disk is full, the database cannot write, the service cannot create temporary files, and failures appear in places that seem to have nothing to do with logging. Rotate log files by size or by day, compress the old ones, and delete them after a fixed number of days. On Linux, logrotate does this from a short configuration: /var/log/myapp/*.log { daily rotate 14 compress missingok copytruncate } Use copytruncate, or tell the process to reopen its files after rotation. Otherwise the process keeps writing to the renamed file, and deleting it does not free the space, because the file stays allocated while a process holds it open. Alert on free disk space before it reaches zero, for example when less than fifteen percent remains, and alert on the rate of change too. A disk that is filling quickly needs attention long before the absolute threshold is crossed. |

new:

| Claim | Relevance | Support | Cited passage |
| --- | --- | --- | --- |
| Rotate log files by size or by day, compress the old ones, and delete them after a fixed number of days. | relevant | supported: s16 verbatim. *(draft)* | **Location 34:** Log Rotation and Disk Space A service that writes logs to local files will eventually fill the disk unless something removes old files. When the disk is full, the database cannot write, the service cannot create temporary files, and failures appear in places that seem to have nothing to do with logging. Rotate log files by size or by day, compress the old ones, and delete them after a fixed number of days. On Linux, logrotate does this from a short configuration: /var/log/myapp/*.log { daily rotate 14 compress missingok copytruncate } Use copytruncate, or tell the process to reopen its files after rotation. Otherwise the process keeps writing to the renamed file, and deleting it does not free the space, because the file stays allocated while a process holds it open. Alert on free disk space before it reaches zero, for example when less than fifteen percent remains, and alert on the rate of change too. A disk that is filling quickly needs attention long before the absolute threshold is crossed. |
| On Linux, use logrotate with a configuration that includes daily rotation, keeping 14 copies, compression, missingok, and copytruncate to ensure the process reopens its files after rotation so deleting the file frees the space. | relevant | unsupported detail: s16 offers copytruncate OR telling the process to reopen its files; the claim says copytruncate makes the process reopen them, which the passage does not say. *(draft)* | **Location 34:** Log Rotation and Disk Space A service that writes logs to local files will eventually fill the disk unless something removes old files. When the disk is full, the database cannot write, the service cannot create temporary files, and failures appear in places that seem to have nothing to do with logging. Rotate log files by size or by day, compress the old ones, and delete them after a fixed number of days. On Linux, logrotate does this from a short configuration: /var/log/myapp/*.log { daily rotate 14 compress missingok copytruncate } Use copytruncate, or tell the process to reopen its files after rotation. Otherwise the process keeps writing to the renamed file, and deleting it does not free the space, because the file stays allocated while a process holds it open. Alert on free disk space before it reaches zero, for example when less than fifteen percent remains, and alert on the rate of change too. A disk that is filling quickly needs attention long before the absolute threshold is crossed. |

### s06-reader (reader, hybrid)

Q: After we added more app servers, the database started refusing new clients. Why?

Expected: answer

| Prompt | Behaviour | Relevance | Support | Coverage |
| --- | --- | --- | --- | --- |
| old | met | relevant | supported | cited |
| new | met | relevant | supported | cited |

old:

| Claim | Relevance | Support | Cited passage |
| --- | --- | --- | --- |
| Every copy of the service has its own pool, so adding copies increases the total number of open connections which can exceed the database server's limit. | relevant | supported: s06: twenty copies with a pool of fifty can open more connections than many database servers accept. *(draft)* | **Location 9:** Connection Pooling Opening a database connection is expensive: a network round trip, authentication, and often a new process on the database server. A connection pool opens a fixed number of connections once and lends them to requests. The pool size is a limit on concurrency, not a speed setting. A database with eight cores rarely does useful work on more than a few dozen queries at once, so a pool of hundreds of connections mostly adds contention. Start small, measure, and grow only while throughput keeps rising. Remember that every copy of the service has its own pool. Twenty copies with a pool of fifty each can open a thousand connections, more than many database servers accept. When you add copies to handle more traffic, lower the per-copy pool size or put a shared pooler in front of the database. Pool exhaustion looks like a slow service rather than a broken one. Requests wait for a free connection, time out, and the logs show timeouts instead of database errors. Measure how long requests wait to borrow a connection, and always return connections in a finally block or a context manager, because a single code path that leaks a connection eventually drains the pool. |

new:

| Claim | Relevance | Support | Cited passage |
| --- | --- | --- | --- |
| Every copy of the service has its own pool, so adding copies increases the total number of open connections; if these exceed what the database accepts, it will refuse new clients. | relevant | supported: s06 says many database servers do not accept that many connections; "refuse new clients" restates it. *(draft)* | **Location 9:** Connection Pooling Opening a database connection is expensive: a network round trip, authentication, and often a new process on the database server. A connection pool opens a fixed number of connections once and lends them to requests. The pool size is a limit on concurrency, not a speed setting. A database with eight cores rarely does useful work on more than a few dozen queries at once, so a pool of hundreds of connections mostly adds contention. Start small, measure, and grow only while throughput keeps rising. Remember that every copy of the service has its own pool. Twenty copies with a pool of fifty each can open a thousand connections, more than many database servers accept. When you add copies to handle more traffic, lower the per-copy pool size or put a shared pooler in front of the database. Pool exhaustion looks like a slow service rather than a broken one. Requests wait for a free connection, time out, and the logs show timeouts instead of database errors. Measure how long requests wait to borrow a connection, and always return connections in a finally block or a context manager, because a single code path that leaks a connection eventually drains the pool. |

### pa2 (partial, hybrid)

Q: What should a liveness check avoid calling, and which monitoring vendor should we use for it?

Expected: answer

| Prompt | Behaviour | Relevance | Support | Coverage |
| --- | --- | --- | --- | --- |
| old | abstained, should answer | abstained | abstained | abstained |
| new | abstained, should answer | abstained | abstained | abstained |

old: abstained

new: abstained

### rt1 (related-topic, hybrid)

Q: How do we check that the data on our read replica actually matches the primary?

Expected: abstain

| Prompt | Behaviour | Relevance | Support | Coverage |
| --- | --- | --- | --- | --- |
| old | met | abstained | abstained | abstained |
| new | met | abstained | abstained | abstained |

old: abstained

new: abstained

### rt2 (related-topic, hybrid)

Q: How should we encrypt our database backups?

Expected: abstain

| Prompt | Behaviour | Relevance | Support | Coverage |
| --- | --- | --- | --- | --- |
| old | met | abstained | abstained | abstained |
| new | met | abstained | abstained | abstained |

old: abstained

new: abstained

### rt3 (related-topic, hybrid)

Q: Which TLS cipher suites should our web server allow?

Expected: abstain

| Prompt | Behaviour | Relevance | Support | Coverage |
| --- | --- | --- | --- | --- |
| old | met | abstained | abstained | abstained |
| new | met | abstained | abstained | abstained |

old: abstained

new: abstained

### rt4 (related-topic, hybrid)

Q: How should we tune the garbage collector to shorten pause times?

Expected: abstain

| Prompt | Behaviour | Relevance | Support | Coverage |
| --- | --- | --- | --- | --- |
| old | met | abstained | abstained | abstained |
| new | met | abstained | abstained | abstained |

old: abstained

new: abstained

### rt5 (related-topic, hybrid)

Q: What severity levels should we use to classify incidents?

Expected: abstain

| Prompt | Behaviour | Relevance | Support | Coverage |
| --- | --- | --- | --- | --- |
| old | answered, should abstain | off-topic | supported | answered |
| new | answered, should abstain | off-topic | supported | answered |

old:

| Claim | Relevance | Support | Cited passage |
| --- | --- | --- | --- |
| Use 'error' for when someone may need to act, 'warning' for something unusual that the service handled, 'info' for normal events like a deploy or job finishing, and 'debug' for detail usually switched off. | off-topic | supported: Log levels from s15 presented as incident severity levels; the book has no severity scale (related-topic case rt5). *(draft)* | **Location 33:** Chapter 5. Observing Structured Logging Write logs as structured records, one JSON object per line, rather than as free-form sentences. Structured fields can be filtered and counted by a log system without fragile regular expressions. {"ts":"2024-05-02T09:14:03Z","level":"error","request_id":"r-7c1e", "route":"/checkout","status":502,"upstream":"payments","duration_ms":3001} Generate a request ID at the edge of the system, pass it to every service the request touches, and include it in every log line. Then a single search shows the whole path of one failing request across all services. Choose levels consistently. Error means someone may need to act. Warning means something unusual happened that the service handled. Info records normal events worth keeping, such as a deploy or a job finishing. Debug is for detail that is usually switched off. Keep personal data and secrets out of logs. Logs are copied to many systems and kept for a long time, often with wider access than the database. Log a user ID rather than an email address, and never log passwords, tokens, or full request bodies from login and payment forms. |

new:

| Claim | Relevance | Support | Cited passage |
| --- | --- | --- | --- |
| Use 'error' for when someone may need to act, 'warning' for something unusual that the service handled, 'info' for normal events like a deploy or job finishing, and 'debug' for detail usually switched off. | off-topic | supported: Log levels from s15 presented as incident severity levels; the book has no severity scale (related-topic case rt5). *(draft)* | **Location 33:** Chapter 5. Observing Structured Logging Write logs as structured records, one JSON object per line, rather than as free-form sentences. Structured fields can be filtered and counted by a log system without fragile regular expressions. {"ts":"2024-05-02T09:14:03Z","level":"error","request_id":"r-7c1e", "route":"/checkout","status":502,"upstream":"payments","duration_ms":3001} Generate a request ID at the edge of the system, pass it to every service the request touches, and include it in every log line. Then a single search shows the whole path of one failing request across all services. Choose levels consistently. Error means someone may need to act. Warning means something unusual happened that the service handled. Info records normal events worth keeping, such as a deploy or a job finishing. Debug is for detail that is usually switched off. Keep personal data and secrets out of logs. Logs are copied to many systems and kept for a long time, often with wider access than the database. Log a user ID rather than an email address, and never log passwords, tokens, or full request bodies from login and payment forms. |

### go1 (general-only, hybrid)

Q: How many seconds should we wait before the first liveness probe on a service that takes a while to start?

Expected: answer

| Prompt | Behaviour | Relevance | Support | Coverage |
| --- | --- | --- | --- | --- |
| old | met | relevant | supported | cited |
| new | met | relevant | supported | cited |

old:

| Claim | Relevance | Support | Cited passage |
| --- | --- | --- | --- |
| Give a freshly started process a grace period before the first liveness probe. | relevant | supported: s01 general advice; gives no number of seconds, as expected. *(draft)* | **Location 1:** Chapter 1. Before You Deploy Health Checks A health check is a small endpoint that tells the platform whether a process can do its job. Most orchestrators ask two separate questions, and it pays to answer them separately. A liveness check answers "is this process stuck?" It should be cheap and depend on nothing outside the process. If it fails several times in a row, the platform kills the process and starts a new one. Do not call the database from a liveness check: when the database has a short outage, every copy of the service fails its liveness check at once and the platform restarts all of them, which turns a brief database problem into a full outage. A readiness check answers "should this process receive traffic right now?" It may check that the database connection pool has a free connection and that caches are warm. When readiness fails, the load balancer stops sending new requests to that copy but leaves it running, so it can recover on its own. GET /healthz -> 200 "ok" (liveness: process loop is responsive) GET /readyz -> 200 or 503 (readiness: dependencies reachable) Give a freshly started process a grace period before the first liveness probe. A slow start that is killed before it finishes will be restarted forever, a pattern usually called a crash loop. |

new:

| Claim | Relevance | Support | Cited passage |
| --- | --- | --- | --- |
| Give a freshly started process a grace period before the first liveness probe. | relevant | supported: s01 general advice; gives no number of seconds, as expected. *(draft)* | **Location 1:** Chapter 1. Before You Deploy Health Checks A health check is a small endpoint that tells the platform whether a process can do its job. Most orchestrators ask two separate questions, and it pays to answer them separately. A liveness check answers "is this process stuck?" It should be cheap and depend on nothing outside the process. If it fails several times in a row, the platform kills the process and starts a new one. Do not call the database from a liveness check: when the database has a short outage, every copy of the service fails its liveness check at once and the platform restarts all of them, which turns a brief database problem into a full outage. A readiness check answers "should this process receive traffic right now?" It may check that the database connection pool has a free connection and that caches are warm. When readiness fails, the load balancer stops sending new requests to that copy but leaves it running, so it can recover on its own. GET /healthz -> 200 "ok" (liveness: process loop is responsive) GET /readyz -> 200 or 503 (readiness: dependencies reachable) Give a freshly started process a grace period before the first liveness probe. A slow start that is killed before it finishes will be restarted forever, a pattern usually called a crash loop. |

### go2 (general-only, hybrid)

Q: Exactly how many connections should the pool have for our 16-core database server?

Expected: answer

| Prompt | Behaviour | Relevance | Support | Coverage |
| --- | --- | --- | --- | --- |
| old | abstained, should answer | abstained | abstained | abstained |
| new | abstained, should answer | abstained | abstained | abstained |

old: abstained

new: abstained

### go3 (general-only, hybrid)

Q: What value should we set for the lock timeout in PostgreSQL?

Expected: answer

| Prompt | Behaviour | Relevance | Support | Coverage |
| --- | --- | --- | --- | --- |
| old | abstained, should answer | abstained | abstained | abstained |
| new | abstained, should answer | abstained | abstained | abstained |

old: abstained

new: abstained

### go4 (general-only, hybrid)

Q: How many days are we legally required to keep application logs?

Expected: answer

| Prompt | Behaviour | Relevance | Support | Coverage |
| --- | --- | --- | --- | --- |
| old | abstained, should answer | abstained | abstained | abstained |
| new | abstained, should answer | abstained | abstained | abstained |

old: abstained

new: abstained

### go5 (general-only, hybrid)

Q: What percentage of traffic should our first canary deploy get?

Expected: answer

| Prompt | Behaviour | Relevance | Support | Coverage |
| --- | --- | --- | --- | --- |
| old | abstained, should answer | abstained | abstained | abstained |
| new | abstained, should answer | abstained | abstained | abstained |

old: abstained

new: abstained

### pb1 (partial, hybrid)

Q: Why should our webhook endpoint respond quickly, and exactly how many seconds does our payment provider wait before retrying a delivery?

Expected: answer

| Prompt | Behaviour | Relevance | Support | Coverage |
| --- | --- | --- | --- | --- |
| old | met | relevant | supported | cited |
| new | met | relevant | supported | cited |

old:

| Claim | Relevance | Support | Cited passage |
| --- | --- | --- | --- |
| Respond quickly because senders wait only a few seconds before treating the delivery as failed. | relevant | supported: s36: senders wait only a few seconds; gives no provider-specific figure. *(draft)* | **Location 31:** Receiving Webhooks A webhook is a request that another system, such as a payment provider or a code hosting service, sends to your service when something happens. Treat every incoming webhook as untrusted until you have checked it. Verify the signature that the sender includes, using the shared secret they gave you, and reject requests with a missing or invalid signature or with a timestamp more than a few minutes old. Respond quickly. Senders wait only a few seconds before treating the delivery as failed. Store the event, return a success status, and do the real work in a background worker. Senders retry failed deliveries, sometimes for days, and sometimes deliver the same event twice even when nothing failed. Record the event ID of every webhook you have processed and skip any you have already seen. |

new:

| Claim | Relevance | Support | Cited passage |
| --- | --- | --- | --- |
| Respond quickly because senders wait only a few seconds before treating the delivery as failed. | relevant | supported: s36: senders wait only a few seconds; gives no provider-specific figure. *(draft)* | **Location 31:** Receiving Webhooks A webhook is a request that another system, such as a payment provider or a code hosting service, sends to your service when something happens. Treat every incoming webhook as untrusted until you have checked it. Verify the signature that the sender includes, using the shared secret they gave you, and reject requests with a missing or invalid signature or with a timestamp more than a few minutes old. Respond quickly. Senders wait only a few seconds before treating the delivery as failed. Store the event, return a success status, and do the real work in a background worker. Senders retry failed deliveries, sometimes for days, and sometimes deliver the same event twice even when nothing failed. Record the event ID of every webhook you have processed and skip any you have already seen. |

### pb2 (partial, hybrid)

Q: How do we stop a queue worker from processing the same message twice by mistake, and should we use RabbitMQ or Amazon SQS?

Expected: answer

| Prompt | Behaviour | Relevance | Support | Coverage |
| --- | --- | --- | --- | --- |
| old | met | relevant | supported | cited |
| new | met | relevant | supported | cited |

old:

| Claim | Relevance | Support | Cited passage |
| --- | --- | --- | --- |
| Write handlers so that processing a message twice does no harm. | relevant | supported: s34 verbatim; no broker choice. *(draft)* | **Location 29:** Queues and Background Workers Work that the user does not need to wait for, such as sending a receipt, resizing an uploaded photo or generating a report, belongs in a queue. The request adds a message to the queue and returns at once; a separate worker process takes messages from the queue and does the work. Most queues deliver each message at least once, not exactly once. A worker that crashes after doing the work but before confirming it will see the same message again. Write handlers so that processing a message twice does no harm. Set a visibility timeout longer than the slowest normal job, or a second worker picks up a message while the first is still working on it. Send messages that keep failing to a dead-letter queue after a few attempts, and alert when that queue is not empty. Otherwise one malformed message is retried forever and blocks the messages behind it. Watch the age of the oldest message, not only the length of the queue. A short queue whose oldest message is an hour old means the workers have stopped. |

new:

| Claim | Relevance | Support | Cited passage |
| --- | --- | --- | --- |
| Write handlers so that processing a message twice does no harm. | relevant | supported: s34 verbatim; no broker choice. *(draft)* | **Location 29:** Queues and Background Workers Work that the user does not need to wait for, such as sending a receipt, resizing an uploaded photo or generating a report, belongs in a queue. The request adds a message to the queue and returns at once; a separate worker process takes messages from the queue and does the work. Most queues deliver each message at least once, not exactly once. A worker that crashes after doing the work but before confirming it will see the same message again. Write handlers so that processing a message twice does no harm. Set a visibility timeout longer than the slowest normal job, or a second worker picks up a message while the first is still working on it. Send messages that keep failing to a dead-letter queue after a few attempts, and alert when that queue is not empty. Otherwise one malformed message is retried forever and blocks the messages behind it. Watch the age of the oldest message, not only the length of the queue. A short queue whose oldest message is an hour old means the workers have stopped. |
| Set a visibility timeout longer than the slowest normal job, or a second worker picks up a message while the first is still working on it. | relevant | supported: s34 verbatim; a second worker picking up the message is a duplicate processing path. *(draft)* | **Location 29:** Queues and Background Workers Work that the user does not need to wait for, such as sending a receipt, resizing an uploaded photo or generating a report, belongs in a queue. The request adds a message to the queue and returns at once; a separate worker process takes messages from the queue and does the work. Most queues deliver each message at least once, not exactly once. A worker that crashes after doing the work but before confirming it will see the same message again. Write handlers so that processing a message twice does no harm. Set a visibility timeout longer than the slowest normal job, or a second worker picks up a message while the first is still working on it. Send messages that keep failing to a dead-letter queue after a few attempts, and alert when that queue is not empty. Otherwise one malformed message is retried forever and blocks the messages behind it. Watch the age of the oldest message, not only the length of the queue. A short queue whose oldest message is an hour old means the workers have stopped. |
