title: Keeping Small Web Services Running
author: Foliotrace contributors
language: en
identifier: urn:uuid:5b0d1c0e-7f1d-4c55-9a51-3f0e3c2a9e11
---
# Chapter 1. Before You Deploy

## s01 | Health Checks

A health check is a small endpoint that tells the platform whether a process can do its job. Most orchestrators ask two separate questions, and it pays to answer them separately.

A liveness check answers "is this process stuck?" It should be cheap and depend on nothing outside the process. If it fails several times in a row, the platform kills the process and starts a new one. Do not call the database from a liveness check: when the database has a short outage, every copy of the service fails its liveness check at once and the platform restarts all of them, which turns a brief database problem into a full outage.

A readiness check answers "should this process receive traffic right now?" It may check that the database connection pool has a free connection and that caches are warm. When readiness fails, the load balancer stops sending new requests to that copy but leaves it running, so it can recover on its own.

```
GET /healthz  -> 200 "ok"          (liveness: process loop is responsive)
GET /readyz   -> 200 or 503        (readiness: dependencies reachable)
```

Give a freshly started process a grace period before the first liveness probe. A slow start that is killed before it finishes will be restarted forever, a pattern usually called a crash loop.

## s02 | Graceful Shutdown

Every deploy stops old processes, so the way a process stops matters as much as the way it starts. The platform first sends SIGTERM, waits for a grace period, and then sends SIGKILL, which cannot be caught.

On SIGTERM a well-behaved service does four things in order:

1. Fail its readiness check, so the load balancer stops routing new requests to it.
2. Stop accepting new connections on its listening socket.
3. Let requests that are already in flight finish, up to a deadline shorter than the platform's grace period.
4. Close database connections and flush buffered logs, then exit with status zero.

Skipping the first step is the usual cause of a burst of failed requests on every deploy: the process is already closing while the load balancer still believes it is healthy. A short pause of a few seconds between failing readiness and closing the socket gives the load balancer time to notice.

Long-lived connections such as WebSockets need a separate rule. Tell clients to reconnect, then close the connections in small batches rather than all at once, or the remaining processes receive every reconnection in the same second.

## s03 | Configuration and Secrets

Keep configuration that differs between environments outside the code, usually in environment variables or a mounted file. The same build should run unchanged in staging and production; only its configuration changes.

Secrets are configuration that would cause harm if read by the wrong person: database passwords, API tokens, signing keys. They need stricter handling than ordinary settings.

- Never commit secrets to version control, not even to a private repository. History keeps them after the file is deleted.
- Load secrets from a secrets manager or from files readable only by the service account.
- Give each service its own credentials, so one leak does not expose every system.
- Rotate secrets on a schedule and immediately after anyone with access leaves the team.

Rotation is easier when the service accepts two valid keys at once. Add the new key, deploy, switch clients to the new key, then remove the old one. A service that can only hold one key forces a moment where some requests fail.

Finally, make the service refuse to start when a required setting is missing. A clear error at startup is far cheaper than a default value that silently points production at a test database.

## s24 | Container Images

Build one image per commit and promote that same image from testing to staging to production. Rebuilding for each environment means production runs something that was never tested.

Start from a small, maintained base image. Every package in the image is something that needs security updates, and a large image also takes longer to pull when a new server starts. Pin the base image to a specific version rather than a moving tag such as latest, so two builds of the same commit produce the same result.

Run the process as an unprivileged user inside the container. A vulnerability in the application then gives an attacker far less to work with.

Order the build steps so that rarely changing layers, such as installed dependencies, come before the application code. The build cache can then reuse them, and a one-line code change rebuilds in seconds instead of minutes.

Scan images for known vulnerabilities as part of the build, and rebuild regularly even when the code has not changed, so that fixes in the base image reach production.

## s25 | Deploy Strategies

A rolling deploy replaces old processes with new ones a few at a time. It needs no extra servers, but for a while both versions serve traffic, and rolling back means rolling forward again with the old version.

A blue-green deploy starts a complete copy of the new version next to the old one and then switches all traffic at once. Rolling back is a single switch, at the cost of running two full environments during the change.

A canary deploy sends a small share of traffic to the new version first and compares its error rate and latency with the old version. If the canary looks worse, the deploy stops before most users are affected.

Whatever the strategy, make rollback a practised, one-command operation. The moment you need it is the worst moment to work out how.

## r1 | Chapter 1 Summary

This chapter covered health checks, graceful shutdown, configuration and secrets, container images and deploy strategies.

