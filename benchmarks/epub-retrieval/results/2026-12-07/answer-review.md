# Answer review

## bm25

### s01-reader [reader] cited
Q: The platform keeps restarting all my app instances whenever the database blips. What am I doing wrong?
Expected locations: [[1]]; in evidence: [True]
Evidence: #1 loc 1 (s01), #2 loc 51 (g01), #3 loc 3 (s03), #4 loc 25 (s12), #5 loc 2 (s02)
- CLAIM [1]: Do not call the database from a liveness check because when the database has a short outage, every copy of the service fails its liveness check at once and the platform restarts all of them, which turns a brief database problem into a full outage.
    > loc 1 (s01): Chapter 1. Before You Deploy Health Checks A health check is a small endpoint that tells the platform whether a process can do its job. Most orchestrators ask two separate questions, and it pays to answer them separately. A liveness check answers "is this process stuck?" It should be cheap and depend on nothing outside the process. If it fails several times in a row, the platform kills the process and starts a new one. Do not call the database from a liveness check: when the database has a short outage, every copy of the service fails its liveness check at once and the platform restarts all of them, which turns a brief database problem into a full outage. A readiness check answers "should th

### s02-reader [reader] cited
Q: Users see a burst of failed requests every time we release a new version. How do I stop that?
Expected locations: [[2]]; in evidence: [True]
Evidence: #1 loc 8 (s05), #2 loc 5 (s25), #3 loc 2 (s02), #4 loc 45 (s23), #5 loc 10 (s26)
- CLAIM [2]: On SIGTERM, fail your readiness check so the load balancer stops routing new requests to it.
    > loc 2 (s02): Graceful Shutdown Every deploy stops old processes, so the way a process stops matters as much as the way it starts. The platform first sends SIGTERM, waits for a grace period, and then sends SIGKILL, which cannot be caught. On SIGTERM a well-behaved service does four things in order: 1. Fail its readiness check, so the load balancer stops routing new requests to it. 2. Stop accepting new connections on its listening socket. 3. Let requests that are already in flight finish, up to a deadline shorter than the platform's grace period. 4. Close database connections and flush buffered logs, then exit with status zero. Skipping the first step is the usual cause of a burst of failed requests on ev

### s04-reader [reader] cited elsewhere
Q: How can I be confident that my saved copies of the data will actually work when I need them?
Expected locations: [[7]]; in evidence: [False]
Evidence: #1 loc 18 (s29), #2 loc 10 (s26), #3 loc 11 (s27), #4 loc 12 (s28), #5 loc 20 (s31)
- CLAIM [10]: Promote a replica in another region to take over if the primary's region fails, but practice this promotion beforehand because any writes that had not yet reached the replica are lost.
    > loc 10 (s26): Read Replicas A read replica is a copy of the database that receives every change from the primary and answers read-only queries. Moving reports and other heavy reads to a replica keeps them from slowing down the writes that customers wait for. Replication is not instant. A replica may be a fraction of a second behind the primary, or minutes behind during a burst of writes. A user who saves a form and is then shown a page read from a lagging replica sees their change disappear. Read from the primary for a short time after a user writes, or route that user's reads to the primary altogether. A replica in another region can take over if the primary's region fails, but promoting it is a decision

### s05-reader [reader] cited
Q: How can I change the database table layout without breaking the old version of the app that is still running?
Expected locations: [[8]]; in evidence: [True]
Evidence: #1 loc 21 (s32), #2 loc 5 (s25), #3 loc 8 (s05), #4 loc 22 (s33), #5 loc 41 (s19)
- CLAIM [8]: Use the expand and contract pattern for changes that are not purely additive, which involves adding a new column while having the application write to both columns, backfilling existing values into the new column in small batches, switching reads to the new column once every running version writes both, and finally stopping writing to the old column and dropping it.
    > loc 8 (s05): Schema Migrations A schema migration changes the structure of the database: adding a column, renaming a table, changing a type. During a deploy, old and new versions of the application run side by side for a while, so every migration must work with both. Use the expand and contract pattern for changes that are not purely additive. To rename a column: 1. Expand: add the new column, and have the application write to both columns. 2. Backfill: copy existing values into the new column in small batches. 3. Switch reads to the new column, once every running version writes both. 4. Contract: in a later release, stop writing the old column and drop it. Large tables need care. Adding an index or a co

### s06-reader [reader] cited
Q: After we added more app servers, the database started refusing new clients. Why?
Expected locations: [[9]]; in evidence: [True]
Evidence: #1 loc 3 (s03), #2 loc 9 (s06), #3 loc 14 (s07), #4 loc 21 (s32), #5 loc 35 (s17)
- CLAIM [9]: Every copy of the service has its own pool, so adding copies increases the total number of open connections which can exceed the database server's limit.
    > loc 9 (s06): Connection Pooling Opening a database connection is expensive: a network round trip, authentication, and often a new process on the database server. A connection pool opens a fixed number of connections once and lends them to requests. The pool size is a limit on concurrency, not a speed setting. A database with eight cores rarely does useful work on more than a few dozen queries at once, so a pool of hundreds of connections mostly adds contention. Start small, measure, and grow only while throughput keeps rising. Remember that every copy of the service has its own pool. Twenty copies with a pool of fifty each can open a thousand connections, more than many database servers accept. When you

### s07-reader [reader] cited elsewhere
Q: Visitors get a security warning saying our site isn't safe anymore, even though we didn't change anything. What happened?
Expected locations: [[14]]; in evidence: [False]
Evidence: #1 loc 47 (s40), #2 loc 48 (s41), #3 loc 12 (s28), #4 loc 33 (s15), #5 loc 1 (s01)
- CLAIM [33]: Keep personal data and secrets out of logs; never log passwords, tokens, or full request bodies from login and payment forms.
    > loc 33 (s15): Chapter 5. Observing Structured Logging Write logs as structured records, one JSON object per line, rather than as free-form sentences. Structured fields can be filtered and counted by a log system without fragile regular expressions. {"ts":"2024-05-02T09:14:03Z","level":"error","request_id":"r-7c1e", "route":"/checkout","status":502,"upstream":"payments","duration_ms":3001} Generate a request ID at the edge of the system, pass it to every service the request touches, and include it in every log line. Then a single search shows the whole path of one failing request across all services. Choose levels consistently. Error means someone may need to act. Warning means something unusual happened t

### s08-reader [reader] cited
Q: We moved to a new server but some visitors still reach the old one hours later. How do we avoid this next time?
Expected locations: [[15]]; in evidence: [True]
Evidence: #1 loc 15 (s08), #2 loc 5 (s25), #3 loc 43 (s21), #4 loc 4 (s24), #5 loc 3 (s03)
- CLAIM [15]: Lower the TTL of DNS records to a few minutes before moving a service, wait at least one full old TTL for caches to pick up the short value, then make the switch and raise the TTL again a day later.
    > loc 15 (s08): DNS Records and TTL Every DNS answer carries a time to live, the number of seconds resolvers may cache it. A record with a TTL of one day can keep sending visitors to an old server for a day after you change it. Before moving a service to a new address, lower the TTL of its records to a few minutes, then wait at least one full old TTL so that caches everywhere pick up the short value. Make the switch, confirm the new server is healthy, and raise the TTL again a day later. The record types you will meet most often: Type | Points to | Typical use A / AAAA | IPv4 / IPv6 address | the web server CNAME | another name | a hosted platform MX | mail servers | receiving mail for the domain TXT | free

### s10-reader [reader] cited
Q: One customer's script is flooding us with calls and slowing everyone else down. How do I cap it?
Expected locations: [[17]]; in evidence: [True]
Evidence: #1 loc 10 (s26), #2 loc 35 (s17), #3 loc 17 (s10), #4 loc 28 (s14), #5 loc 26 (s12)
- CLAIM [17]: Reject excess requests with status 429 Too Many Requests and a Retry-After header that says how many seconds to wait.
    > loc 17 (s10): Rate Limiting A rate limit protects a service from clients that send more requests than it can handle, whether by accident or on purpose. Without one, a single runaway script can slow the service for everyone. The token bucket is the most common algorithm. Each client has a bucket that holds up to a fixed number of tokens and refills at a steady rate. Every request takes a token; when the bucket is empty, the request is rejected. The bucket size allows short bursts, while the refill rate sets the sustained limit. Reject excess requests with status 429 Too Many Requests and a Retry-After header that says how many seconds to wait. Well-behaved clients slow down; badly behaved ones at least rec