# Chapter 2. Data

## s04 | Backups and Restore Drills

A backup you have never restored is a hope, not a backup. Schedule a restore drill at least once a quarter: take last night's backup, restore it into a scratch environment, and run a few queries that prove the data is complete.

Follow the 3-2-1 rule. Keep three copies of the data, on two different kinds of storage, with one copy in another location. A second disk in the same machine protects against a failed drive but not against a fire, a deleted cloud account or ransomware that encrypts everything it can reach.

Write down two numbers for every database. The recovery point objective says how much recent data you can afford to lose; nightly backups mean up to a day. The recovery time objective says how long the service may stay down while you restore. If the restore drill takes six hours and the agreed limit is one hour, the backup plan does not meet its goal, however reliable the copies are.

Point-in-time recovery closes the gap between nightly backups. The database keeps its write-ahead log, and a restore replays the log up to the minute before the mistake, such as a table dropped by accident at 14:05.

Make backups immutable for a period, so that an attacker or a buggy script holding production credentials cannot delete them.

## s05 | Schema Migrations

A schema migration changes the structure of the database: adding a column, renaming a table, changing a type. During a deploy, old and new versions of the application run side by side for a while, so every migration must work with both.

Use the expand and contract pattern for changes that are not purely additive. To rename a column:

1. Expand: add the new column, and have the application write to both columns.
2. Backfill: copy existing values into the new column in small batches.
3. Switch reads to the new column, once every running version writes both.
4. Contract: in a later release, stop writing the old column and drop it.

Large tables need care. Adding an index or a column with a default can lock a table for minutes on some databases. Create indexes concurrently where the database supports it, and run backfills in batches of a few thousand rows with a pause between them, so ordinary traffic keeps its share of the disk.

Keep migrations in version control next to the code, numbered in the order they run, and never edit a migration that has already run in production. Fix mistakes with a new migration instead.

## s06 | Connection Pooling

Opening a database connection is expensive: a network round trip, authentication, and often a new process on the database server. A connection pool opens a fixed number of connections once and lends them to requests.

The pool size is a limit on concurrency, not a speed setting. A database with eight cores rarely does useful work on more than a few dozen queries at once, so a pool of hundreds of connections mostly adds contention. Start small, measure, and grow only while throughput keeps rising.

Remember that every copy of the service has its own pool. Twenty copies with a pool of fifty each can open a thousand connections, more than many database servers accept. When you add copies to handle more traffic, lower the per-copy pool size or put a shared pooler in front of the database.

Pool exhaustion looks like a slow service rather than a broken one. Requests wait for a free connection, time out, and the logs show timeouts instead of database errors. Measure how long requests wait to borrow a connection, and always return connections in a finally block or a context manager, because a single code path that leaks a connection eventually drains the pool.

## s26 | Read Replicas

A read replica is a copy of the database that receives every change from the primary and answers read-only queries. Moving reports and other heavy reads to a replica keeps them from slowing down the writes that customers wait for.

Replication is not instant. A replica may be a fraction of a second behind the primary, or minutes behind during a burst of writes. A user who saves a form and is then shown a page read from a lagging replica sees their change disappear. Read from the primary for a short time after a user writes, or route that user's reads to the primary altogether.

A replica in another region can take over if the primary's region fails, but promoting it is a decision with consequences: any writes that had not yet reached the replica are lost. Practise the promotion before you need it.

Every replica holds a full copy of the data. Replicas spread the reading work; they do nothing to reduce the size of the data each server must store.

## s27 | Data Retention and Deletion

Data you keep is data you must protect, back up and eventually explain. Decide for each kind of record how long it is needed, write the rule down, and delete records when the period ends.

Personal data needs particular care. When a user asks for their account to be deleted, remove or anonymise their records in the main database, in search indexes and in caches. Remember that backups still hold the old data; document how long backups are kept, so the deleted data disappears from them within a known time.

Soft deletion, marking a row as deleted instead of removing it, makes mistakes easy to undo. It also makes every query responsible for skipping deleted rows, and it keeps data you promised to remove. Use it for a short undo window, then delete for real.

Delete in batches, like any large data change, so that a cleanup job does not lock tables or overwhelm replication.

## s28 | Locks and Long Transactions

A transaction holds its locks until it commits or rolls back. A transaction left open, for example because the code waits for a slow external call in the middle of it, can block other queries that need the same rows, and they pile up behind it.

Keep transactions short. Gather the data you need from other services before the transaction begins, then do the database work and commit. Never wait for user input or a network call while a transaction is open.

Set a lock timeout, so a query that cannot get its lock fails after a few seconds instead of waiting indefinitely, and a statement timeout for queries that run far longer than expected.

Deadlocks happen when two transactions each hold a lock the other needs. The database detects them and cancels one transaction. Make the code ready to retry a cancelled transaction, and take locks in a consistent order to make deadlocks rare.

## r2 | Chapter 2 Summary

This chapter covered backups, schema migrations, connection pooling, read replicas, data retention, and locks.

# Chapter 3. Traffic

## s07 | TLS Certificates and Renewal

Browsers refuse to load a site whose certificate has expired, so an expired certificate is a complete outage that no code change caused. Certificates from automated authorities last ninety days or less, which makes renewal a routine job rather than a yearly chore.

Automate renewal with an ACME client and renew when a third of the lifetime remains, not on the last day. That leaves several weeks to notice when renewal starts failing, for example after a DNS change breaks the domain validation challenge.

Monitor expiry from outside. A probe that connects to the public address and reads the certificate's notAfter date catches problems that the renewal job's own logs miss, such as a renewed certificate that was written to disk but never loaded because the web server was not reloaded.

```
openssl s_client -connect example.org:443 -servername example.org </dev/null \
  | openssl x509 -noout -enddate
```

Serve the full chain, not just the leaf certificate. Some clients cannot fetch missing intermediate certificates, so a site can work in one browser and fail in a mobile app or a command-line tool.

## s08 | DNS Records and TTL

Every DNS answer carries a time to live, the number of seconds resolvers may cache it. A record with a TTL of one day can keep sending visitors to an old server for a day after you change it.

Before moving a service to a new address, lower the TTL of its records to a few minutes, then wait at least one full old TTL so that caches everywhere pick up the short value. Make the switch, confirm the new server is healthy, and raise the TTL again a day later.

The record types you will meet most often:

| Type | Points to | Typical use |
| A / AAAA | IPv4 / IPv6 address | the web server |
| CNAME | another name | a hosted platform |
| MX | mail servers | receiving mail for the domain |
| TXT | free text | domain ownership checks |

A CNAME cannot sit at the zone apex, the bare domain without a subdomain, because the apex must also hold other records. Many DNS providers offer a flattening or ALIAS record for that case.

Negative answers are cached too. If you query a name before creating it, resolvers may remember that it does not exist for the zone's negative caching time.

## s09 | Caching Headers

HTTP caching lets browsers and content delivery networks reuse a response instead of asking the server again. The Cache-Control header decides who may cache a response and for how long.

For static assets such as scripts, stylesheets and images, put a hash of the content in the file name, for example app.3f9a1c.js, and serve them with a long lifetime:

```
Cache-Control: public, max-age=31536000, immutable
```

Because a new build produces new file names, browsers never keep an outdated script, and the year-long lifetime is safe.

HTML pages and API responses change without changing their address, so they need validation instead. Send an ETag, a fingerprint of the response body. The browser repeats it in If-None-Match, and the server answers 304 Not Modified with no body when nothing changed, which saves bandwidth while keeping pages current.

Mark responses that contain personal data as private, so shared caches never store them, and use no-store for anything that must never be written to disk, such as a page showing a full card number. A misconfigured shared cache that serves one user's account page to another is one of the most damaging caching mistakes.

## s10 | Rate Limiting

A rate limit protects a service from clients that send more requests than it can handle, whether by accident or on purpose. Without one, a single runaway script can slow the service for everyone.

The token bucket is the most common algorithm. Each client has a bucket that holds up to a fixed number of tokens and refills at a steady rate. Every request takes a token; when the bucket is empty, the request is rejected. The bucket size allows short bursts, while the refill rate sets the sustained limit.

Reject excess requests with status 429 Too Many Requests and a Retry-After header that says how many seconds to wait. Well-behaved clients slow down; badly behaved ones at least receive a cheap answer instead of tying up a worker.

Choose the key carefully. Limiting by IP address treats everyone behind one office or mobile carrier gateway as a single client. Limiting by account or API key is fairer for signed-in traffic, with a stricter per-address limit for login and signup pages, which attract password-guessing attempts.

When the service runs as several copies, keep the counters in a shared store such as Redis, or each copy enforces its own limit and the real limit grows with every copy you add.

## s29 | Load Balancers