### s11-reader [reader] cited
Q: When a service we depend on hangs, our whole app freezes instead of showing an error. Why?
Expected locations: [[24]]; in evidence: [True]
Evidence: #1 loc 33 (s15), #2 loc 25 (s12), #3 loc 9 (s06), #4 loc 16 (s09), #5 loc 24 (s11)
- CLAIM [24]: Without a timeout, a dependency that stops answering does not produce an error; it produces requests that wait forever, each holding a thread, a connection or memory, until the service itself stops responding.
    > loc 24 (s11): Chapter 4. Failure Timeouts Every call that crosses a network needs a timeout. Without one, a dependency that stops answering does not produce an error; it produces requests that wait forever, each holding a thread, a connection or memory, until the service itself stops responding. Set two limits on each call. The connect timeout covers establishing the connection and can be short, often a second. The read timeout covers waiting for the response and should reflect how long the dependency normally takes, with some margin. Timeouts should shrink as a request goes deeper. If the user-facing request has a budget of two seconds, an internal call made halfway through cannot be allowed thirty. Pass

### s12-reader [reader] cited
Q: After an outage, all our clients reconnect at the same instant and knock the server over again. How do I prevent that?
Expected locations: [[25, 26]]; in evidence: [True]
Evidence: #1 loc 25 (s12), #2 loc 2 (s02), #3 loc 27 (s13), #4 loc 20 (s31), #5 loc 46 (s39)
- CLAIM [25]: Add jitter: randomise each delay. With full jitter, each client waits a random time between zero and the current backoff ceiling.
    > loc 25 (s12): Retry only operations that are safe to repeat. Reading data is safe. Creating an order is not, unless the server can recognise the second attempt as a duplicate of the first; the section on idempotency keys explains how. Wait longer after each failure. Exponential backoff doubles the delay each time: 100 milliseconds, then 200, 400, 800. Cap both the delay and the number of attempts, usually at three to five tries, and give up within the caller's overall deadline. Backoff alone is not enough when many clients fail at the same moment. If a thousand clients lose their connections when a server restarts, and all of them wait exactly 100 milliseconds, then 200, they return in synchronised waves

### s13-reader [reader] cited
Q: A customer was billed twice after pressing the pay button again when the page seemed stuck. How do we make sure it only happens once?
Expected locations: [[27]]; in evidence: [True]
Evidence: #1 loc 40 (s19), #2 loc 27 (s13), #3 loc 29 (s34), #4 loc 35 (s17), #5 loc 1 (s01)
- CLAIM [27]: Use an idempotency key, such as a random UUID, for each logical operation and send it with every attempt so the server returns the stored result instead of performing the operation again.
    > loc 27 (s13): Idempotency Keys An operation is idempotent when doing it twice has the same effect as doing it once. Setting a field to a value is idempotent; adding an amount to a balance is not. Networks make this distinction urgent: when a request times out, the client cannot tell whether the server never received it or processed it and lost the reply. An idempotency key lets the server answer that question. The client generates a unique key, such as a random UUID, for each logical operation and sends it with every attempt: POST /charges Idempotency-Key: 9f1c2d7e-41b6-4a83-b0d2-6f0e5a7c3b18 The server stores the key with the result of the first request that used it. When a request arrives with a key it

### s15-reader [reader] cited
Q: How can I trace one user's failed request as it passes through several of our services?
Expected locations: [[33]]; in evidence: [True]
Evidence: #1 loc 33 (s15), #2 loc 24 (s11), #3 loc 16 (s09), #4 loc 28 (s14), #5 loc 10 (s26)
- CLAIM [33]: Generate a request ID at the edge of the system, pass it to every service the request touches, and include it in every log line so that a single search shows the whole path of one failing request across all services.
    > loc 33 (s15): Chapter 5. Observing Structured Logging Write logs as structured records, one JSON object per line, rather than as free-form sentences. Structured fields can be filtered and counted by a log system without fragile regular expressions. {"ts":"2024-05-02T09:14:03Z","level":"error","request_id":"r-7c1e", "route":"/checkout","status":502,"upstream":"payments","duration_ms":3001} Generate a request ID at the edge of the system, pass it to every service the request touches, and include it in every log line. Then a single search shows the whole path of one failing request across all services. Choose levels consistently. Error means someone may need to act. Warning means something unusual happened t

### s17-reader [reader] cited
Q: Our dashboard says pages load fast on average, but some people complain the site is slow. Which number should we watch?
Expected locations: [[35]]; in evidence: [True]
Evidence: #1 loc 36 (s18), #2 loc 37 (s37), #3 loc 35 (s17), #4 loc 28 (s14), #5 loc 14 (s07)
- CLAIM [35]: Track at least p50, p95 and p99 for every important endpoint because averages hide the experience of users who suffer most.
    > loc 35 (s17): Latency Percentiles Averages hide the experience of the users who suffer most. If ninety-nine requests take 50 milliseconds and one takes five seconds, the average is about 100 milliseconds, which describes nobody's actual experience. Measure percentiles instead. The median, or p50, is the time within which half the requests finish. The p99 is the time within which ninety-nine percent finish; the slowest one percent take longer. Track at least p50, p95 and p99 for every important endpoint. The slow tail matters more than it seems. A page that makes twenty backend calls is slowed by whichever call is slowest, so a call that is slow one time in a hundred slows nearly one page view in five. Per

### s18-reader [reader] cited
Q: Our team gets woken up at night by warnings that turn out not to matter. What should be allowed to wake someone?
Expected locations: [[36]]; in evidence: [True]
Evidence: #1 loc 44 (s22), #2 loc 33 (s15), #3 loc 36 (s18), #4 loc 1 (s01), #5 loc 2 (s02)
- CLAIM [36]: Every alert that pages a person should be urgent, actionable and real.
    > loc 36 (s18): Alerting on Symptoms Alert on symptoms that users notice, not on every internal cause. Users notice errors, slowness and missing data; they do not notice high CPU on one server while requests are still fast. An alert on CPU wakes someone for a condition that may need no action at all. Every alert that pages a person should be urgent, actionable and real. If the right response to an alert is to look at it and go back to sleep, change it into a ticket for working hours or delete it. Too many pointless pages train people to ignore all pages, a condition called alert fatigue, and the important page is then missed. Base alerts on service level objectives. If the objective is that 99.9 percent of

### s19-reader [reader] cited
Q: Our nightly script quietly stopped running weeks ago and nobody noticed. How do we catch that?
Expected locations: [[40, 41]]; in evidence: [True]
Evidence: #1 loc 40 (s19), #2 loc 44 (s22), #3 loc 14 (s07), #4 loc 47 (s40), #5 loc 21 (s32)
- CLAIM [40]: Have each run send a heartbeat to a monitoring service when it finishes, and alert when the expected heartbeat does not arrive.
    > loc 40 (s19): Chapter 6. Operations Scheduled Jobs Scheduled jobs, such as nightly reports, cleanup tasks and invoice runs, fail quietly. Nobody is watching at three in the morning, and a job that has stopped running produces no error at all. Plan for that silence from the start. Report success, not only failure. Have each run send a heartbeat to a monitoring service when it finishes, and alert when the expected heartbeat does not arrive. This catches a job that crashed, a job that was never started because the scheduler was down, and a job removed by a mistaken configuration change. Prevent overlapping runs. If a job scheduled every five minutes sometimes takes seven, two copies run at once and may proce

### s22-reader [reader] cited
Q: After a big outage, how should the team look back on what went wrong without people getting defensive?
Expected locations: [[44]]; in evidence: [True]
Evidence: #1 loc 36 (s18), #2 loc 49 (s42), #3 loc 12 (s28), #4 loc 1 (s01), #5 loc 44 (s22)
- CLAIM [44]: Hold a written incident review within a few days after a serious failure to ensure memories are fresh.
    > loc 44 (s22): Incident Reviews After a serious incident, hold a written review within a few days, while memories are fresh. The goal is to learn how the system allowed the failure, not to find someone to blame. A blameless review assumes that everyone acted reasonably given what they knew at the time. People who fear punishment leave out the details that matter most, so blame makes the next incident more likely. Build a timeline first: when the problem started, when it was detected and by what, who was involved, what was tried, and when service recovered. The gap between start and detection is often the most useful finding. An outage that lasted two hours because nobody noticed it for ninety minutes is a