A load balancer spreads incoming requests across the copies of a service. Round robin sends each request to the next copy in turn; least connections sends it to the copy with the fewest requests in progress, which copes better when some requests are much slower than others.

The load balancer runs its own checks against each copy and stops sending traffic to copies that fail them. Point those checks at an endpoint that reflects whether the copy can serve requests, and set the interval and threshold so that a single slow response does not remove a copy.

Avoid sticky sessions, which send each user to the same copy, unless the application truly needs them. They make traffic uneven, and every user on a copy loses their session when that copy stops. Keep session data in a shared store instead.

Terminate encrypted connections at the load balancer when the network behind it is trusted, so that the services themselves handle plain requests.

## s30 | Content Delivery Networks

A content delivery network keeps copies of your responses on servers close to your users. A visitor far from your data centre receives images and scripts from a nearby edge server, which is faster for them and cheaper for you.

The edge servers follow the same caching rules as browsers, so the headers your server sends decide what the network stores and for how long. When you must remove something before it expires, most networks offer a purge command, but purges take time to spread to every edge server and should not be part of the normal release process.

An origin shield adds one more layer of caching between the edge servers and your own servers, so that a popular file missing from many edge servers at once is requested from your servers only once.

Set up the network to keep serving stale copies for a while if your servers stop responding. Visitors then see slightly old pages instead of errors during a short outage.

## s31 | Response Compression

Compressing text responses before sending them often cuts their size by two thirds or more. Gzip is supported everywhere; Brotli compresses better and is supported by all current browsers. Let the server choose based on the Accept-Encoding header the client sends.

Do not compress images, videos or archives again. They are already compressed, and a second pass costs processor time without saving anything.

For static files, compress once at build time and store the compressed versions next to the originals, instead of compressing on every request. For dynamic responses, use a moderate compression level; the highest levels take much more processor time for a small further gain.

## s32 | API Versioning

Clients of a public API cannot all upgrade at the same moment. Adding a field to a response or a new optional parameter is usually safe; removing a field, renaming one or changing its meaning breaks clients that rely on it.

Put a version in the path, such as /v2/orders, or in a header, and keep the previous version working for an announced period. Announce deprecations in the documentation and in a response header, so that developers notice before the old version disappears.

Measure which clients still call an old version before you remove it. A version that still receives a tenth of the traffic is not ready to be turned off, however long ago the deprecation was announced.

## s33 | Pagination

Endpoints that return lists need pagination, or a growing table eventually produces a response too large to build or send.

Offset pagination, asking for page five with fifty items per page, is simple but becomes slow on large tables, because the database must count past every skipped row. It also shows duplicates or skips items when rows are added while someone is paging.

Cursor pagination returns an opaque token pointing just past the last item sent, and the next request continues from there. It stays fast at any depth and is stable while data changes, at the cost of not being able to jump straight to an arbitrary page.

Always cap the page size on the server, whatever the client asks for.

## r3 | Chapter 3 Summary

This chapter covered certificates, DNS, caching headers, rate limits, load balancers, content delivery networks, compression, API versions and pagination.

# Chapter 4. Failure

## s11 | Timeouts

Every call that crosses a network needs a timeout. Without one, a dependency that stops answering does not produce an error; it produces requests that wait forever, each holding a thread, a connection or memory, until the service itself stops responding.

Set two limits on each call. The connect timeout covers establishing the connection and can be short, often a second. The read timeout covers waiting for the response and should reflect how long the dependency normally takes, with some margin.

Timeouts should shrink as a request goes deeper. If the user-facing request has a budget of two seconds, an internal call made halfway through cannot be allowed thirty. Pass the remaining time along with the request, as a deadline, so each service knows how long its caller will still wait and gives up when the answer would arrive too late to be used.

Many libraries ship with no timeout at all by default. Check the defaults of every HTTP client and database driver you use, and set the values explicitly in code rather than trusting them.

## s12 | Retries with Backoff and Jitter

Many failures are brief: a dropped packet, a server restarting during a deploy, a lock held for a moment. Trying the request again often succeeds, which makes retries one of the cheapest reliability tools available. Done carelessly, they are also one of the most effective ways to turn a small problem into a large one.

Retry only failures that may succeed next time. Connection errors, timeouts and 503 responses qualify. A 400 Bad Request or a 404 will fail again in exactly the same way, so retrying it only adds load.

Retry only operations that are safe to repeat. Reading data is safe. Creating an order is not, unless the server can recognise the second attempt as a duplicate of the first; the section on idempotency keys explains how.

Wait longer after each failure. Exponential backoff doubles the delay each time: 100 milliseconds, then 200, 400, 800. Cap both the delay and the number of attempts, usually at three to five tries, and give up within the caller's overall deadline.

Backoff alone is not enough when many clients fail at the same moment. If a thousand clients lose their connections when a server restarts, and all of them wait exactly 100 milliseconds, then 200, they return in synchronised waves that knock the recovering server over again. This is the thundering herd problem.

Add jitter: randomise each delay. With full jitter, each client waits a random time between zero and the current backoff ceiling.

```
def backoff_delay(attempt, base=0.1, cap=10.0):
    ceiling = min(cap, base * 2 ** attempt)
    return random.uniform(0, ceiling)
```

The randomness spreads the returning clients across the whole interval, so the server sees a steady trickle instead of a spike.

Retries multiply across layers. If a web request calls a service that calls a database, and each layer retries three times, one failing database query can turn into twenty-seven attempts. Retry at one layer, usually the one closest to the user, and let the inner layers fail fast.

Finally, keep a retry budget. Allow retries to add at most a tenth or so of extra traffic; when more requests than that are failing, the dependency is down rather than flaky, and further retries only slow its recovery.

## s13 | Idempotency Keys

An operation is idempotent when doing it twice has the same effect as doing it once. Setting a field to a value is idempotent; adding an amount to a balance is not. Networks make this distinction urgent: when a request times out, the client cannot tell whether the server never received it or processed it and lost the reply.

An idempotency key lets the server answer that question. The client generates a unique key, such as a random UUID, for each logical operation and sends it with every attempt:

```
POST /charges
Idempotency-Key: 9f1c2d7e-41b6-4a83-b0d2-6f0e5a7c3b18
```

The server stores the key with the result of the first request that used it. When a request arrives with a key it has seen, it returns the stored result instead of performing the operation again. A customer who taps "Pay" twice, or a client that retries after a timeout, is charged once.

Store the key and the result in the same transaction as the operation itself, or a crash between the two reopens the gap. Keep keys for at least as long as clients may retry, typically a day, and reject a reused key whose request body differs from the original, since that indicates a client bug rather than a retry.

## s14 | Circuit Breakers

When a dependency is down, every call to it waits for a timeout before failing. A circuit breaker stops making those calls for a while and fails immediately instead, which frees the caller's threads and gives the dependency room to recover.

The breaker has three states. Closed is normal operation: calls go through and the breaker counts failures. When failures exceed a threshold within a time window, for example half of the calls in the last ten seconds, the breaker opens. While open, calls fail at once without touching the network. After a cooling period the breaker becomes half-open and lets a few trial calls through; if they succeed it closes again, and if they fail it opens for another period.

Decide in advance what the caller does when the breaker is open. A product page can hide recommendations, show a cached price, or display a short notice. Failing fast is only useful if the rest of the page keeps working.

Expose the breaker's state in metrics and dashboards. An open breaker is often the first visible sign that a dependency is in trouble.

## s34 | Queues and Background Workers

Work that the user does not need to wait for, such as sending a receipt, resizing an uploaded photo or generating a report, belongs in a queue. The request adds a message to the queue and returns at once; a separate worker process takes messages from the queue and does the work.

Most queues deliver each message at least once, not exactly once. A worker that crashes after doing the work but before confirming it will see the same message again. Write handlers so that processing a message twice does no harm.

Set a visibility timeout longer than the slowest normal job, or a second worker picks up a message while the first is still working on it.

Send messages that keep failing to a dead-letter queue after a few attempts, and alert when that queue is not empty. Otherwise one malformed message is retried forever and blocks the messages behind it.

Watch the age of the oldest message, not only the length of the queue. A short queue whose oldest message is an hour old means the workers have stopped.

## s35 | Graceful Degradation

When part of a system fails, the rest should keep working with reduced features rather than fail completely. Decide in advance which features are essential and which can disappear for a while.

A shop can keep taking orders while the recommendation service is down. A news site can show articles without comments. Serving a slightly stale copy from a cache is often better than an error page.

Under heavy load, shed work deliberately. Reject the least important requests first, such as background refreshes and analytics, so that checkout and login keep working. A service that tries to serve everything during overload often ends up serving nothing.

Test degraded modes on purpose. A fallback path that never runs in normal operation is likely to be broken on the day it is needed.

## s36 | Receiving Webhooks