- CLAIM [44]: Assume everyone acted reasonably given what they knew at the time to avoid blame and prevent people from leaving out important details.
    > loc 44 (s22): Incident Reviews After a serious incident, hold a written review within a few days, while memories are fresh. The goal is to learn how the system allowed the failure, not to find someone to blame. A blameless review assumes that everyone acted reasonably given what they knew at the time. People who fear punishment leave out the details that matter most, so blame makes the next incident more likely. Build a timeline first: when the problem started, when it was detected and by what, who was involved, what was tried, and when service recovered. The gap between start and detection is often the most useful finding. An outage that lasted two hours because nobody noticed it for ninety minutes is a

### c1-two-sections [multi] cited
Q: How should retries and idempotency keys be combined so a timed-out payment can be retried safely?
Expected locations: [[25, 26], [27]]; in evidence: [True, True]
Evidence: #1 loc 27 (s13), #2 loc 25 (s12), #3 loc 51 (g01), #4 loc 32 (r4), #5 loc 26 (s12)
- CLAIM [27]: The client generates a unique key, such as a random UUID, for each logical operation and sends it with every attempt.
    > loc 27 (s13): Idempotency Keys An operation is idempotent when doing it twice has the same effect as doing it once. Setting a field to a value is idempotent; adding an amount to a balance is not. Networks make this distinction urgent: when a request times out, the client cannot tell whether the server never received it or processed it and lost the reply. An idempotency key lets the server answer that question. The client generates a unique key, such as a random UUID, for each logical operation and sends it with every attempt: POST /charges Idempotency-Key: 9f1c2d7e-41b6-4a83-b0d2-6f0e5a7c3b18 The server stores the key with the result of the first request that used it. When a request arrives with a key it
- CLAIM [27]: When a request arrives with a key the server has seen, it returns the stored result instead of performing the operation again.
    > loc 27 (s13): Idempotency Keys An operation is idempotent when doing it twice has the same effect as doing it once. Setting a field to a value is idempotent; adding an amount to a balance is not. Networks make this distinction urgent: when a request times out, the client cannot tell whether the server never received it or processed it and lost the reply. An idempotency key lets the server answer that question. The client generates a unique key, such as a random UUID, for each logical operation and sends it with every attempt: POST /charges Idempotency-Key: 9f1c2d7e-41b6-4a83-b0d2-6f0e5a7c3b18 The server stores the key with the result of the first request that used it. When a request arrives with a key it
- CLAIM [25]: Retry only operations that are safe to repeat; creating an order is not safe unless the server can recognize the second attempt as a duplicate of the first using idempotency keys.
    > loc 25 (s12): Retries with Backoff and Jitter Many failures are brief: a dropped packet, a server restarting during a deploy, a lock held for a moment. Trying the request again often succeeds, which makes retries one of the cheapest reliability tools available. Done carelessly, they are also one of the most effective ways to turn a small problem into a large one. Retry only failures that may succeed next time. Connection errors, timeouts and 503 responses qualify. A 400 Bad Request or a 404 will fail again in exactly the same way, so retrying it only adds load. Retry only operations that are safe to repeat. Reading data is safe. Creating an order is not, unless the server can recognise the second attempt

### c2-two-sections [multi] partly cited (was cited)
Q: How does the readiness check help a process shut down gracefully during a deploy?
Expected locations: [[1], [2]]; in evidence: [True, True]
Evidence: #1 loc 1 (s01), #2 loc 2 (s02), #3 loc 5 (s25), #4 loc 6 (r1), #5 loc 41 (s19)
- CLAIM [2]: The readiness check helps graceful shutdown by failing so the load balancer stops routing new requests to the process before it closes its socket.
    > loc 2 (s02): Graceful Shutdown Every deploy stops old processes, so the way a process stops matters as much as the way it starts. The platform first sends SIGTERM, waits for a grace period, and then sends SIGKILL, which cannot be caught. On SIGTERM a well-behaved service does four things in order: 1. Fail its readiness check, so the load balancer stops routing new requests to it. 2. Stop accepting new connections on its listening socket. 3. Let requests that are already in flight finish, up to a deadline shorter than the platform's grace period. 4. Close database connections and flush buffered logs, then exit with status zero. Skipping the first step is the usual cause of a burst of failed requests on ev

### h1 [held-out] cited
Q: Where should the database password live so it isn't sitting in our code?
Expected locations: [[3]]; in evidence: [True]
Evidence: #1 loc 3 (s03), #2 loc 1 (s01), #3 loc 33 (s15), #4 loc 15 (s08), #5 loc 8 (s05)
- CLAIM [3]: Load secrets from a secrets manager or from files readable only by the service account.
    > loc 3 (s03): Configuration and Secrets Keep configuration that differs between environments outside the code, usually in environment variables or a mounted file. The same build should run unchanged in staging and production; only its configuration changes. Secrets are configuration that would cause harm if read by the wrong person: database passwords, API tokens, signing keys. They need stricter handling than ordinary settings. - Never commit secrets to version control, not even to a private repository. History keeps them after the file is deleted. - Load secrets from a secrets manager or from files readable only by the service account. - Give each service its own credentials, so one leak does not expose

### h2 [held-out] cited
Q: Browsers keep showing an outdated version of our JavaScript after a release. How do we make them fetch the new one?
Expected locations: [[16]]; in evidence: [True]
Evidence: #1 loc 16 (s09), #2 loc 47 (s40), #3 loc 5 (s25), #4 loc 3 (s03), #5 loc 8 (s05)
- CLAIM [16]: Put a hash of the content in the file name, for example app.3f9a1c.js, and serve them with a long lifetime using Cache-Control: public, max-age=31536000, immutable.
    > loc 16 (s09): Caching Headers HTTP caching lets browsers and content delivery networks reuse a response instead of asking the server again. The Cache-Control header decides who may cache a response and for how long. For static assets such as scripts, stylesheets and images, put a hash of the content in the file name, for example app.3f9a1c.js, and serve them with a long lifetime: Cache-Control: public, max-age=31536000, immutable Because a new build produces new file names, browsers never keep an outdated script, and the year-long lifetime is safe. HTML pages and API responses change without changing their address, so they need validation instead. Send an ETag, a fingerprint of the response body. The brow

### h3 [held-out] cited
Q: When a dependency is down, how can we stop wasting time waiting on it and fail straight away?
Expected locations: [[28]]; in evidence: [True]
Evidence: #1 loc 28 (s14), #2 loc 24 (s11), #3 loc 51 (g01), #4 loc 26 (s12), #5 loc 2 (s02)
- CLAIM [28]: Use a circuit breaker to stop making calls to a failing dependency for a while so that calls fail immediately instead of waiting for a timeout.
    > loc 28 (s14): Circuit Breakers When a dependency is down, every call to it waits for a timeout before failing. A circuit breaker stops making those calls for a while and fails immediately instead, which frees the caller's threads and gives the dependency room to recover. The breaker has three states. Closed is normal operation: calls go through and the breaker counts failures. When failures exceed a threshold within a time window, for example half of the calls in the last ten seconds, the breaker opens. While open, calls fail at once without touching the network. After a cooling period the breaker becomes half-open and lets a few trial calls through; if they succeed it closes again, and if they fail it op

### h4 [held-out] abstained
Q: Our server crashed because the hard drive filled up with old text output from the app. How do we keep that under control?
Expected locations: [[34]]; in evidence: [False]
Evidence: #1 loc 16 (s09), #2 loc 15 (s08), #3 loc 19 (s30), #4 loc 30 (s35), #5 loc 14 (s07)

### h5 [held-out] cited
Q: Timestamps in our app are off by an hour for some users twice a year. How should we store times?
Expected locations: [[42]]; in evidence: [True]
Evidence: #1 loc 42 (s20), #2 loc 45 (s23), #3 loc 43 (s21), #4 loc 40 (s19), #5 loc 14 (s07)
- CLAIM [42]: Store and compare times in UTC. Convert to a local time zone only when showing a time to a person, using the time zone of that person or of the place the event concerns.
    > loc 42 (s20): Clocks and Time Zones Store and compare times in UTC. Convert to a local time zone only when showing a time to a person, using the time zone of that person or of the place the event concerns. A local time alone is ambiguous. On the night daylight saving time ends, 01:30 happens twice in many regions, and on the night it begins some local times never happen at all. Store an instant in UTC together with the time zone name, such as Europe/Bucharest, not a fixed offset such as +02:00, because offsets change with the seasons and with government decisions. Server clocks drift. Run a time synchronisation service such as NTP or chrony on every machine and alert when the offset grows beyond a few hun