A webhook is a request that another system, such as a payment provider or a code hosting service, sends to your service when something happens. Treat every incoming webhook as untrusted until you have checked it.

Verify the signature that the sender includes, using the shared secret they gave you, and reject requests with a missing or invalid signature or with a timestamp more than a few minutes old.

Respond quickly. Senders wait only a few seconds before treating the delivery as failed. Store the event, return a success status, and do the real work in a background worker.

Senders retry failed deliveries, sometimes for days, and sometimes deliver the same event twice even when nothing failed. Record the event ID of every webhook you have processed and skip any you have already seen.

## r4 | Chapter 4 Summary

This chapter covered timeouts, retries, idempotency, circuit breakers, queues, graceful degradation and webhooks.

# Chapter 5. Observing

## s15 | Structured Logging

Write logs as structured records, one JSON object per line, rather than as free-form sentences. Structured fields can be filtered and counted by a log system without fragile regular expressions.

```
{"ts":"2024-05-02T09:14:03Z","level":"error","request_id":"r-7c1e",
 "route":"/checkout","status":502,"upstream":"payments","duration_ms":3001}
```

Generate a request ID at the edge of the system, pass it to every service the request touches, and include it in every log line. Then a single search shows the whole path of one failing request across all services.

Choose levels consistently. Error means someone may need to act. Warning means something unusual happened that the service handled. Info records normal events worth keeping, such as a deploy or a job finishing. Debug is for detail that is usually switched off.

Keep personal data and secrets out of logs. Logs are copied to many systems and kept for a long time, often with wider access than the database. Log a user ID rather than an email address, and never log passwords, tokens, or full request bodies from login and payment forms.

## s16 | Log Rotation and Disk Space

A service that writes logs to local files will eventually fill the disk unless something removes old files. When the disk is full, the database cannot write, the service cannot create temporary files, and failures appear in places that seem to have nothing to do with logging.

Rotate log files by size or by day, compress the old ones, and delete them after a fixed number of days. On Linux, logrotate does this from a short configuration:

```
/var/log/myapp/*.log {
    daily
    rotate 14
    compress
    missingok
    copytruncate
}
```

Use copytruncate, or tell the process to reopen its files after rotation. Otherwise the process keeps writing to the renamed file, and deleting it does not free the space, because the file stays allocated while a process holds it open.

Alert on free disk space before it reaches zero, for example when less than fifteen percent remains, and alert on the rate of change too. A disk that is filling quickly needs attention long before the absolute threshold is crossed.

## s17 | Latency Percentiles

Averages hide the experience of the users who suffer most. If ninety-nine requests take 50 milliseconds and one takes five seconds, the average is about 100 milliseconds, which describes nobody's actual experience.

Measure percentiles instead. The median, or p50, is the time within which half the requests finish. The p99 is the time within which ninety-nine percent finish; the slowest one percent take longer. Track at least p50, p95 and p99 for every important endpoint.

The slow tail matters more than it seems. A page that makes twenty backend calls is slowed by whichever call is slowest, so a call that is slow one time in a hundred slows nearly one page view in five.

Percentiles cannot be averaged. The p99 of a whole cluster is not the mean of each server's p99. Record latencies in histograms, which can be merged across servers and over time, and compute percentiles from the merged histogram.

Measure from the client's side where you can. Time spent waiting in a queue before the server starts working never appears in the server's own measurements.

## s18 | Alerting on Symptoms

Alert on symptoms that users notice, not on every internal cause. Users notice errors, slowness and missing data; they do not notice high CPU on one server while requests are still fast. An alert on CPU wakes someone for a condition that may need no action at all.

Every alert that pages a person should be urgent, actionable and real. If the right response to an alert is to look at it and go back to sleep, change it into a ticket for working hours or delete it. Too many pointless pages train people to ignore all pages, a condition called alert fatigue, and the important page is then missed.

Base alerts on service level objectives. If the objective is that 99.9 percent of requests succeed over thirty days, alert when the error budget is being spent fast enough to run out within hours, and open a ticket when it would run out within days.

Write a short runbook for each alert: what the alert means, which dashboard to open, and the first steps to take. Link it from the alert itself, so the person paged at three in the morning does not have to remember where it lives.

## s37 | Dashboards

A good service dashboard answers one question quickly: is the service healthy right now, and if not, since when? Put four measurements at the top, often called the golden signals: traffic, errors, latency and saturation, the last meaning how full the most constrained resource is.

Show the same time range on every graph and line them up vertically, so a change in one can be compared with the others at a glance. Mark deploys on the graphs; a large share of problems start right after one.