### h6 [held-out] cited
Q: Our service uses more and more RAM over a few days until it gets killed. How do we find the cause?
Expected locations: [[43]]; in evidence: [True]
Evidence: #1 loc 31 (s36), #2 loc 44 (s22), #3 loc 43 (s21), #4 loc 46 (s39), #5 loc 12 (s28)
- CLAIM [43]: Take two heap snapshots some time apart under realistic traffic and compare them to identify objects whose count grows between snapshots.
    > loc 43 (s21): Memory Leaks A memory leak in a long-running service shows up as memory use that rises steadily and never returns to its earlier level, even when traffic falls. Eventually the operating system's out-of-memory killer ends the process, and the cycle starts again. Common causes in garbage-collected languages are references that are never released rather than memory that is never freed: - caches without a size limit or expiry, keyed by user or request; - event listeners or callbacks registered on every request and never removed; - global lists used to collect items for debugging and then forgotten; - background tasks that are started but never finish. To find the leak, take two heap snapshots so

### h7 [held-out] cited
Q: How can we turn on a new feature for a small share of users first, without shipping a new build?
Expected locations: [[45]]; in evidence: [True]
Evidence: #1 loc 45 (s23), #2 loc 5 (s25), #3 loc 30 (s35), #4 loc 16 (s09), #5 loc 4 (s24)
- CLAIM [45]: Use a feature flag to release a feature gradually by enabling it for a small percentage of users while watching error rates.
    > loc 45 (s23): Feature Flags A feature flag is a setting, checked at runtime, that turns a piece of behaviour on or off without a deploy. Flags separate deploying code from releasing a feature to users. Flags have several common uses: - Release a feature gradually: enable it for staff, then one percent of users, then everyone, watching error rates at each step. - Keep a kill switch for risky code paths, so a misbehaving feature can be turned off in seconds. - Merge unfinished work into the main branch behind a flag that stays off in production. Choose the users in a gradual rollout by a stable hash of the user ID, so each user stays in the same group from one request to the next instead of seeing the featu

### h8 [held-out] cited
Q: A task scheduled for 2:30 at night didn't run on the day the clocks changed. Why?
Expected locations: [[40, 41]]; in evidence: [True]
Evidence: #1 loc 40 (s19), #2 loc 42 (s20), #3 loc 47 (s40), #4 loc 7 (s04), #5 loc 50 (r6)
- CLAIM [40]: A job scheduled for 02:30 local time does not run on the night the clocks skip from 02:00 to 03:00, and runs twice on the night they fall back, depending on the scheduler.
    > loc 40 (s19): Prevent overlapping runs. If a job scheduled every five minutes sometimes takes seven, two copies run at once and may process the same records twice. Take a lock at the start of the run, for example an advisory lock in the database, and exit at once if another run holds it. When the service runs as several copies, make sure only one of them runs each job. Running the scheduler inside every web process means every copy starts the job; use a single scheduler, a leader election, or the same database lock. Think about time zones and daylight saving time. A job scheduled for 02:30 local time does not run on the night the clocks skip from 02:00 to 03:00, and runs twice on the night they fall back,

### u1 [unsupported] abstained
Q: How do I configure Kubernetes horizontal pod autoscaling?
Evidence: #1 loc 3 (s03), #2 loc 6 (r1), #3 loc 52 (n01), #4 loc 34 (s16), #5 loc 40 (s19)

### u2 [unsupported] abstained
Q: Which payment provider does the book recommend for card processing?
Evidence: #1 loc 31 (s36), #2 loc 16 (s09), #3 loc 52 (n01), #4 loc 28 (s14), #5 loc 30 (s35)

### u3 [unsupported] abstained
Q: How do I set up SPF and DKIM records so our email isn't marked as spam?
Evidence: #1 loc 33 (s15), #2 loc 37 (s37), #3 loc 11 (s27), #4 loc 15 (s08), #5 loc 19 (s30)

### u4 [unsupported] abstained
Q: How should I design a GraphQL schema for a public API?
Evidence: #1 loc 21 (s32), #2 loc 13 (r2), #3 loc 8 (s05), #4 loc 23 (r3), #5 loc 16 (s09)

### u5 [unsupported] abstained
Q: How long should an on-call rotation be, and how should new engineers be trained for it?
Evidence: #1 loc 3 (s03), #2 loc 34 (s16), #3 loc 36 (s18), #4 loc 39 (r5), #5 loc 49 (s42)

### u6 [unsupported] abstained
Q: What is the best way to shard a database across regions?
Evidence: #1 loc 25 (s12), #2 loc 2 (s02), #3 loc 10 (s26), #4 loc 38 (s38), #5 loc 35 (s17)

## hybrid

### s01-reader [reader] cited
Q: The platform keeps restarting all my app instances whenever the database blips. What am I doing wrong?
Expected locations: [[1]]; in evidence: [True]
Evidence: #1 loc 3 (s03), #2 loc 1 (s01), #3 loc 51 (g01), #4 loc 12 (s28), #5 loc 25 (s12)
- CLAIM [1]: Do not call the database from a liveness check because when the database has a short outage, every copy of the service fails its liveness check at once and the platform restarts all of them.
    > loc 1 (s01): Chapter 1. Before You Deploy Health Checks A health check is a small endpoint that tells the platform whether a process can do its job. Most orchestrators ask two separate questions, and it pays to answer them separately. A liveness check answers "is this process stuck?" It should be cheap and depend on nothing outside the process. If it fails several times in a row, the platform kills the process and starts a new one. Do not call the database from a liveness check: when the database has a short outage, every copy of the service fails its liveness check at once and the platform restarts all of them, which turns a brief database problem into a full outage. A readiness check answers "should th

### s02-reader [reader] cited
Q: Users see a burst of failed requests every time we release a new version. How do I stop that?
Expected locations: [[2]]; in evidence: [True]
Evidence: #1 loc 5 (s25), #2 loc 2 (s02), #3 loc 25 (s12), #4 loc 45 (s23), #5 loc 21 (s32)
- CLAIM [2]: Make the process fail its readiness check before closing its listening socket to prevent the load balancer from routing new requests while the service is shutting down.
    > loc 2 (s02): Graceful Shutdown Every deploy stops old processes, so the way a process stops matters as much as the way it starts. The platform first sends SIGTERM, waits for a grace period, and then sends SIGKILL, which cannot be caught. On SIGTERM a well-behaved service does four things in order: 1. Fail its readiness check, so the load balancer stops routing new requests to it. 2. Stop accepting new connections on its listening socket. 3. Let requests that are already in flight finish, up to a deadline shorter than the platform's grace period. 4. Close database connections and flush buffered logs, then exit with status zero. Skipping the first step is the usual cause of a burst of failed requests on ev

### s04-reader [reader] cited
Q: How can I be confident that my saved copies of the data will actually work when I need them?
Expected locations: [[7]]; in evidence: [True]
Evidence: #1 loc 10 (s26), #2 loc 11 (s27), #3 loc 7 (s04), #4 loc 12 (s28), #5 loc 40 (s19)
- CLAIM [7]: Schedule a restore drill at least once a quarter: take last night's backup, restore it into a scratch environment, and run a few queries that prove the data is complete.
    > loc 7 (s04): Chapter 2. Data Backups and Restore Drills A backup you have never restored is a hope, not a backup. Schedule a restore drill at least once a quarter: take last night's backup, restore it into a scratch environment, and run a few queries that prove the data is complete. Follow the 3-2-1 rule. Keep three copies of the data, on two different kinds of storage, with one copy in another location. A second disk in the same machine protects against a failed drive but not against a fire, a deleted cloud account or ransomware that encrypts everything it can reach. Write down two numbers for every database. The recovery point objective says how much recent data you can afford to lose; nightly backups

### s05-reader [reader] cited
Q: How can I change the database table layout without breaking the old version of the app that is still running?
Expected locations: [[8]]; in evidence: [True]
Evidence: #1 loc 8 (s05), #2 loc 21 (s32), #3 loc 11 (s27), #4 loc 22 (s33), #5 loc 5 (s25)
- CLAIM [8]: Use the expand and contract pattern for changes that are not purely additive, which involves adding a new column so the application writes to both columns, backfilling existing values into the new column in small batches, switching reads to the new column once every running version writes both, and finally stopping writing to the old column.
    > loc 8 (s05): Schema Migrations A schema migration changes the structure of the database: adding a column, renaming a table, changing a type. During a deploy, old and new versions of the application run side by side for a while, so every migration must work with both. Use the expand and contract pattern for changes that are not purely additive. To rename a column: 1. Expand: add the new column, and have the application write to both columns. 2. Backfill: copy existing values into the new column in small batches. 3. Switch reads to the new column, once every running version writes both. 4. Contract: in a later release, stop writing the old column and drop it. Large tables need care. Adding an index or a co

### s06-reader [reader] cited
Q: After we added more app servers, the database started refusing new clients. Why?
Expected locations: [[9]]; in evidence: [True]
Evidence: #1 loc 9 (s06), #2 loc 3 (s03), #3 loc 8 (s05), #4 loc 25 (s12), #5 loc 27 (s13)
- CLAIM [9]: Every copy of the service has its own pool, so adding copies increases the total number of open connections which can exceed what many database servers accept.
    > loc 9 (s06): Connection Pooling Opening a database connection is expensive: a network round trip, authentication, and often a new process on the database server. A connection pool opens a fixed number of connections once and lends them to requests. The pool size is a limit on concurrency, not a speed setting. A database with eight cores rarely does useful work on more than a few dozen queries at once, so a pool of hundreds of connections mostly adds contention. Start small, measure, and grow only while throughput keeps rising. Remember that every copy of the service has its own pool. Twenty copies with a pool of fifty each can open a thousand connections, more than many database servers accept. When you

### s07-reader [reader] cited
Q: Visitors get a security warning saying our site isn't safe anymore, even though we didn't change anything. What happened?
Expected locations: [[14]]; in evidence: [True]
Evidence: #1 loc 16 (s09), #2 loc 48 (s41), #3 loc 7 (s04), #4 loc 47 (s40), #5 loc 14 (s07)
- CLAIM [14]: A renewed certificate was written to disk but never loaded because the web server was not reloaded.
    > loc 14 (s07): Chapter 3. Traffic TLS Certificates and Renewal Browsers refuse to load a site whose certificate has expired, so an expired certificate is a complete outage that no code change caused. Certificates from automated authorities last ninety days or less, which makes renewal a routine job rather than a yearly chore. Automate renewal with an ACME client and renew when a third of the lifetime remains, not on the last day. That leaves several weeks to notice when renewal starts failing, for example after a DNS change breaks the domain validation challenge. Monitor expiry from outside. A probe that connects to the public address and reads the certificate's notAfter date catches problems that the rene

### s08-reader [reader] cited
Q: We moved to a new server but some visitors still reach the old one hours later. How do we avoid this next time?
Expected locations: [[15]]; in evidence: [True]
Evidence: #1 loc 15 (s08), #2 loc 19 (s30), #3 loc 18 (s29), #4 loc 21 (s32), #5 loc 8 (s05)
- CLAIM [15]: Lower the TTL of DNS records to a few minutes before moving a service, then wait at least one full old TTL so that caches everywhere pick up the short value.
    > loc 15 (s08): DNS Records and TTL Every DNS answer carries a time to live, the number of seconds resolvers may cache it. A record with a TTL of one day can keep sending visitors to an old server for a day after you change it. Before moving a service to a new address, lower the TTL of its records to a few minutes, then wait at least one full old TTL so that caches everywhere pick up the short value. Make the switch, confirm the new server is healthy, and raise the TTL again a day later. The record types you will meet most often: Type | Points to | Typical use A / AAAA | IPv4 / IPv6 address | the web server CNAME | another name | a hosted platform MX | mail servers | receiving mail for the domain TXT | free

### s10-reader [reader] cited
Q: One customer's script is flooding us with calls and slowing everyone else down. How do I cap it?
Expected locations: [[17]]; in evidence: [True]
Evidence: #1 loc 17 (s10), #2 loc 35 (s17), #3 loc 22 (s33), #4 loc 28 (s14), #5 loc 25 (s12)
- CLAIM [17]: Reject excess requests with status 429 Too Many Requests and a Retry-After header that says how many seconds to wait.
    > loc 17 (s10): Rate Limiting A rate limit protects a service from clients that send more requests than it can handle, whether by accident or on purpose. Without one, a single runaway script can slow the service for everyone. The token bucket is the most common algorithm. Each client has a bucket that holds up to a fixed number of tokens and refills at a steady rate. Every request takes a token; when the bucket is empty, the request is rejected. The bucket size allows short bursts, while the refill rate sets the sustained limit. Reject excess requests with status 429 Too Many Requests and a Retry-After header that says how many seconds to wait. Well-behaved clients slow down; badly behaved ones at least rec

### s11-reader [reader] cited
Q: When a service we depend on hangs, our whole app freezes instead of showing an error. Why?
Expected locations: [[24]]; in evidence: [True]
Evidence: #1 loc 25 (s12), #2 loc 30 (s35), #3 loc 24 (s11), #4 loc 51 (g01), #5 loc 28 (s14)
- CLAIM [24]: Without a timeout, a dependency that stops answering does not produce an error; it produces requests that wait forever, each holding a thread, a connection or memory, until the service itself stops responding.
    > loc 24 (s11): Chapter 4. Failure Timeouts Every call that crosses a network needs a timeout. Without one, a dependency that stops answering does not produce an error; it produces requests that wait forever, each holding a thread, a connection or memory, until the service itself stops responding. Set two limits on each call. The connect timeout covers establishing the connection and can be short, often a second. The read timeout covers waiting for the response and should reflect how long the dependency normally takes, with some margin. Timeouts should shrink as a request goes deeper. If the user-facing request has a budget of two seconds, an internal call made halfway through cannot be allowed thirty. Pass

### s12-reader [reader] cited
Q: After an outage, all our clients reconnect at the same instant and knock the server over again. How do I prevent that?
Expected locations: [[25, 26]]; in evidence: [True]
Evidence: #1 loc 25 (s12), #2 loc 2 (s02), #3 loc 27 (s13), #4 loc 19 (s30), #5 loc 40 (s19)
- CLAIM [25]: Add jitter: randomise each delay. With full jitter, each client waits a random time between zero and the current backoff ceiling.
    > loc 25 (s12): Retry only operations that are safe to repeat. Reading data is safe. Creating an order is not, unless the server can recognise the second attempt as a duplicate of the first; the section on idempotency keys explains how. Wait longer after each failure. Exponential backoff doubles the delay each time: 100 milliseconds, then 200, 400, 800. Cap both the delay and the number of attempts, usually at three to five tries, and give up within the caller's overall deadline. Backoff alone is not enough when many clients fail at the same moment. If a thousand clients lose their connections when a server restarts, and all of them wait exactly 100 milliseconds, then 200, they return in synchronised waves

### s13-reader [reader] cited
Q: A customer was billed twice after pressing the pay button again when the page seemed stuck. How do we make sure it only happens once?
Expected locations: [[27]]; in evidence: [True]
Evidence: #1 loc 27 (s13), #2 loc 40 (s19), #3 loc 28 (s14), #4 loc 25 (s12), #5 loc 29 (s34)
- CLAIM [27]: The client generates a unique key, such as a random UUID, for each logical operation and sends it with every attempt.
    > loc 27 (s13): Idempotency Keys An operation is idempotent when doing it twice has the same effect as doing it once. Setting a field to a value is idempotent; adding an amount to a balance is not. Networks make this distinction urgent: when a request times out, the client cannot tell whether the server never received it or processed it and lost the reply. An idempotency key lets the server answer that question. The client generates a unique key, such as a random UUID, for each logical operation and sends it with every attempt: POST /charges Idempotency-Key: 9f1c2d7e-41b6-4a83-b0d2-6f0e5a7c3b18 The server stores the key with the result of the first request that used it. When a request arrives with a key it
- CLAIM [27]: When a request arrives with a key it has seen, the server returns the stored result instead of performing the operation again.
    > loc 27 (s13): Idempotency Keys An operation is idempotent when doing it twice has the same effect as doing it once. Setting a field to a value is idempotent; adding an amount to a balance is not. Networks make this distinction urgent: when a request times out, the client cannot tell whether the server never received it or processed it and lost the reply. An idempotency key lets the server answer that question. The client generates a unique key, such as a random UUID, for each logical operation and sends it with every attempt: POST /charges Idempotency-Key: 9f1c2d7e-41b6-4a83-b0d2-6f0e5a7c3b18 The server stores the key with the result of the first request that used it. When a request arrives with a key it