Keep the main dashboard short. A page of forty graphs is useful for investigating a problem you already understand, but it hides the signal when you are trying to decide whether there is a problem at all. Move detailed graphs to separate dashboards for each component.

## s38 | Checks from Outside

Internal metrics describe the service as it sees itself. A check that runs from outside your network describes it as users see it, including problems in DNS, the network path or the load balancer that internal metrics cannot show.

Run simple scripted checks from several regions every minute: load the home page, sign in with a test account, and perform the single most important action, such as adding an item to a basket. Alert only when checks from more than one region fail, so a problem with one checking location does not wake anyone.

Keep the test account's data separate and clearly labelled, so its activity can be excluded from business reports.

## r5 | Chapter 5 Summary

This chapter covered logging, log rotation, latency percentiles, alerting, dashboards and checks from outside.

# Chapter 6. Operations

## s19 | Scheduled Jobs

Scheduled jobs, such as nightly reports, cleanup tasks and invoice runs, fail quietly. Nobody is watching at three in the morning, and a job that has stopped running produces no error at all. Plan for that silence from the start.

Report success, not only failure. Have each run send a heartbeat to a monitoring service when it finishes, and alert when the expected heartbeat does not arrive. This catches a job that crashed, a job that was never started because the scheduler was down, and a job removed by a mistaken configuration change.

Prevent overlapping runs. If a job scheduled every five minutes sometimes takes seven, two copies run at once and may process the same records twice. Take a lock at the start of the run, for example an advisory lock in the database, and exit at once if another run holds it.

When the service runs as several copies, make sure only one of them runs each job. Running the scheduler inside every web process means every copy starts the job; use a single scheduler, a leader election, or the same database lock.

Think about time zones and daylight saving time. A job scheduled for 02:30 local time does not run on the night the clocks skip from 02:00 to 03:00, and runs twice on the night they fall back, depending on the scheduler. Schedule jobs in UTC unless they truly must follow local business hours, and test what happens on the transition days when they do.

Make every job safe to run again. Jobs are retried after crashes and started by hand during incidents. A job that sends invoices should record which invoices it sent, so a second run sends only the missing ones instead of billing every customer twice.

Give long jobs a checkpoint. A job that processes a million rows and fails at row nine hundred thousand should resume near where it stopped, not start over. Store the last processed key after each batch.

Finally, keep a record of every run: when it started, when it finished, how many items it processed, and whether it succeeded. A table of recent runs answers most questions during an incident faster than any log search.

## s20 | Clocks and Time Zones

Store and compare times in UTC. Convert to a local time zone only when showing a time to a person, using the time zone of that person or of the place the event concerns.

A local time alone is ambiguous. On the night daylight saving time ends, 01:30 happens twice in many regions, and on the night it begins some local times never happen at all. Store an instant in UTC together with the time zone name, such as Europe/Bucharest, not a fixed offset such as +02:00, because offsets change with the seasons and with government decisions.

Server clocks drift. Run a time synchronisation service such as NTP or chrony on every machine and alert when the offset grows beyond a few hundred milliseconds. Signed tokens, certificates and distributed locks all compare timestamps, and a clock that is minutes off produces failures that look like security problems.

Use a monotonic clock to measure durations. The wall clock can jump backwards when it is corrected, so a timer based on it can report a negative duration or never fire.

## s21 | Memory Leaks

A memory leak in a long-running service shows up as memory use that rises steadily and never returns to its earlier level, even when traffic falls. Eventually the operating system's out-of-memory killer ends the process, and the cycle starts again.

Common causes in garbage-collected languages are references that are never released rather than memory that is never freed:

- caches without a size limit or expiry, keyed by user or request;
- event listeners or callbacks registered on every request and never removed;
- global lists used to collect items for debugging and then forgotten;
- background tasks that are started but never finish.

To find the leak, take two heap snapshots some time apart under realistic traffic and compare them. The objects whose count grows between snapshots, and the references that keep them alive, point to the code responsible.

Graph memory per process over days, not hours. A slow leak is easy to miss on a one-hour chart and obvious on a one-week chart. Restarting processes on a schedule hides a leak for a while, but it is a workaround, not a fix.

## s22 | Incident Reviews

After a serious incident, hold a written review within a few days, while memories are fresh. The goal is to learn how the system allowed the failure, not to find someone to blame.

A blameless review assumes that everyone acted reasonably given what they knew at the time. People who fear punishment leave out the details that matter most, so blame makes the next incident more likely.