### s15-reader [reader] cited
Q: How can I trace one user's failed request as it passes through several of our services?
Expected locations: [[33]]; in evidence: [True]
Evidence: #1 loc 33 (s15), #2 loc 25 (s12), #3 loc 24 (s11), #4 loc 28 (s14), #5 loc 38 (s38)
- CLAIM [33]: Generate a request ID at the edge of the system, pass it to every service the request touches, and include it in every log line so that a single search shows the whole path of one failing request across all services.
    > loc 33 (s15): Chapter 5. Observing Structured Logging Write logs as structured records, one JSON object per line, rather than as free-form sentences. Structured fields can be filtered and counted by a log system without fragile regular expressions. {"ts":"2024-05-02T09:14:03Z","level":"error","request_id":"r-7c1e", "route":"/checkout","status":502,"upstream":"payments","duration_ms":3001} Generate a request ID at the edge of the system, pass it to every service the request touches, and include it in every log line. Then a single search shows the whole path of one failing request across all services. Choose levels consistently. Error means someone may need to act. Warning means something unusual happened t

### s17-reader [reader] cited
Q: Our dashboard says pages load fast on average, but some people complain the site is slow. Which number should we watch?
Expected locations: [[35]]; in evidence: [True]
Evidence: #1 loc 35 (s17), #2 loc 37 (s37), #3 loc 36 (s18), #4 loc 22 (s33), #5 loc 28 (s14)
- CLAIM [35]: Track at least p50, p95 and p99 for every important endpoint because averages hide the experience of users who suffer most.
    > loc 35 (s17): Latency Percentiles Averages hide the experience of the users who suffer most. If ninety-nine requests take 50 milliseconds and one takes five seconds, the average is about 100 milliseconds, which describes nobody's actual experience. Measure percentiles instead. The median, or p50, is the time within which half the requests finish. The p99 is the time within which ninety-nine percent finish; the slowest one percent take longer. Track at least p50, p95 and p99 for every important endpoint. The slow tail matters more than it seems. A page that makes twenty backend calls is slowed by whichever call is slowest, so a call that is slow one time in a hundred slows nearly one page view in five. Per

### s18-reader [reader] cited
Q: Our team gets woken up at night by warnings that turn out not to matter. What should be allowed to wake someone?
Expected locations: [[36]]; in evidence: [True]
Evidence: #1 loc 44 (s22), #2 loc 36 (s18), #3 loc 1 (s01), #4 loc 40 (s19), #5 loc 42 (s20)
- CLAIM [36]: Every alert that pages a person should be urgent, actionable and real.
    > loc 36 (s18): Alerting on Symptoms Alert on symptoms that users notice, not on every internal cause. Users notice errors, slowness and missing data; they do not notice high CPU on one server while requests are still fast. An alert on CPU wakes someone for a condition that may need no action at all. Every alert that pages a person should be urgent, actionable and real. If the right response to an alert is to look at it and go back to sleep, change it into a ticket for working hours or delete it. Too many pointless pages train people to ignore all pages, a condition called alert fatigue, and the important page is then missed. Base alerts on service level objectives. If the objective is that 99.9 percent of

### s19-reader [reader] cited
Q: Our nightly script quietly stopped running weeks ago and nobody noticed. How do we catch that?
Expected locations: [[40, 41]]; in evidence: [True]
Evidence: #1 loc 40 (s19), #2 loc 47 (s40), #3 loc 44 (s22), #4 loc 36 (s18), #5 loc 38 (s38)
- CLAIM [40]: Have each run send a heartbeat to a monitoring service when it finishes, and alert when the expected heartbeat does not arrive.
    > loc 40 (s19): Chapter 6. Operations Scheduled Jobs Scheduled jobs, such as nightly reports, cleanup tasks and invoice runs, fail quietly. Nobody is watching at three in the morning, and a job that has stopped running produces no error at all. Plan for that silence from the start. Report success, not only failure. Have each run send a heartbeat to a monitoring service when it finishes, and alert when the expected heartbeat does not arrive. This catches a job that crashed, a job that was never started because the scheduler was down, and a job removed by a mistaken configuration change. Prevent overlapping runs. If a job scheduled every five minutes sometimes takes seven, two copies run at once and may proce

### s22-reader [reader] cited
Q: After a big outage, how should the team look back on what went wrong without people getting defensive?
Expected locations: [[44]]; in evidence: [True]
Evidence: #1 loc 44 (s22), #2 loc 49 (s42), #3 loc 28 (s14), #4 loc 36 (s18), #5 loc 30 (s35)
- CLAIM [44]: Hold a written review within a few days after a serious incident to learn how the system allowed the failure while memories are fresh.
    > loc 44 (s22): Incident Reviews After a serious incident, hold a written review within a few days, while memories are fresh. The goal is to learn how the system allowed the failure, not to find someone to blame. A blameless review assumes that everyone acted reasonably given what they knew at the time. People who fear punishment leave out the details that matter most, so blame makes the next incident more likely. Build a timeline first: when the problem started, when it was detected and by what, who was involved, what was tried, and when service recovered. The gap between start and detection is often the most useful finding. An outage that lasted two hours because nobody noticed it for ninety minutes is a

### c1-two-sections [multi] cited
Q: How should retries and idempotency keys be combined so a timed-out payment can be retried safely?
Expected locations: [[25, 26], [27]]; in evidence: [True, True]
Evidence: #1 loc 27 (s13), #2 loc 25 (s12), #3 loc 51 (g01), #4 loc 26 (s12), #5 loc 32 (r4)
- CLAIM [27]: The client generates a unique key, such as a random UUID, for each logical operation and sends it with every attempt.
    > loc 27 (s13): Idempotency Keys An operation is idempotent when doing it twice has the same effect as doing it once. Setting a field to a value is idempotent; adding an amount to a balance is not. Networks make this distinction urgent: when a request times out, the client cannot tell whether the server never received it or processed it and lost the reply. An idempotency key lets the server answer that question. The client generates a unique key, such as a random UUID, for each logical operation and sends it with every attempt: POST /charges Idempotency-Key: 9f1c2d7e-41b6-4a83-b0d2-6f0e5a7c3b18 The server stores the key with the result of the first request that used it. When a request arrives with a key it
- CLAIM [27]: When a request arrives with a key it has seen, the server returns the stored result instead of performing the operation again.
    > loc 27 (s13): Idempotency Keys An operation is idempotent when doing it twice has the same effect as doing it once. Setting a field to a value is idempotent; adding an amount to a balance is not. Networks make this distinction urgent: when a request times out, the client cannot tell whether the server never received it or processed it and lost the reply. An idempotency key lets the server answer that question. The client generates a unique key, such as a random UUID, for each logical operation and sends it with every attempt: POST /charges Idempotency-Key: 9f1c2d7e-41b6-4a83-b0d2-6f0e5a7c3b18 The server stores the key with the result of the first request that used it. When a request arrives with a key it
- CLAIM [25]: Retry only operations that are safe to repeat; creating an order is not safe unless the server can recognize the second attempt as a duplicate of the first using idempotency keys.
    > loc 25 (s12): Retries with Backoff and Jitter Many failures are brief: a dropped packet, a server restarting during a deploy, a lock held for a moment. Trying the request again often succeeds, which makes retries one of the cheapest reliability tools available. Done carelessly, they are also one of the most effective ways to turn a small problem into a large one. Retry only failures that may succeed next time. Connection errors, timeouts and 503 responses qualify. A 400 Bad Request or a 404 will fail again in exactly the same way, so retrying it only adds load. Retry only operations that are safe to repeat. Reading data is safe. Creating an order is not, unless the server can recognise the second attempt

### c2-two-sections [multi] partly cited (was cited)
Q: How does the readiness check help a process shut down gracefully during a deploy?
Expected locations: [[1], [2]]; in evidence: [True, True]
Evidence: #1 loc 1 (s01), #2 loc 2 (s02), #3 loc 5 (s25), #4 loc 6 (r1), #5 loc 51 (g01)
- CLAIM [2]: The process should fail its readiness check so the load balancer stops routing new requests to it, allowing time for the socket to close and in-flight requests to finish before SIGKILL.
    > loc 2 (s02): Graceful Shutdown Every deploy stops old processes, so the way a process stops matters as much as the way it starts. The platform first sends SIGTERM, waits for a grace period, and then sends SIGKILL, which cannot be caught. On SIGTERM a well-behaved service does four things in order: 1. Fail its readiness check, so the load balancer stops routing new requests to it. 2. Stop accepting new connections on its listening socket. 3. Let requests that are already in flight finish, up to a deadline shorter than the platform's grace period. 4. Close database connections and flush buffered logs, then exit with status zero. Skipping the first step is the usual cause of a burst of failed requests on ev