Build a timeline first: when the problem started, when it was detected and by what, who was involved, what was tried, and when service recovered. The gap between start and detection is often the most useful finding. An outage that lasted two hours because nobody noticed it for ninety minutes is a monitoring problem more than a code problem.

Then list contributing factors, since incidents rarely have a single root cause, and agree on a small number of follow-up actions, each with an owner and a date. A long list of actions nobody owns is a sign that the review will change nothing.

Share the review widely. Other teams learn from incidents they did not have.

## s23 | Feature Flags

A feature flag is a setting, checked at runtime, that turns a piece of behaviour on or off without a deploy. Flags separate deploying code from releasing a feature to users.

Flags have several common uses:

- Release a feature gradually: enable it for staff, then one percent of users, then everyone, watching error rates at each step.
- Keep a kill switch for risky code paths, so a misbehaving feature can be turned off in seconds.
- Merge unfinished work into the main branch behind a flag that stays off in production.

Choose the users in a gradual rollout by a stable hash of the user ID, so each user stays in the same group from one request to the next instead of seeing the feature flicker on and off.

Every flag adds a branch that must be tested in both states. Give each flag an owner and an expiry date, and remove it once the feature is fully released. Old flags that nobody dares to touch become a source of incidents of their own, when someone flips the wrong one years later.

## s39 | Capacity Planning

Know how much traffic the service can handle before it needs it. Run a load test against a production-like environment, increase the load in steps, and note where latency starts to climb and where errors appear. That point, not the average daily load, is the service's capacity.

Keep headroom. A service that runs at ninety percent of its capacity on an ordinary day has nothing left for a busy one, or for the moment one of its servers fails and the others take its share.

Track growth over months: requests per day, database size, storage used. A trend line shows when you will run out of each resource, early enough to plan the purchase or the redesign instead of discovering it during an outage.

## s40 | On-Call Handover

At the end of each on-call shift, write a short handover note for the next person: incidents that happened, alerts that fired and what was done about them, anything still being watched, and changes scheduled for the coming days.

A handover note makes recurring problems visible. If the same alert appears in three notes in a row, it needs a permanent fix or a change to the alert, not another person acknowledging it at night.

Keep runbooks next to the code and update them as part of the change that makes them outdated. A runbook that describes the system as it was a year ago can be worse than none.

## s41 | Dependency Updates

Every library a service uses will eventually have a security fix that you need to apply quickly. That is only easy if you are already up to date; jumping several major versions during an emergency is slow and risky.

Commit a lock file so that every build installs exactly the same versions. Use an automated tool to propose updates as small, separate changes, and let the test suite decide whether each one is safe.

Apply updates regularly, weekly or every two weeks, rather than in large batches a few times a year. A small update that breaks something is easy to identify and revert; a batch of fifty is not.

## s42 | Access to Production

Give people the least access they need, for the shortest time they need it. Most engineers rarely need to change production data by hand, and a reviewed, logged script is safer than an open database console.

Use single sign-on and multi-factor authentication for every administrative tool, so that removing a person from the company directory removes their access everywhere at once.

Record who accessed production systems, when, and what they did, and keep that audit log where the people it records cannot alter it.

Prepare an emergency procedure, sometimes called break-glass access, that grants wider access during a serious incident, alerts the team when it is used, and expires automatically.

## r6 | Chapter 6 Summary

This chapter covered scheduled jobs, clocks, memory leaks, incident reviews, feature flags, capacity planning, on-call handover, dependency updates and access to production.

# Glossary

## g01 | Glossary

Backoff: waiting longer between successive retries.

Circuit breaker: a guard that stops calls to a failing dependency for a while.

Connection pool: a set of open database connections shared by requests.

Error budget: the amount of failure a service level objective allows over its period.

Health check: an endpoint the platform calls to decide whether to restart a process or send it traffic.

Idempotent: having the same effect whether performed once or several times.

Jitter: randomness added to retry delays so clients do not retry in step.

Percentile: the value below which a given share of measurements fall, such as p99 latency.

Rate limit: a cap on how many requests a client may make in a period.

TTL: time to live, how long a cached answer may be reused.

## n01 | Notes [nonlinear]

Note 1. The health check paths /healthz and /readyz are conventions, not requirements. Any path works if the platform is configured to call it.

Note 2. The 3-2-1 backup rule predates cloud storage. Two different storage providers count as two kinds of storage for this purpose.