### h1 [held-out] cited
Q: Where should the database password live so it isn't sitting in our code?
Expected locations: [[3]]; in evidence: [True]
Evidence: #1 loc 3 (s03), #2 loc 8 (s05), #3 loc 33 (s15), #4 loc 12 (s28), #5 loc 9 (s06)
- CLAIM [3]: Load secrets from a secrets manager or from files readable only by the service account.
    > loc 3 (s03): Configuration and Secrets Keep configuration that differs between environments outside the code, usually in environment variables or a mounted file. The same build should run unchanged in staging and production; only its configuration changes. Secrets are configuration that would cause harm if read by the wrong person: database passwords, API tokens, signing keys. They need stricter handling than ordinary settings. - Never commit secrets to version control, not even to a private repository. History keeps them after the file is deleted. - Load secrets from a secrets manager or from files readable only by the service account. - Give each service its own credentials, so one leak does not expose

### h2 [held-out] cited
Q: Browsers keep showing an outdated version of our JavaScript after a release. How do we make them fetch the new one?
Expected locations: [[16]]; in evidence: [True]
Evidence: #1 loc 16 (s09), #2 loc 5 (s25), #3 loc 21 (s32), #4 loc 47 (s40), #5 loc 14 (s07)
- CLAIM [16]: Put a hash of the content in the file name, for example app.3f9a1c.js, and serve them with a long lifetime: Cache-Control: public, max-age=31536000, immutable.
    > loc 16 (s09): Caching Headers HTTP caching lets browsers and content delivery networks reuse a response instead of asking the server again. The Cache-Control header decides who may cache a response and for how long. For static assets such as scripts, stylesheets and images, put a hash of the content in the file name, for example app.3f9a1c.js, and serve them with a long lifetime: Cache-Control: public, max-age=31536000, immutable Because a new build produces new file names, browsers never keep an outdated script, and the year-long lifetime is safe. HTML pages and API responses change without changing their address, so they need validation instead. Send an ETag, a fingerprint of the response body. The brow

### h3 [held-out] cited
Q: When a dependency is down, how can we stop wasting time waiting on it and fail straight away?
Expected locations: [[28]]; in evidence: [True]
Evidence: #1 loc 28 (s14), #2 loc 24 (s11), #3 loc 26 (s12), #4 loc 51 (g01), #5 loc 30 (s35)
- CLAIM [28]: Use a circuit breaker to stop making calls to a failing dependency for a while so that calls fail immediately instead of waiting for a timeout.
    > loc 28 (s14): Circuit Breakers When a dependency is down, every call to it waits for a timeout before failing. A circuit breaker stops making those calls for a while and fails immediately instead, which frees the caller's threads and gives the dependency room to recover. The breaker has three states. Closed is normal operation: calls go through and the breaker counts failures. When failures exceed a threshold within a time window, for example half of the calls in the last ten seconds, the breaker opens. While open, calls fail at once without touching the network. After a cooling period the breaker becomes half-open and lets a few trial calls through; if they succeed it closes again, and if they fail it op

### h4 [held-out] cited
Q: Our server crashed because the hard drive filled up with old text output from the app. How do we keep that under control?
Expected locations: [[34]]; in evidence: [True]
Evidence: #1 loc 30 (s35), #2 loc 34 (s16), #3 loc 7 (s04), #4 loc 3 (s03), #5 loc 22 (s33)
- CLAIM [34]: Rotate log files by size or by day, compress the old ones, and delete them after a fixed number of days.
    > loc 34 (s16): Log Rotation and Disk Space A service that writes logs to local files will eventually fill the disk unless something removes old files. When the disk is full, the database cannot write, the service cannot create temporary files, and failures appear in places that seem to have nothing to do with logging. Rotate log files by size or by day, compress the old ones, and delete them after a fixed number of days. On Linux, logrotate does this from a short configuration: /var/log/myapp/*.log { daily rotate 14 compress missingok copytruncate } Use copytruncate, or tell the process to reopen its files after rotation. Otherwise the process keeps writing to the renamed file, and deleting it does not fre
- CLAIM [34]: On Linux, use logrotate with a configuration that includes daily rotation, keeping 14 copies, compression, missingok, and copytruncate.
    > loc 34 (s16): Log Rotation and Disk Space A service that writes logs to local files will eventually fill the disk unless something removes old files. When the disk is full, the database cannot write, the service cannot create temporary files, and failures appear in places that seem to have nothing to do with logging. Rotate log files by size or by day, compress the old ones, and delete them after a fixed number of days. On Linux, logrotate does this from a short configuration: /var/log/myapp/*.log { daily rotate 14 compress missingok copytruncate } Use copytruncate, or tell the process to reopen its files after rotation. Otherwise the process keeps writing to the renamed file, and deleting it does not fre
- CLAIM [34]: Use copytruncate, or tell the process to reopen its files after rotation, otherwise the process keeps writing to the renamed file and deleting it does not free the space.
    > loc 34 (s16): Log Rotation and Disk Space A service that writes logs to local files will eventually fill the disk unless something removes old files. When the disk is full, the database cannot write, the service cannot create temporary files, and failures appear in places that seem to have nothing to do with logging. Rotate log files by size or by day, compress the old ones, and delete them after a fixed number of days. On Linux, logrotate does this from a short configuration: /var/log/myapp/*.log { daily rotate 14 compress missingok copytruncate } Use copytruncate, or tell the process to reopen its files after rotation. Otherwise the process keeps writing to the renamed file, and deleting it does not fre

### h5 [held-out] cited
Q: Timestamps in our app are off by an hour for some users twice a year. How should we store times?
Expected locations: [[42]]; in evidence: [True]
Evidence: #1 loc 42 (s20), #2 loc 40 (s19), #3 loc 27 (s13), #4 loc 7 (s04), #5 loc 16 (s09)
- CLAIM [42]: Store and compare times in UTC. Convert to a local time zone only when showing a time to a person, using the time zone of that person or of the place the event concerns.
    > loc 42 (s20): Clocks and Time Zones Store and compare times in UTC. Convert to a local time zone only when showing a time to a person, using the time zone of that person or of the place the event concerns. A local time alone is ambiguous. On the night daylight saving time ends, 01:30 happens twice in many regions, and on the night it begins some local times never happen at all. Store an instant in UTC together with the time zone name, such as Europe/Bucharest, not a fixed offset such as +02:00, because offsets change with the seasons and with government decisions. Server clocks drift. Run a time synchronisation service such as NTP or chrony on every machine and alert when the offset grows beyond a few hun

### h6 [held-out] cited
Q: Our service uses more and more RAM over a few days until it gets killed. How do we find the cause?
Expected locations: [[43]]; in evidence: [True]
Evidence: #1 loc 43 (s21), #2 loc 44 (s22), #3 loc 36 (s18), #4 loc 46 (s39), #5 loc 12 (s28)
- CLAIM [43]: Take two heap snapshots some time apart under realistic traffic and compare them to identify objects whose count grows between snapshots.
    > loc 43 (s21): Memory Leaks A memory leak in a long-running service shows up as memory use that rises steadily and never returns to its earlier level, even when traffic falls. Eventually the operating system's out-of-memory killer ends the process, and the cycle starts again. Common causes in garbage-collected languages are references that are never released rather than memory that is never freed: - caches without a size limit or expiry, keyed by user or request; - event listeners or callbacks registered on every request and never removed; - global lists used to collect items for debugging and then forgotten; - background tasks that are started but never finish. To find the leak, take two heap snapshots so

### h7 [held-out] cited
Q: How can we turn on a new feature for a small share of users first, without shipping a new build?
Expected locations: [[45]]; in evidence: [True]
Evidence: #1 loc 45 (s23), #2 loc 5 (s25), #3 loc 30 (s35), #4 loc 4 (s24), #5 loc 48 (s41)
- CLAIM [45]: Use a feature flag to release a feature gradually by enabling it for a small percentage of users while watching error rates.
    > loc 45 (s23): Feature Flags A feature flag is a setting, checked at runtime, that turns a piece of behaviour on or off without a deploy. Flags separate deploying code from releasing a feature to users. Flags have several common uses: - Release a feature gradually: enable it for staff, then one percent of users, then everyone, watching error rates at each step. - Keep a kill switch for risky code paths, so a misbehaving feature can be turned off in seconds. - Merge unfinished work into the main branch behind a flag that stays off in production. Choose the users in a gradual rollout by a stable hash of the user ID, so each user stays in the same group from one request to the next instead of seeing the featu

### h8 [held-out] cited
Q: A task scheduled for 2:30 at night didn't run on the day the clocks changed. Why?
Expected locations: [[40, 41]]; in evidence: [True]
Evidence: #1 loc 40 (s19), #2 loc 42 (s20), #3 loc 47 (s40), #4 loc 50 (r6), #5 loc 7 (s04)
- CLAIM [40]: A job scheduled for 02:30 local time does not run on the night the clocks skip from 02:00 to 03:00, and runs twice on the night they fall back, depending on the scheduler.
    > loc 40 (s19): Prevent overlapping runs. If a job scheduled every five minutes sometimes takes seven, two copies run at once and may process the same records twice. Take a lock at the start of the run, for example an advisory lock in the database, and exit at once if another run holds it. When the service runs as several copies, make sure only one of them runs each job. Running the scheduler inside every web process means every copy starts the job; use a single scheduler, a leader election, or the same database lock. Think about time zones and daylight saving time. A job scheduled for 02:30 local time does not run on the night the clocks skip from 02:00 to 03:00, and runs twice on the night they fall back,

### u1 [unsupported] abstained
Q: How do I configure Kubernetes horizontal pod autoscaling?
Evidence: #1 loc 6 (r1), #2 loc 52 (n01), #3 loc 3 (s03), #4 loc 40 (s19), #5 loc 34 (s16)

### u2 [unsupported] abstained
Q: Which payment provider does the book recommend for card processing?
Evidence: #1 loc 31 (s36), #2 loc 28 (s14), #3 loc 30 (s35), #4 loc 40 (s19), #5 loc 27 (s13)

### u3 [unsupported] abstained
Q: How do I set up SPF and DKIM records so our email isn't marked as spam?
Evidence: #1 loc 15 (s08), #2 loc 33 (s15), #3 loc 16 (s09), #4 loc 17 (s10), #5 loc 3 (s03)

### u4 [unsupported] abstained
Q: How should I design a GraphQL schema for a public API?
Evidence: #1 loc 21 (s32), #2 loc 8 (s05), #3 loc 13 (r2), #4 loc 23 (r3), #5 loc 16 (s09)

### u5 [unsupported] abstained
Q: How long should an on-call rotation be, and how should new engineers be trained for it?
Evidence: #1 loc 39 (r5), #2 loc 49 (s42), #3 loc 36 (s18), #4 loc 1 (s01), #5 loc 47 (s40)

### u6 [unsupported] abstained
Q: What is the best way to shard a database across regions?
Evidence: #1 loc 10 (s26), #2 loc 25 (s12), #3 loc 8 (s05), #4 loc 35 (s17), #5 loc 9 (s06)

## one-location

### p1 [one-location] cited
Q: Why add randomness to the delay here?
Expected locations: [[25]]; in evidence: [True]
Evidence: #1 loc 25 (s12), #2 loc 25 (s12)
- CLAIM [25]: The randomness spreads the returning clients across the whole interval, so the server sees a steady trickle instead of a spike.
    > loc 25 (s12): Retries with Backoff and Jitter Many failures are brief: a dropped packet, a server restarting during a deploy, a lock held for a moment. Trying the request again often succeeds, which makes retries one of the cheapest reliability tools available. Done carelessly, they are also one of the most effective ways to turn a small problem into a large one. Retry only failures that may succeed next time. Connection errors, timeouts and 503 responses qualify. A 400 Bad Request or a 404 will fail again in exactly the same way, so retrying it only adds load. Retry only operations that are safe to repeat. Reading data is safe. Creating an order is not, unless the server can recognise the second attempt
    > loc 25 (s12): def backoff_delay(attempt, base=0.1, cap=10.0): ceiling = min(cap, base * 2 ** attempt) return random.uniform(0, ceiling) The randomness spreads the returning clients across the whole interval, so the server sees a steady trickle instead of a spike. Retries multiply across layers. If a web request calls a service that calls a database, and each layer retries three times, one failing database query can turn into twenty-seven attempts. Retry at one layer, usually the one closest to the user, and let the inner layers fail fast.

### p2 [one-location] cited
Q: How many attempts can three layers of retries produce?
Expected locations: [[25]]; in evidence: [True]
Evidence: #1 loc 25 (s12), #2 loc 25 (s12)
- CLAIM [25]: If a web request calls a service that calls a database, and each layer retries three times, one failing database query can turn into twenty-seven attempts.
    > loc 25 (s12): Retries with Backoff and Jitter Many failures are brief: a dropped packet, a server restarting during a deploy, a lock held for a moment. Trying the request again often succeeds, which makes retries one of the cheapest reliability tools available. Done carelessly, they are also one of the most effective ways to turn a small problem into a large one. Retry only failures that may succeed next time. Connection errors, timeouts and 503 responses qualify. A 400 Bad Request or a 404 will fail again in exactly the same way, so retrying it only adds load. Retry only operations that are safe to repeat. Reading data is safe. Creating an order is not, unless the server can recognise the second attempt
    > loc 25 (s12): def backoff_delay(attempt, base=0.1, cap=10.0): ceiling = min(cap, base * 2 ** attempt) return random.uniform(0, ceiling) The randomness spreads the returning clients across the whole interval, so the server sees a steady trickle instead of a spike. Retries multiply across layers. If a web request calls a service that calls a database, and each layer retries three times, one failing database query can turn into twenty-seven attempts. Retry at one layer, usually the one closest to the user, and let the inner layers fail fast.

### p3 [one-location] cited
Q: What stops two copies of the job from running at once?
Expected locations: [[40]]; in evidence: [True]
Evidence: #1 loc 40 (s19), #2 loc 40 (s19)
- CLAIM [40]: Take a lock at the start of the run, for example an advisory lock in the database, and exit at once if another run holds it.
    > loc 40 (s19): Chapter 6. Operations Scheduled Jobs Scheduled jobs, such as nightly reports, cleanup tasks and invoice runs, fail quietly. Nobody is watching at three in the morning, and a job that has stopped running produces no error at all. Plan for that silence from the start. Report success, not only failure. Have each run send a heartbeat to a monitoring service when it finishes, and alert when the expected heartbeat does not arrive. This catches a job that crashed, a job that was never started because the scheduler was down, and a job removed by a mistaken configuration change. Prevent overlapping runs. If a job scheduled every five minutes sometimes takes seven, two copies run at once and may proce
    > loc 40 (s19): Think about time zones and daylight saving time. A job scheduled for 02:30 local time does not run on the night the clocks skip from 02:00 to 03:00, and runs twice on the night they fall back, depending on the scheduler. Schedule jobs in UTC unless they truly must follow local business hours, and test what happens on the transition days when they do. Make every job safe to run again. Jobs are retried after crashes and started by hand during incidents. A job that sends invoices should record which invoices it sent, so a second run sends only the missing ones instead of billing every customer twice. Give long jobs a checkpoint. A job that processes a million rows and fails at row nine hundred

### p4 [one-location] cited
Q: Why can't I use a CNAME on the bare domain?
Expected locations: [[15]]; in evidence: [True]
Evidence: #1 loc 15 (s08)
- CLAIM [15]: A CNAME cannot sit at the zone apex, the bare domain without a subdomain, because the apex must also hold other records.
    > loc 15 (s08): DNS Records and TTL Every DNS answer carries a time to live, the number of seconds resolvers may cache it. A record with a TTL of one day can keep sending visitors to an old server for a day after you change it. Before moving a service to a new address, lower the TTL of its records to a few minutes, then wait at least one full old TTL so that caches everywhere pick up the short value. Make the switch, confirm the new server is healthy, and raise the TTL again a day later. The record types you will meet most often: Type | Points to | Typical use A / AAAA | IPv4 / IPv6 address | the web server CNAME | another name | a hosted platform MX | mail servers | receiving mail for the domain TXT | free

### p5 [one-location] cited
Q: Why does the site fail in the mobile app but not the browser?
Expected locations: [[14]]; in evidence: [True]
Evidence: #1 loc 14 (s07)
- CLAIM [14]: Some clients cannot fetch missing intermediate certificates, so a site can work in one browser and fail in a mobile app or a command-line tool.
    > loc 14 (s07): Chapter 3. Traffic TLS Certificates and Renewal Browsers refuse to load a site whose certificate has expired, so an expired certificate is a complete outage that no code change caused. Certificates from automated authorities last ninety days or less, which makes renewal a routine job rather than a yearly chore. Automate renewal with an ACME client and renew when a third of the lifetime remains, not on the last day. That leaves several weeks to notice when renewal starts failing, for example after a DNS change breaks the domain validation challenge. Monitor expiry from outside. A probe that connects to the public address and reads the certificate's notAfter date catches problems that the rene

### p6 [one-location] abstained
Q: Why doesn't deleting the old log file free any disk?
Expected locations: [[34]]; in evidence: [True]
Evidence: #1 loc 34 (s16)
