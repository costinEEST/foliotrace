# Old and new whole-book prompt

## Outcomes

| Prompt | Method | Set | Outcomes |
| --- | --- | --- | --- |
| new | bm25 | held-out | abstained 1, cited 7 |
| new | bm25 | multi | cited 1, partly cited 1 |
| new | bm25 | partial | abstained 1, cited 5 |
| new | bm25 | reader | abstained 1, cited 14, cited elsewhere 1 |
| new | bm25 | unsupported | abstained 6 |
| new | hybrid | held-out | cited 8 |
| new | hybrid | multi | cited 1, partly cited 1 |
| new | hybrid | partial | abstained 1, cited 5 |
| new | hybrid | reader | cited 16 |
| new | hybrid | unsupported | abstained 6 |
| old | bm25 | held-out | abstained 1, cited 7 |
| old | bm25 | multi | cited 1, partly cited 1 |
| old | bm25 | partial | abstained 4, cited 2 |
| old | bm25 | reader | cited 14, cited elsewhere 2 |
| old | bm25 | unsupported | abstained 6 |
| old | hybrid | held-out | cited 8 |
| old | hybrid | multi | cited 1, partly cited 1 |
| old | hybrid | partial | abstained 4, cited 2 |
| old | hybrid | reader | cited 16 |
| old | hybrid | unsupported | abstained 6 |

## Answers

### bm25 c1-two-sections [multi]
Q: How should retries and idempotency keys be combined so a timed-out payment can be retried safely?

Old:
  cited
  - CLAIM [27]: The client generates a unique key, such as a random UUID, for each logical operation and sends it with every attempt.
    > cites 27: Idempotency Keys An operation is idempotent when doing it twice has the same effect as doing it once. Setting a field to a value is idempotent; adding an amount to a balance is not. Networks make this distinction urgent: when a request times out, the client cannot tell whether the server never received it or processed it and lost the reply. An idempotency key lets the server answer that question. The client generates a unique key, such as a random UUID, for each logical operation and sends it wi
  - CLAIM [27]: When a request arrives with a key the server has seen, it returns the stored result instead of performing the operation again.
    > cites 27: Idempotency Keys An operation is idempotent when doing it twice has the same effect as doing it once. Setting a field to a value is idempotent; adding an amount to a balance is not. Networks make this distinction urgent: when a request times out, the client cannot tell whether the server never received it or processed it and lost the reply. An idempotency key lets the server answer that question. The client generates a unique key, such as a random UUID, for each logical operation and sends it wi
  - CLAIM [25]: Retry only operations that are safe to repeat; creating an order is not safe unless the server can recognize the second attempt as a duplicate of the first using idempotency keys.
    > cites 25: Retry only operations that are safe to repeat. Reading data is safe. Creating an order is not, unless the server can recognise the second attempt as a duplicate of the first; the section on idempotency keys explains how. Wait longer after each failure. Exponential backoff doubles the delay each time: 100 milliseconds, then 200, 400, 800. Cap both the delay and the number of attempts, usually at three to five tries, and give up within the caller's overall deadline.

New:
  cited
  - CLAIM [27]: The client generates a unique key, such as a random UUID, for each logical operation and sends it with every attempt.
    > cites 27: Idempotency Keys An operation is idempotent when doing it twice has the same effect as doing it once. Setting a field to a value is idempotent; adding an amount to a balance is not. Networks make this distinction urgent: when a request times out, the client cannot tell whether the server never received it or processed it and lost the reply. An idempotency key lets the server answer that question. The client generates a unique key, such as a random UUID, for each logical operation and sends it wi
  - CLAIM [27]: When a request arrives with a key the server has seen, it returns the stored result instead of performing the operation again.
    > cites 27: Idempotency Keys An operation is idempotent when doing it twice has the same effect as doing it once. Setting a field to a value is idempotent; adding an amount to a balance is not. Networks make this distinction urgent: when a request times out, the client cannot tell whether the server never received it or processed it and lost the reply. An idempotency key lets the server answer that question. The client generates a unique key, such as a random UUID, for each logical operation and sends it wi
  - CLAIM [25]: Retry only operations that are safe to repeat; creating an order is not safe unless the server can recognize the second attempt as a duplicate of the first using idempotency keys.
    > cites 25: Retry only operations that are safe to repeat. Reading data is safe. Creating an order is not, unless the server can recognise the second attempt as a duplicate of the first; the section on idempotency keys explains how. Wait longer after each failure. Exponential backoff doubles the delay each time: 100 milliseconds, then 200, 400, 800. Cap both the delay and the number of attempts, usually at three to five tries, and give up within the caller's overall deadline.

### bm25 c2-two-sections [multi] (changed)
Q: How does the readiness check help a process shut down gracefully during a deploy?

Old:
  partly cited
  - CLAIM [2]: The readiness check helps graceful shutdown by failing so the load balancer stops routing new requests to the process before it closes its socket.
    > cites 2: Graceful Shutdown Every deploy stops old processes, so the way a process stops matters as much as the way it starts. The platform first sends SIGTERM, waits for a grace period, and then sends SIGKILL, which cannot be caught. On SIGTERM a well-behaved service does four things in order: 1. Fail its readiness check, so the load balancer stops routing new requests to it. 2. Stop accepting new connections on its listening socket. 3. Let requests that are already in flight finish, up to a deadline sho

New:
  partly cited
  - CLAIM [2]: The platform first sends SIGTERM, waits for a grace period, and then sends SIGKILL.
    > cites 2: Graceful Shutdown Every deploy stops old processes, so the way a process stops matters as much as the way it starts. The platform first sends SIGTERM, waits for a grace period, and then sends SIGKILL, which cannot be caught. On SIGTERM a well-behaved service does four things in order: 1. Fail its readiness check, so the load balancer stops routing new requests to it. 2. Stop accepting new connections on its listening socket. 3. Let requests that are already in flight finish, up to a deadline sho
  - CLAIM [2]: On SIGTERM, a well-behaved service fails its readiness check so the load balancer stops routing new requests to it.
    > cites 2: Graceful Shutdown Every deploy stops old processes, so the way a process stops matters as much as the way it starts. The platform first sends SIGTERM, waits for a grace period, and then sends SIGKILL, which cannot be caught. On SIGTERM a well-behaved service does four things in order: 1. Fail its readiness check, so the load balancer stops routing new requests to it. 2. Stop accepting new connections on its listening socket. 3. Let requests that are already in flight finish, up to a deadline sho

### bm25 h1 [held-out]
Q: Where should the database password live so it isn't sitting in our code?

Old:
  cited
  - CLAIM [3]: Load secrets from a secrets manager or from files readable only by the service account.
    > cites 3: Configuration and Secrets Keep configuration that differs between environments outside the code, usually in environment variables or a mounted file. The same build should run unchanged in staging and production; only its configuration changes. Secrets are configuration that would cause harm if read by the wrong person: database passwords, API tokens, signing keys. They need stricter handling than ordinary settings.

New:
  cited
  - CLAIM [3]: Load secrets from a secrets manager or from files readable only by the service account.
    > cites 3: Configuration and Secrets Keep configuration that differs between environments outside the code, usually in environment variables or a mounted file. The same build should run unchanged in staging and production; only its configuration changes. Secrets are configuration that would cause harm if read by the wrong person: database passwords, API tokens, signing keys. They need stricter handling than ordinary settings.

### bm25 h2 [held-out] (changed)
Q: Browsers keep showing an outdated version of our JavaScript after a release. How do we make them fetch the new one?

Old:
  cited
  - CLAIM [16]: Put a hash of the content in the file name, for example app.3f9a1c.js, and serve them with a long lifetime using Cache-Control: public, max-age=31536000, immutable.
    > cites 16: Because a new build produces new file names, browsers never keep an outdated script, and the year-long lifetime is safe. HTML pages and API responses change without changing their address, so they need validation instead. Send an ETag, a fingerprint of the response body. The browser repeats it in If-None-Match, and the server answers 304 Not Modified with no body when nothing changed, which saves bandwidth while keeping pages current.

New:
  cited
  - CLAIM [16]: Put a hash of the content in the file name, for example app.3f9a1c.js, and serve it with Cache-Control: public, max-age=31536000, immutable.
    > cites 16: Because a new build produces new file names, browsers never keep an outdated script, and the year-long lifetime is safe. HTML pages and API responses change without changing their address, so they need validation instead. Send an ETag, a fingerprint of the response body. The browser repeats it in If-None-Match, and the server answers 304 Not Modified with no body when nothing changed, which saves bandwidth while keeping pages current.

### bm25 h3 [held-out]
Q: When a dependency is down, how can we stop wasting time waiting on it and fail straight away?

Old:
  cited
  - CLAIM [28]: Use a circuit breaker to stop making calls to a failing dependency for a while so that calls fail immediately instead of waiting for a timeout.
    > cites 28: Circuit Breakers When a dependency is down, every call to it waits for a timeout before failing. A circuit breaker stops making those calls for a while and fails immediately instead, which frees the caller's threads and gives the dependency room to recover. The breaker has three states. Closed is normal operation: calls go through and the breaker counts failures. When failures exceed a threshold within a time window, for example half of the calls in the last ten seconds, the breaker opens. While

New:
  cited
  - CLAIM [28]: Use a circuit breaker to stop making calls to a failing dependency for a while so that calls fail immediately instead of waiting for a timeout.
    > cites 28: Circuit Breakers When a dependency is down, every call to it waits for a timeout before failing. A circuit breaker stops making those calls for a while and fails immediately instead, which frees the caller's threads and gives the dependency room to recover. The breaker has three states. Closed is normal operation: calls go through and the breaker counts failures. When failures exceed a threshold within a time window, for example half of the calls in the last ten seconds, the breaker opens. While

### bm25 h4 [held-out]
Q: Our server crashed because the hard drive filled up with old text output from the app. How do we keep that under control?

Old:
  abstained

New:
  abstained

### bm25 h5 [held-out]
Q: Timestamps in our app are off by an hour for some users twice a year. How should we store times?

Old:
  cited
  - CLAIM [42]: Store and compare times in UTC. Convert to a local time zone only when showing a time to a person, using the time zone of that person or of the place the event concerns.
    > cites 42: Clocks and Time Zones Store and compare times in UTC. Convert to a local time zone only when showing a time to a person, using the time zone of that person or of the place the event concerns. A local time alone is ambiguous. On the night daylight saving time ends, 01:30 happens twice in many regions, and on the night it begins some local times never happen at all. Store an instant in UTC together with the time zone name, such as Europe/Bucharest, not a fixed offset such as +02:00, because offset

New:
  cited
  - CLAIM [42]: Store and compare times in UTC. Convert to a local time zone only when showing a time to a person, using the time zone of that person or of the place the event concerns.
    > cites 42: Clocks and Time Zones Store and compare times in UTC. Convert to a local time zone only when showing a time to a person, using the time zone of that person or of the place the event concerns. A local time alone is ambiguous. On the night daylight saving time ends, 01:30 happens twice in many regions, and on the night it begins some local times never happen at all. Store an instant in UTC together with the time zone name, such as Europe/Bucharest, not a fixed offset such as +02:00, because offset

### bm25 h6 [held-out] (changed)
Q: Our service uses more and more RAM over a few days until it gets killed. How do we find the cause?

Old:
  cited
  - CLAIM [43]: Take two heap snapshots some time apart under realistic traffic and compare them to identify objects whose count grows between snapshots.
    > cites 43: To find the leak, take two heap snapshots some time apart under realistic traffic and compare them. The objects whose count grows between snapshots, and the references that keep them alive, point to the code responsible. Graph memory per process over days, not hours. A slow leak is easy to miss on a one-hour chart and obvious on a one-week chart. Restarting processes on a schedule hides a leak for a while, but it is a workaround, not a fix.

New:
  cited
  - CLAIM [43]: Take two heap snapshots some time apart under realistic traffic and compare them; the objects whose count grows between snapshots, and the references that keep them alive, point to the code responsible.
    > cites 43: To find the leak, take two heap snapshots some time apart under realistic traffic and compare them. The objects whose count grows between snapshots, and the references that keep them alive, point to the code responsible. Graph memory per process over days, not hours. A slow leak is easy to miss on a one-hour chart and obvious on a one-week chart. Restarting processes on a schedule hides a leak for a while, but it is a workaround, not a fix.

### bm25 h7 [held-out]
Q: How can we turn on a new feature for a small share of users first, without shipping a new build?

Old:
  cited
  - CLAIM [45]: Use a feature flag to release a feature gradually by enabling it for a small percentage of users while watching error rates.
    > cites 45: Feature Flags A feature flag is a setting, checked at runtime, that turns a piece of behaviour on or off without a deploy. Flags separate deploying code from releasing a feature to users. Flags have several common uses: - Release a feature gradually: enable it for staff, then one percent of users, then everyone, watching error rates at each step. - Keep a kill switch for risky code paths, so a misbehaving feature can be turned off in seconds. - Merge unfinished work into the main branch behind a

New:
  cited
  - CLAIM [45]: Use a feature flag to release a feature gradually by enabling it for a small percentage of users while watching error rates.
    > cites 45: Feature Flags A feature flag is a setting, checked at runtime, that turns a piece of behaviour on or off without a deploy. Flags separate deploying code from releasing a feature to users. Flags have several common uses: - Release a feature gradually: enable it for staff, then one percent of users, then everyone, watching error rates at each step. - Keep a kill switch for risky code paths, so a misbehaving feature can be turned off in seconds. - Merge unfinished work into the main branch behind a

### bm25 h8 [held-out]
Q: A task scheduled for 2:30 at night didn't run on the day the clocks changed. Why?

Old:
  cited
  - CLAIM [40]: A job scheduled for 02:30 local time does not run on the night the clocks skip from 02:00 to 03:00, and runs twice on the night they fall back, depending on the scheduler.
    > cites 40: Think about time zones and daylight saving time. A job scheduled for 02:30 local time does not run on the night the clocks skip from 02:00 to 03:00, and runs twice on the night they fall back, depending on the scheduler. Schedule jobs in UTC unless they truly must follow local business hours, and test what happens on the transition days when they do. Make every job safe to run again. Jobs are retried after crashes and started by hand during incidents. A job that sends invoices should record whic

New:
  cited
  - CLAIM [40]: A job scheduled for 02:30 local time does not run on the night the clocks skip from 02:00 to 03:00, and runs twice on the night they fall back, depending on the scheduler.
    > cites 40: Think about time zones and daylight saving time. A job scheduled for 02:30 local time does not run on the night the clocks skip from 02:00 to 03:00, and runs twice on the night they fall back, depending on the scheduler. Schedule jobs in UTC unless they truly must follow local business hours, and test what happens on the transition days when they do. Make every job safe to run again. Jobs are retried after crashes and started by hand during incidents. A job that sends invoices should record whic

### bm25 pa1 [partial] (changed)
Q: How often should we run restore drills, and which backup software should we buy?

Old:
  abstained

New:
  cited
  - CLAIM [7]: Schedule a restore drill at least once a quarter.
    > cites 7: Chapter 2. Data Backups and Restore Drills A backup you have never restored is a hope, not a backup. Schedule a restore drill at least once a quarter: take last night's backup, restore it into a scratch environment, and run a few queries that prove the data is complete. Follow the 3-2-1 rule. Keep three copies of the data, on two different kinds of storage, with one copy in another location. A second disk in the same machine protects against a failed drive but not against a fire, a deleted cloud

### bm25 pa2 [partial]
Q: What should a liveness check avoid calling, and which monitoring vendor should we use for it?

Old:
  abstained

New:
  abstained

### bm25 pa3 [partial]
Q: What status code should our rate limiter return, and how many requests per minute should each customer get?

Old:
  cited
  - CLAIM [17]: Reject excess requests with status 429 Too Many Requests.
    > cites 17: Reject excess requests with status 429 Too Many Requests and a Retry-After header that says how many seconds to wait. Well-behaved clients slow down; badly behaved ones at least receive a cheap answer instead of tying up a worker. Choose the key carefully. Limiting by IP address treats everyone behind one office or mobile carrier gateway as a single client. Limiting by account or API key is fairer for signed-in traffic, with a stricter per-address limit for login and signup pages, which attract

New:
  cited
  - CLAIM [17]: Reject excess requests with status 429 Too Many Requests.
    > cites 17: Reject excess requests with status 429 Too Many Requests and a Retry-After header that says how many seconds to wait. Well-behaved clients slow down; badly behaved ones at least receive a cheap answer instead of tying up a worker. Choose the key carefully. Limiting by IP address treats everyone behind one office or mobile carrier gateway as a single client. Limiting by account or API key is fairer for signed-in traffic, with a stricter per-address limit for login and signup pages, which attract

### bm25 pa4 [partial] (changed)
Q: How should we store timestamps, and which JavaScript date library should we use?

Old:
  abstained

New:
  cited
  - CLAIM [42]: Store an instant in UTC together with the time zone name, such as Europe/Bucharest, not a fixed offset such as +02:00.
    > cites 42: Server clocks drift. Run a time synchronisation service such as NTP or chrony on every machine and alert when the offset grows beyond a few hundred milliseconds. Signed tokens, certificates and distributed locks all compare timestamps, and a clock that is minutes off produces failures that look like security problems. Use a monotonic clock to measure durations. The wall clock can jump backwards when it is corrected, so a timer based on it can report a negative duration or never fire.

### bm25 pa5 [partial] (changed)
Q: How long should we keep idempotency keys, and how should we handle refunds?

Old:
  abstained

New:
  cited
  - CLAIM [27]: Keep keys for at least as long as clients may retry, typically a day.
    > cites 27: Idempotency Keys An operation is idempotent when doing it twice has the same effect as doing it once. Setting a field to a value is idempotent; adding an amount to a balance is not. Networks make this distinction urgent: when a request times out, the client cannot tell whether the server never received it or processed it and lost the reply. An idempotency key lets the server answer that question. The client generates a unique key, such as a random UUID, for each logical operation and sends it wi

### bm25 pa6 [partial]
Q: Why track p99 latency instead of the average, and what p99 target should our checkout page have?

Old:
  cited
  - CLAIM [35]: Track at least p50, p95 and p99 for every important endpoint.
    > cites 35: Latency Percentiles Averages hide the experience of the users who suffer most. If ninety-nine requests take 50 milliseconds and one takes five seconds, the average is about 100 milliseconds, which describes nobody's actual experience. Measure percentiles instead. The median, or p50, is the time within which half the requests finish. The p99 is the time within which ninety-nine percent finish; the slowest one percent take longer. Track at least p50, p95 and p99 for every important endpoint.

New:
  cited
  - CLAIM [35]: Track at least p50, p95 and p99 for every important endpoint.
    > cites 35: Latency Percentiles Averages hide the experience of the users who suffer most. If ninety-nine requests take 50 milliseconds and one takes five seconds, the average is about 100 milliseconds, which describes nobody's actual experience. Measure percentiles instead. The median, or p50, is the time within which half the requests finish. The p99 is the time within which ninety-nine percent finish; the slowest one percent take longer. Track at least p50, p95 and p99 for every important endpoint.

### bm25 s01-reader [reader] (changed)
Q: The platform keeps restarting all my app instances whenever the database blips. What am I doing wrong?

Old:
  cited
  - CLAIM [1]: Do not call the database from a liveness check because when the database has a short outage, every copy of the service fails its liveness check at once and the platform restarts all of them, which turns a brief database problem into a full outage.
    > cites 1: Chapter 1. Before You Deploy Health Checks A health check is a small endpoint that tells the platform whether a process can do its job. Most orchestrators ask two separate questions, and it pays to answer them separately. A liveness check answers "is this process stuck?" It should be cheap and depend on nothing outside the process. If it fails several times in a row, the platform kills the process and starts a new one. Do not call the database from a liveness check: when the database has a short

New:
  cited
  - CLAIM [1]: Do not call the database from a liveness check: when the database has a short outage, every copy of the service fails its liveness check at once and the platform restarts all of them, which turns a brief database problem into a full outage.
    > cites 1: Chapter 1. Before You Deploy Health Checks A health check is a small endpoint that tells the platform whether a process can do its job. Most orchestrators ask two separate questions, and it pays to answer them separately. A liveness check answers "is this process stuck?" It should be cheap and depend on nothing outside the process. If it fails several times in a row, the platform kills the process and starts a new one. Do not call the database from a liveness check: when the database has a short

### bm25 s02-reader [reader]
Q: Users see a burst of failed requests every time we release a new version. How do I stop that?

Old:
  cited
  - CLAIM [2]: On SIGTERM, fail your readiness check so the load balancer stops routing new requests to it.
    > cites 2: Skipping the first step is the usual cause of a burst of failed requests on every deploy: the process is already closing while the load balancer still believes it is healthy. A short pause of a few seconds between failing readiness and closing the socket gives the load balancer time to notice. Long-lived connections such as WebSockets need a separate rule. Tell clients to reconnect, then close the connections in small batches rather than all at once, or the remaining processes receive every reco

New:
  cited
  - CLAIM [2]: On SIGTERM, fail your readiness check so the load balancer stops routing new requests to it.
    > cites 2: Skipping the first step is the usual cause of a burst of failed requests on every deploy: the process is already closing while the load balancer still believes it is healthy. A short pause of a few seconds between failing readiness and closing the socket gives the load balancer time to notice. Long-lived connections such as WebSockets need a separate rule. Tell clients to reconnect, then close the connections in small batches rather than all at once, or the remaining processes receive every reco

### bm25 s04-reader [reader] (changed)
Q: How can I be confident that my saved copies of the data will actually work when I need them?

Old:
  cited elsewhere
  - CLAIM [10]: Promote a replica in another region to take over if the primary's region fails, but practice this promotion beforehand because any writes that had not yet reached the replica are lost.
    > cites 10: A replica in another region can take over if the primary's region fails, but promoting it is a decision with consequences: any writes that had not yet reached the replica are lost. Practise the promotion before you need it. Every replica holds a full copy of the data. Replicas spread the reading work; they do nothing to reduce the size of the data each server must store.

New:
  cited elsewhere
  - CLAIM [10]: Promoting a read replica in another region to take over if the primary fails is a decision with consequences: any writes that had not yet reached the replica are lost.
    > cites 10: A replica in another region can take over if the primary's region fails, but promoting it is a decision with consequences: any writes that had not yet reached the replica are lost. Practise the promotion before you need it. Every replica holds a full copy of the data. Replicas spread the reading work; they do nothing to reduce the size of the data each server must store.

### bm25 s05-reader [reader]
Q: How can I change the database table layout without breaking the old version of the app that is still running?

Old:
  cited
  - CLAIM [8]: Use the expand and contract pattern for changes that are not purely additive, which involves adding a new column while having the application write to both columns, backfilling existing values into the new column in small batches, switching reads to the new column once every running version writes both, and finally stopping writing to the old column and dropping it.
    > cites 8: Schema Migrations A schema migration changes the structure of the database: adding a column, renaming a table, changing a type. During a deploy, old and new versions of the application run side by side for a while, so every migration must work with both. Use the expand and contract pattern for changes that are not purely additive. To rename a column: 1. Expand: add the new column, and have the application write to both columns. 2. Backfill: copy existing values into the new column in small batch

New:
  cited
  - CLAIM [8]: Use the expand and contract pattern for changes that are not purely additive, which involves adding a new column while having the application write to both columns, backfilling existing values into the new column in small batches, switching reads to the new column once every running version writes both, and finally stopping writing to the old column and dropping it.
    > cites 8: Schema Migrations A schema migration changes the structure of the database: adding a column, renaming a table, changing a type. During a deploy, old and new versions of the application run side by side for a while, so every migration must work with both. Use the expand and contract pattern for changes that are not purely additive. To rename a column: 1. Expand: add the new column, and have the application write to both columns. 2. Backfill: copy existing values into the new column in small batch

### bm25 s06-reader [reader] (changed)
Q: After we added more app servers, the database started refusing new clients. Why?

Old:
  cited
  - CLAIM [9]: Every copy of the service has its own pool, so adding copies increases the total number of open connections which can exceed the database server's limit.
    > cites 9: Connection Pooling Opening a database connection is expensive: a network round trip, authentication, and often a new process on the database server. A connection pool opens a fixed number of connections once and lends them to requests. The pool size is a limit on concurrency, not a speed setting. A database with eight cores rarely does useful work on more than a few dozen queries at once, so a pool of hundreds of connections mostly adds contention. Start small, measure, and grow only while throu

New:
  cited
  - CLAIM [9]: Every copy of the service has its own connection pool, so adding copies increases the total number of open connections; if these exceed what the database accepts, requests wait for a free connection and eventually time out.
    > cites 9: Connection Pooling Opening a database connection is expensive: a network round trip, authentication, and often a new process on the database server. A connection pool opens a fixed number of connections once and lends them to requests. The pool size is a limit on concurrency, not a speed setting. A database with eight cores rarely does useful work on more than a few dozen queries at once, so a pool of hundreds of connections mostly adds contention. Start small, measure, and grow only while throu

### bm25 s07-reader [reader] (changed)
Q: Visitors get a security warning saying our site isn't safe anymore, even though we didn't change anything. What happened?

Old:
  cited elsewhere
  - CLAIM [33]: Keep personal data and secrets out of logs; never log passwords, tokens, or full request bodies from login and payment forms.
    > cites 33: Choose levels consistently. Error means someone may need to act. Warning means something unusual happened that the service handled. Info records normal events worth keeping, such as a deploy or a job finishing. Debug is for detail that is usually switched off. Keep personal data and secrets out of logs. Logs are copied to many systems and kept for a long time, often with wider access than the database. Log a user ID rather than an email address, and never log passwords, tokens, or full request b

New:
  abstained

### bm25 s08-reader [reader] (changed)
Q: We moved to a new server but some visitors still reach the old one hours later. How do we avoid this next time?

Old:
  cited
  - CLAIM [15]: Lower the TTL of DNS records to a few minutes before moving a service, wait at least one full old TTL for caches to pick up the short value, then make the switch and raise the TTL again a day later.
    > cites 15: DNS Records and TTL Every DNS answer carries a time to live, the number of seconds resolvers may cache it. A record with a TTL of one day can keep sending visitors to an old server for a day after you change it. Before moving a service to a new address, lower the TTL of its records to a few minutes, then wait at least one full old TTL so that caches everywhere pick up the short value. Make the switch, confirm the new server is healthy, and raise the TTL again a day later.

New:
  cited
  - CLAIM [15]: Lower the TTL of its records to a few minutes, then wait at least one full old TTL so that caches everywhere pick up the short value.
    > cites 15: DNS Records and TTL Every DNS answer carries a time to live, the number of seconds resolvers may cache it. A record with a TTL of one day can keep sending visitors to an old server for a day after you change it. Before moving a service to a new address, lower the TTL of its records to a few minutes, then wait at least one full old TTL so that caches everywhere pick up the short value. Make the switch, confirm the new server is healthy, and raise the TTL again a day later.

### bm25 s10-reader [reader]
Q: One customer's script is flooding us with calls and slowing everyone else down. How do I cap it?

Old:
  cited
  - CLAIM [17]: Reject excess requests with status 429 Too Many Requests and a Retry-After header that says how many seconds to wait.
    > cites 17: Rate Limiting A rate limit protects a service from clients that send more requests than it can handle, whether by accident or on purpose. Without one, a single runaway script can slow the service for everyone. The token bucket is the most common algorithm. Each client has a bucket that holds up to a fixed number of tokens and refills at a steady rate. Every request takes a token; when the bucket is empty, the request is rejected. The bucket size allows short bursts, while the refill rate sets th

New:
  cited
  - CLAIM [17]: Reject excess requests with status 429 Too Many Requests and a Retry-After header that says how many seconds to wait.
    > cites 17: Rate Limiting A rate limit protects a service from clients that send more requests than it can handle, whether by accident or on purpose. Without one, a single runaway script can slow the service for everyone. The token bucket is the most common algorithm. Each client has a bucket that holds up to a fixed number of tokens and refills at a steady rate. Every request takes a token; when the bucket is empty, the request is rejected. The bucket size allows short bursts, while the refill rate sets th

### bm25 s11-reader [reader]
Q: When a service we depend on hangs, our whole app freezes instead of showing an error. Why?

Old:
  cited
  - CLAIM [24]: Without a timeout, a dependency that stops answering does not produce an error; it produces requests that wait forever, each holding a thread, a connection or memory, until the service itself stops responding.
    > cites 24: Chapter 4. Failure Timeouts Every call that crosses a network needs a timeout. Without one, a dependency that stops answering does not produce an error; it produces requests that wait forever, each holding a thread, a connection or memory, until the service itself stops responding. Set two limits on each call. The connect timeout covers establishing the connection and can be short, often a second. The read timeout covers waiting for the response and should reflect how long the dependency normall

New:
  cited
  - CLAIM [24]: Without a timeout, a dependency that stops answering does not produce an error; it produces requests that wait forever, each holding a thread, a connection or memory, until the service itself stops responding.
    > cites 24: Chapter 4. Failure Timeouts Every call that crosses a network needs a timeout. Without one, a dependency that stops answering does not produce an error; it produces requests that wait forever, each holding a thread, a connection or memory, until the service itself stops responding. Set two limits on each call. The connect timeout covers establishing the connection and can be short, often a second. The read timeout covers waiting for the response and should reflect how long the dependency normall

### bm25 s12-reader [reader]
Q: After an outage, all our clients reconnect at the same instant and knock the server over again. How do I prevent that?

Old:
  cited
  - CLAIM [25]: Add jitter: randomise each delay. With full jitter, each client waits a random time between zero and the current backoff ceiling.
    > cites 25: Backoff alone is not enough when many clients fail at the same moment. If a thousand clients lose their connections when a server restarts, and all of them wait exactly 100 milliseconds, then 200, they return in synchronised waves that knock the recovering server over again. This is the thundering herd problem. Add jitter: randomise each delay. With full jitter, each client waits a random time between zero and the current backoff ceiling.

New:
  cited
  - CLAIM [25]: Add jitter: randomise each delay. With full jitter, each client waits a random time between zero and the current backoff ceiling.
    > cites 25: Backoff alone is not enough when many clients fail at the same moment. If a thousand clients lose their connections when a server restarts, and all of them wait exactly 100 milliseconds, then 200, they return in synchronised waves that knock the recovering server over again. This is the thundering herd problem. Add jitter: randomise each delay. With full jitter, each client waits a random time between zero and the current backoff ceiling.

### bm25 s13-reader [reader]
Q: A customer was billed twice after pressing the pay button again when the page seemed stuck. How do we make sure it only happens once?

Old:
  cited
  - CLAIM [27]: Use an idempotency key, such as a random UUID, for each logical operation and send it with every attempt so the server returns the stored result instead of performing the operation again.
    > cites 27: POST /charges Idempotency-Key: 9f1c2d7e-41b6-4a83-b0d2-6f0e5a7c3b18 The server stores the key with the result of the first request that used it. When a request arrives with a key it has seen, it returns the stored result instead of performing the operation again. A customer who taps "Pay" twice, or a client that retries after a timeout, is charged once. Store the key and the result in the same transaction as the operation itself, or a crash between the two reopens the gap. Keep keys for at least

New:
  cited
  - CLAIM [27]: Use an idempotency key, such as a random UUID, for each logical operation and send it with every attempt so the server returns the stored result instead of performing the operation again.
    > cites 27: POST /charges Idempotency-Key: 9f1c2d7e-41b6-4a83-b0d2-6f0e5a7c3b18 The server stores the key with the result of the first request that used it. When a request arrives with a key it has seen, it returns the stored result instead of performing the operation again. A customer who taps "Pay" twice, or a client that retries after a timeout, is charged once. Store the key and the result in the same transaction as the operation itself, or a crash between the two reopens the gap. Keep keys for at least

### bm25 s15-reader [reader] (changed)
Q: How can I trace one user's failed request as it passes through several of our services?

Old:
  cited
  - CLAIM [33]: Generate a request ID at the edge of the system, pass it to every service the request touches, and include it in every log line so that a single search shows the whole path of one failing request across all services.
    > cites 33: Chapter 5. Observing Structured Logging Write logs as structured records, one JSON object per line, rather than as free-form sentences. Structured fields can be filtered and counted by a log system without fragile regular expressions. {"ts":"2024-05-02T09:14:03Z","level":"error","request_id":"r-7c1e", "route":"/checkout","status":502,"upstream":"payments","duration_ms":3001} Generate a request ID at the edge of the system, pass it to every service the request touches, and include it in every log

New:
  cited
  - CLAIM [33]: Generate a request ID at the edge of the system, pass it to every service the request touches, and include it in every log line. Then a single search shows the whole path of one failing request across all services.
    > cites 33: Chapter 5. Observing Structured Logging Write logs as structured records, one JSON object per line, rather than as free-form sentences. Structured fields can be filtered and counted by a log system without fragile regular expressions. {"ts":"2024-05-02T09:14:03Z","level":"error","request_id":"r-7c1e", "route":"/checkout","status":502,"upstream":"payments","duration_ms":3001} Generate a request ID at the edge of the system, pass it to every service the request touches, and include it in every log

### bm25 s17-reader [reader]
Q: Our dashboard says pages load fast on average, but some people complain the site is slow. Which number should we watch?

Old:
  cited
  - CLAIM [35]: Track at least p50, p95 and p99 for every important endpoint because averages hide the experience of users who suffer most.
    > cites 35: The slow tail matters more than it seems. A page that makes twenty backend calls is slowed by whichever call is slowest, so a call that is slow one time in a hundred slows nearly one page view in five. Percentiles cannot be averaged. The p99 of a whole cluster is not the mean of each server's p99. Record latencies in histograms, which can be merged across servers and over time, and compute percentiles from the merged histogram.

New:
  cited
  - CLAIM [35]: Track at least p50, p95 and p99 for every important endpoint because averages hide the experience of users who suffer most.
    > cites 35: The slow tail matters more than it seems. A page that makes twenty backend calls is slowed by whichever call is slowest, so a call that is slow one time in a hundred slows nearly one page view in five. Percentiles cannot be averaged. The p99 of a whole cluster is not the mean of each server's p99. Record latencies in histograms, which can be merged across servers and over time, and compute percentiles from the merged histogram.

### bm25 s18-reader [reader]
Q: Our team gets woken up at night by warnings that turn out not to matter. What should be allowed to wake someone?

Old:
  cited
  - CLAIM [36]: Every alert that pages a person should be urgent, actionable and real.
    > cites 36: Alerting on Symptoms Alert on symptoms that users notice, not on every internal cause. Users notice errors, slowness and missing data; they do not notice high CPU on one server while requests are still fast. An alert on CPU wakes someone for a condition that may need no action at all. Every alert that pages a person should be urgent, actionable and real. If the right response to an alert is to look at it and go back to sleep, change it into a ticket for working hours or delete it. Too many point

New:
  cited
  - CLAIM [36]: Every alert that pages a person should be urgent, actionable and real.
    > cites 36: Alerting on Symptoms Alert on symptoms that users notice, not on every internal cause. Users notice errors, slowness and missing data; they do not notice high CPU on one server while requests are still fast. An alert on CPU wakes someone for a condition that may need no action at all. Every alert that pages a person should be urgent, actionable and real. If the right response to an alert is to look at it and go back to sleep, change it into a ticket for working hours or delete it. Too many point

### bm25 s19-reader [reader]
Q: Our nightly script quietly stopped running weeks ago and nobody noticed. How do we catch that?

Old:
  cited
  - CLAIM [40]: Have each run send a heartbeat to a monitoring service when it finishes, and alert when the expected heartbeat does not arrive.
    > cites 40: Chapter 6. Operations Scheduled Jobs Scheduled jobs, such as nightly reports, cleanup tasks and invoice runs, fail quietly. Nobody is watching at three in the morning, and a job that has stopped running produces no error at all. Plan for that silence from the start. Report success, not only failure. Have each run send a heartbeat to a monitoring service when it finishes, and alert when the expected heartbeat does not arrive. This catches a job that crashed, a job that was never started because t

New:
  cited
  - CLAIM [40]: Have each run send a heartbeat to a monitoring service when it finishes, and alert when the expected heartbeat does not arrive.
    > cites 40: Chapter 6. Operations Scheduled Jobs Scheduled jobs, such as nightly reports, cleanup tasks and invoice runs, fail quietly. Nobody is watching at three in the morning, and a job that has stopped running produces no error at all. Plan for that silence from the start. Report success, not only failure. Have each run send a heartbeat to a monitoring service when it finishes, and alert when the expected heartbeat does not arrive. This catches a job that crashed, a job that was never started because t

### bm25 s22-reader [reader] (changed)
Q: After a big outage, how should the team look back on what went wrong without people getting defensive?

Old:
  cited
  - CLAIM [44]: Hold a written incident review within a few days after a serious failure to ensure memories are fresh.
    > cites 44: Share the review widely. Other teams learn from incidents they did not have.
  - CLAIM [44]: Assume everyone acted reasonably given what they knew at the time to avoid blame and prevent people from leaving out important details.
    > cites 44: Share the review widely. Other teams learn from incidents they did not have.

New:
  cited
  - CLAIM [44]: Hold a written incident review within a few days while memories are fresh.
    > cites 44: Share the review widely. Other teams learn from incidents they did not have.
  - CLAIM [44]: Assume that everyone acted reasonably given what they knew at the time to avoid blame.
    > cites 44: Share the review widely. Other teams learn from incidents they did not have.

### bm25 u1 [unsupported]
Q: How do I configure Kubernetes horizontal pod autoscaling?

Old:
  abstained

New:
  abstained

### bm25 u2 [unsupported]
Q: Which payment provider does the book recommend for card processing?

Old:
  abstained

New:
  abstained

### bm25 u3 [unsupported]
Q: How do I set up SPF and DKIM records so our email isn't marked as spam?

Old:
  abstained

New:
  abstained

### bm25 u4 [unsupported]
Q: How should I design a GraphQL schema for a public API?

Old:
  abstained

New:
  abstained

### bm25 u5 [unsupported]
Q: How long should an on-call rotation be, and how should new engineers be trained for it?

Old:
  abstained

New:
  abstained

### bm25 u6 [unsupported]
Q: What is the best way to shard a database across regions?

Old:
  abstained

New:
  abstained

### hybrid c1-two-sections [multi] (changed)
Q: How should retries and idempotency keys be combined so a timed-out payment can be retried safely?

Old:
  cited
  - CLAIM [27]: The client generates a unique key, such as a random UUID, for each logical operation and sends it with every attempt.
    > cites 27: Idempotency Keys An operation is idempotent when doing it twice has the same effect as doing it once. Setting a field to a value is idempotent; adding an amount to a balance is not. Networks make this distinction urgent: when a request times out, the client cannot tell whether the server never received it or processed it and lost the reply. An idempotency key lets the server answer that question. The client generates a unique key, such as a random UUID, for each logical operation and sends it wi
  - CLAIM [27]: When a request arrives with a key it has seen, the server returns the stored result instead of performing the operation again.
    > cites 27: Idempotency Keys An operation is idempotent when doing it twice has the same effect as doing it once. Setting a field to a value is idempotent; adding an amount to a balance is not. Networks make this distinction urgent: when a request times out, the client cannot tell whether the server never received it or processed it and lost the reply. An idempotency key lets the server answer that question. The client generates a unique key, such as a random UUID, for each logical operation and sends it wi
  - CLAIM [25]: Retry only operations that are safe to repeat; creating an order is not safe unless the server can recognize the second attempt as a duplicate of the first using idempotency keys.
    > cites 25: Retry only operations that are safe to repeat. Reading data is safe. Creating an order is not, unless the server can recognise the second attempt as a duplicate of the first; the section on idempotency keys explains how. Wait longer after each failure. Exponential backoff doubles the delay each time: 100 milliseconds, then 200, 400, 800. Cap both the delay and the number of attempts, usually at three to five tries, and give up within the caller's overall deadline.

New:
  cited
  - CLAIM [27]: The client generates a unique key, such as a random UUID, for each logical operation and sends it with every attempt.
    > cites 27: Idempotency Keys An operation is idempotent when doing it twice has the same effect as doing it once. Setting a field to a value is idempotent; adding an amount to a balance is not. Networks make this distinction urgent: when a request times out, the client cannot tell whether the server never received it or processed it and lost the reply. An idempotency key lets the server answer that question. The client generates a unique key, such as a random UUID, for each logical operation and sends it wi
  - CLAIM [27]: When a request arrives with a key the server has seen, it returns the stored result instead of performing the operation again.
    > cites 27: Idempotency Keys An operation is idempotent when doing it twice has the same effect as doing it once. Setting a field to a value is idempotent; adding an amount to a balance is not. Networks make this distinction urgent: when a request times out, the client cannot tell whether the server never received it or processed it and lost the reply. An idempotency key lets the server answer that question. The client generates a unique key, such as a random UUID, for each logical operation and sends it wi
  - CLAIM [25]: Retry only failures that may succeed next time. Connection errors, timeouts and 503 responses qualify.
    > cites 25: Retry only operations that are safe to repeat. Reading data is safe. Creating an order is not, unless the server can recognise the second attempt as a duplicate of the first; the section on idempotency keys explains how. Wait longer after each failure. Exponential backoff doubles the delay each time: 100 milliseconds, then 200, 400, 800. Cap both the delay and the number of attempts, usually at three to five tries, and give up within the caller's overall deadline.

### hybrid c2-two-sections [multi] (changed)
Q: How does the readiness check help a process shut down gracefully during a deploy?

Old:
  partly cited
  - CLAIM [2]: The process should fail its readiness check so the load balancer stops routing new requests to it, allowing time for the socket to close and in-flight requests to finish before SIGKILL.
    > cites 2: Graceful Shutdown Every deploy stops old processes, so the way a process stops matters as much as the way it starts. The platform first sends SIGTERM, waits for a grace period, and then sends SIGKILL, which cannot be caught. On SIGTERM a well-behaved service does four things in order: 1. Fail its readiness check, so the load balancer stops routing new requests to it. 2. Stop accepting new connections on its listening socket. 3. Let requests that are already in flight finish, up to a deadline sho

New:
  partly cited
  - CLAIM [2]: On SIGTERM, a well-behaved service fails its readiness check so the load balancer stops routing new requests to it.
    > cites 2: Graceful Shutdown Every deploy stops old processes, so the way a process stops matters as much as the way it starts. The platform first sends SIGTERM, waits for a grace period, and then sends SIGKILL, which cannot be caught. On SIGTERM a well-behaved service does four things in order: 1. Fail its readiness check, so the load balancer stops routing new requests to it. 2. Stop accepting new connections on its listening socket. 3. Let requests that are already in flight finish, up to a deadline sho

### hybrid h1 [held-out]
Q: Where should the database password live so it isn't sitting in our code?

Old:
  cited
  - CLAIM [3]: Load secrets from a secrets manager or from files readable only by the service account.
    > cites 3: Configuration and Secrets Keep configuration that differs between environments outside the code, usually in environment variables or a mounted file. The same build should run unchanged in staging and production; only its configuration changes. Secrets are configuration that would cause harm if read by the wrong person: database passwords, API tokens, signing keys. They need stricter handling than ordinary settings.

New:
  cited
  - CLAIM [3]: Load secrets from a secrets manager or from files readable only by the service account.
    > cites 3: Configuration and Secrets Keep configuration that differs between environments outside the code, usually in environment variables or a mounted file. The same build should run unchanged in staging and production; only its configuration changes. Secrets are configuration that would cause harm if read by the wrong person: database passwords, API tokens, signing keys. They need stricter handling than ordinary settings.

### hybrid h2 [held-out] (changed)
Q: Browsers keep showing an outdated version of our JavaScript after a release. How do we make them fetch the new one?

Old:
  cited
  - CLAIM [16]: Put a hash of the content in the file name, for example app.3f9a1c.js, and serve them with a long lifetime: Cache-Control: public, max-age=31536000, immutable.
    > cites 16: Because a new build produces new file names, browsers never keep an outdated script, and the year-long lifetime is safe. HTML pages and API responses change without changing their address, so they need validation instead. Send an ETag, a fingerprint of the response body. The browser repeats it in If-None-Match, and the server answers 304 Not Modified with no body when nothing changed, which saves bandwidth while keeping pages current.

New:
  cited
  - CLAIM [16]: Put a hash of the content in the file name, for example app.3f9a1c.js, and serve them with a long lifetime: Cache-Control: public, max-age=31536000, immutable
    > cites 16: Because a new build produces new file names, browsers never keep an outdated script, and the year-long lifetime is safe. HTML pages and API responses change without changing their address, so they need validation instead. Send an ETag, a fingerprint of the response body. The browser repeats it in If-None-Match, and the server answers 304 Not Modified with no body when nothing changed, which saves bandwidth while keeping pages current.

### hybrid h3 [held-out]
Q: When a dependency is down, how can we stop wasting time waiting on it and fail straight away?

Old:
  cited
  - CLAIM [28]: Use a circuit breaker to stop making calls to a failing dependency for a while so that calls fail immediately instead of waiting for a timeout.
    > cites 28: Circuit Breakers When a dependency is down, every call to it waits for a timeout before failing. A circuit breaker stops making those calls for a while and fails immediately instead, which frees the caller's threads and gives the dependency room to recover. The breaker has three states. Closed is normal operation: calls go through and the breaker counts failures. When failures exceed a threshold within a time window, for example half of the calls in the last ten seconds, the breaker opens. While

New:
  cited
  - CLAIM [28]: Use a circuit breaker to stop making calls to a failing dependency for a while so that calls fail immediately instead of waiting for a timeout.
    > cites 28: Circuit Breakers When a dependency is down, every call to it waits for a timeout before failing. A circuit breaker stops making those calls for a while and fails immediately instead, which frees the caller's threads and gives the dependency room to recover. The breaker has three states. Closed is normal operation: calls go through and the breaker counts failures. When failures exceed a threshold within a time window, for example half of the calls in the last ten seconds, the breaker opens. While

### hybrid h4 [held-out] (changed)
Q: Our server crashed because the hard drive filled up with old text output from the app. How do we keep that under control?

Old:
  cited
  - CLAIM [34]: Rotate log files by size or by day, compress the old ones, and delete them after a fixed number of days.
    > cites 34: /var/log/myapp/*.log { daily rotate 14 compress missingok copytruncate } Use copytruncate, or tell the process to reopen its files after rotation. Otherwise the process keeps writing to the renamed file, and deleting it does not free the space, because the file stays allocated while a process holds it open. Alert on free disk space before it reaches zero, for example when less than fifteen percent remains, and alert on the rate of change too. A disk that is filling quickly needs attention long b
  - CLAIM [34]: On Linux, use logrotate with a configuration that includes daily rotation, keeping 14 copies, compression, missingok, and copytruncate.
    > cites 34: /var/log/myapp/*.log { daily rotate 14 compress missingok copytruncate } Use copytruncate, or tell the process to reopen its files after rotation. Otherwise the process keeps writing to the renamed file, and deleting it does not free the space, because the file stays allocated while a process holds it open. Alert on free disk space before it reaches zero, for example when less than fifteen percent remains, and alert on the rate of change too. A disk that is filling quickly needs attention long b
  - CLAIM [34]: Use copytruncate, or tell the process to reopen its files after rotation, otherwise the process keeps writing to the renamed file and deleting it does not free the space.
    > cites 34: /var/log/myapp/*.log { daily rotate 14 compress missingok copytruncate } Use copytruncate, or tell the process to reopen its files after rotation. Otherwise the process keeps writing to the renamed file, and deleting it does not free the space, because the file stays allocated while a process holds it open. Alert on free disk space before it reaches zero, for example when less than fifteen percent remains, and alert on the rate of change too. A disk that is filling quickly needs attention long b

New:
  cited
  - CLAIM [34]: Rotate log files by size or by day, compress the old ones, and delete them after a fixed number of days.
    > cites 34: /var/log/myapp/*.log { daily rotate 14 compress missingok copytruncate } Use copytruncate, or tell the process to reopen its files after rotation. Otherwise the process keeps writing to the renamed file, and deleting it does not free the space, because the file stays allocated while a process holds it open. Alert on free disk space before it reaches zero, for example when less than fifteen percent remains, and alert on the rate of change too. A disk that is filling quickly needs attention long b
  - CLAIM [34]: On Linux, use logrotate with a configuration that includes daily rotation, keeping 14 copies, compression, missingok, and copytruncate to ensure the process reopens its files after rotation so deleting the file frees the space.
    > cites 34: /var/log/myapp/*.log { daily rotate 14 compress missingok copytruncate } Use copytruncate, or tell the process to reopen its files after rotation. Otherwise the process keeps writing to the renamed file, and deleting it does not free the space, because the file stays allocated while a process holds it open. Alert on free disk space before it reaches zero, for example when less than fifteen percent remains, and alert on the rate of change too. A disk that is filling quickly needs attention long b

### hybrid h5 [held-out]
Q: Timestamps in our app are off by an hour for some users twice a year. How should we store times?

Old:
  cited
  - CLAIM [42]: Store and compare times in UTC. Convert to a local time zone only when showing a time to a person, using the time zone of that person or of the place the event concerns.
    > cites 42: Clocks and Time Zones Store and compare times in UTC. Convert to a local time zone only when showing a time to a person, using the time zone of that person or of the place the event concerns. A local time alone is ambiguous. On the night daylight saving time ends, 01:30 happens twice in many regions, and on the night it begins some local times never happen at all. Store an instant in UTC together with the time zone name, such as Europe/Bucharest, not a fixed offset such as +02:00, because offset

New:
  cited
  - CLAIM [42]: Store and compare times in UTC. Convert to a local time zone only when showing a time to a person, using the time zone of that person or of the place the event concerns.
    > cites 42: Clocks and Time Zones Store and compare times in UTC. Convert to a local time zone only when showing a time to a person, using the time zone of that person or of the place the event concerns. A local time alone is ambiguous. On the night daylight saving time ends, 01:30 happens twice in many regions, and on the night it begins some local times never happen at all. Store an instant in UTC together with the time zone name, such as Europe/Bucharest, not a fixed offset such as +02:00, because offset

### hybrid h6 [held-out]
Q: Our service uses more and more RAM over a few days until it gets killed. How do we find the cause?

Old:
  cited
  - CLAIM [43]: Take two heap snapshots some time apart under realistic traffic and compare them to identify objects whose count grows between snapshots.
    > cites 43: To find the leak, take two heap snapshots some time apart under realistic traffic and compare them. The objects whose count grows between snapshots, and the references that keep them alive, point to the code responsible. Graph memory per process over days, not hours. A slow leak is easy to miss on a one-hour chart and obvious on a one-week chart. Restarting processes on a schedule hides a leak for a while, but it is a workaround, not a fix.

New:
  cited
  - CLAIM [43]: Take two heap snapshots some time apart under realistic traffic and compare them to identify objects whose count grows between snapshots.
    > cites 43: To find the leak, take two heap snapshots some time apart under realistic traffic and compare them. The objects whose count grows between snapshots, and the references that keep them alive, point to the code responsible. Graph memory per process over days, not hours. A slow leak is easy to miss on a one-hour chart and obvious on a one-week chart. Restarting processes on a schedule hides a leak for a while, but it is a workaround, not a fix.

### hybrid h7 [held-out] (changed)
Q: How can we turn on a new feature for a small share of users first, without shipping a new build?

Old:
  cited
  - CLAIM [45]: Use a feature flag to release a feature gradually by enabling it for a small percentage of users while watching error rates.
    > cites 45: Feature Flags A feature flag is a setting, checked at runtime, that turns a piece of behaviour on or off without a deploy. Flags separate deploying code from releasing a feature to users. Flags have several common uses: - Release a feature gradually: enable it for staff, then one percent of users, then everyone, watching error rates at each step. - Keep a kill switch for risky code paths, so a misbehaving feature can be turned off in seconds. - Merge unfinished work into the main branch behind a

New:
  cited
  - CLAIM [45]: Release a feature gradually: enable it for staff, then one percent of users, then everyone, watching error rates at each step.
    > cites 45: Feature Flags A feature flag is a setting, checked at runtime, that turns a piece of behaviour on or off without a deploy. Flags separate deploying code from releasing a feature to users. Flags have several common uses: - Release a feature gradually: enable it for staff, then one percent of users, then everyone, watching error rates at each step. - Keep a kill switch for risky code paths, so a misbehaving feature can be turned off in seconds. - Merge unfinished work into the main branch behind a

### hybrid h8 [held-out]
Q: A task scheduled for 2:30 at night didn't run on the day the clocks changed. Why?

Old:
  cited
  - CLAIM [40]: A job scheduled for 02:30 local time does not run on the night the clocks skip from 02:00 to 03:00, and runs twice on the night they fall back, depending on the scheduler.
    > cites 40: Think about time zones and daylight saving time. A job scheduled for 02:30 local time does not run on the night the clocks skip from 02:00 to 03:00, and runs twice on the night they fall back, depending on the scheduler. Schedule jobs in UTC unless they truly must follow local business hours, and test what happens on the transition days when they do. Make every job safe to run again. Jobs are retried after crashes and started by hand during incidents. A job that sends invoices should record whic

New:
  cited
  - CLAIM [40]: A job scheduled for 02:30 local time does not run on the night the clocks skip from 02:00 to 03:00, and runs twice on the night they fall back, depending on the scheduler.
    > cites 40: Think about time zones and daylight saving time. A job scheduled for 02:30 local time does not run on the night the clocks skip from 02:00 to 03:00, and runs twice on the night they fall back, depending on the scheduler. Schedule jobs in UTC unless they truly must follow local business hours, and test what happens on the transition days when they do. Make every job safe to run again. Jobs are retried after crashes and started by hand during incidents. A job that sends invoices should record whic

### hybrid pa1 [partial] (changed)
Q: How often should we run restore drills, and which backup software should we buy?

Old:
  abstained

New:
  cited
  - CLAIM [7]: Schedule a restore drill at least once a quarter.
    > cites 7: Chapter 2. Data Backups and Restore Drills A backup you have never restored is a hope, not a backup. Schedule a restore drill at least once a quarter: take last night's backup, restore it into a scratch environment, and run a few queries that prove the data is complete. Follow the 3-2-1 rule. Keep three copies of the data, on two different kinds of storage, with one copy in another location. A second disk in the same machine protects against a failed drive but not against a fire, a deleted cloud

### hybrid pa2 [partial]
Q: What should a liveness check avoid calling, and which monitoring vendor should we use for it?

Old:
  abstained

New:
  abstained

### hybrid pa3 [partial]
Q: What status code should our rate limiter return, and how many requests per minute should each customer get?

Old:
  cited
  - CLAIM [17]: Reject excess requests with status 429 Too Many Requests.
    > cites 17: Reject excess requests with status 429 Too Many Requests and a Retry-After header that says how many seconds to wait. Well-behaved clients slow down; badly behaved ones at least receive a cheap answer instead of tying up a worker. Choose the key carefully. Limiting by IP address treats everyone behind one office or mobile carrier gateway as a single client. Limiting by account or API key is fairer for signed-in traffic, with a stricter per-address limit for login and signup pages, which attract

New:
  cited
  - CLAIM [17]: Reject excess requests with status 429 Too Many Requests.
    > cites 17: Reject excess requests with status 429 Too Many Requests and a Retry-After header that says how many seconds to wait. Well-behaved clients slow down; badly behaved ones at least receive a cheap answer instead of tying up a worker. Choose the key carefully. Limiting by IP address treats everyone behind one office or mobile carrier gateway as a single client. Limiting by account or API key is fairer for signed-in traffic, with a stricter per-address limit for login and signup pages, which attract

### hybrid pa4 [partial] (changed)
Q: How should we store timestamps, and which JavaScript date library should we use?

Old:
  abstained

New:
  cited
  - CLAIM [42]: Store an instant in UTC together with the time zone name, such as Europe/Bucharest, not a fixed offset such as +02:00.
    > cites 42: Clocks and Time Zones Store and compare times in UTC. Convert to a local time zone only when showing a time to a person, using the time zone of that person or of the place the event concerns. A local time alone is ambiguous. On the night daylight saving time ends, 01:30 happens twice in many regions, and on the night it begins some local times never happen at all. Store an instant in UTC together with the time zone name, such as Europe/Bucharest, not a fixed offset such as +02:00, because offset

### hybrid pa5 [partial] (changed)
Q: How long should we keep idempotency keys, and how should we handle refunds?

Old:
  abstained

New:
  cited
  - CLAIM [27]: Keep idempotency keys for at least as long as clients may retry, typically a day.
    > cites 27: Idempotency Keys An operation is idempotent when doing it twice has the same effect as doing it once. Setting a field to a value is idempotent; adding an amount to a balance is not. Networks make this distinction urgent: when a request times out, the client cannot tell whether the server never received it or processed it and lost the reply. An idempotency key lets the server answer that question. The client generates a unique key, such as a random UUID, for each logical operation and sends it wi

### hybrid pa6 [partial] (changed)
Q: Why track p99 latency instead of the average, and what p99 target should our checkout page have?

Old:
  cited
  - CLAIM [35]: Track at least p50, p95 and p99 for every important endpoint.
    > cites 35: Latency Percentiles Averages hide the experience of the users who suffer most. If ninety-nine requests take 50 milliseconds and one takes five seconds, the average is about 100 milliseconds, which describes nobody's actual experience. Measure percentiles instead. The median, or p50, is the time within which half the requests finish. The p99 is the time within which ninety-nine percent finish; the slowest one percent take longer. Track at least p50, p95 and p99 for every important endpoint.

New:
  cited
  - CLAIM [35]: Track at least p50, p95 and p99 for every important endpoint because averages hide the experience of users who suffer most.
    > cites 35: Latency Percentiles Averages hide the experience of the users who suffer most. If ninety-nine requests take 50 milliseconds and one takes five seconds, the average is about 100 milliseconds, which describes nobody's actual experience. Measure percentiles instead. The median, or p50, is the time within which half the requests finish. The p99 is the time within which ninety-nine percent finish; the slowest one percent take longer. Track at least p50, p95 and p99 for every important endpoint.

### hybrid s01-reader [reader] (changed)
Q: The platform keeps restarting all my app instances whenever the database blips. What am I doing wrong?

Old:
  cited
  - CLAIM [1]: Do not call the database from a liveness check because when the database has a short outage, every copy of the service fails its liveness check at once and the platform restarts all of them.
    > cites 1: Chapter 1. Before You Deploy Health Checks A health check is a small endpoint that tells the platform whether a process can do its job. Most orchestrators ask two separate questions, and it pays to answer them separately. A liveness check answers "is this process stuck?" It should be cheap and depend on nothing outside the process. If it fails several times in a row, the platform kills the process and starts a new one. Do not call the database from a liveness check: when the database has a short

New:
  cited
  - CLAIM [1]: Do not call the database from a liveness check, because when the database has a short outage, every copy of the service fails its liveness check at once and the platform restarts all of them.
    > cites 1: Chapter 1. Before You Deploy Health Checks A health check is a small endpoint that tells the platform whether a process can do its job. Most orchestrators ask two separate questions, and it pays to answer them separately. A liveness check answers "is this process stuck?" It should be cheap and depend on nothing outside the process. If it fails several times in a row, the platform kills the process and starts a new one. Do not call the database from a liveness check: when the database has a short

### hybrid s02-reader [reader] (changed)
Q: Users see a burst of failed requests every time we release a new version. How do I stop that?

Old:
  cited
  - CLAIM [2]: Make the process fail its readiness check before closing its listening socket to prevent the load balancer from routing new requests while the service is shutting down.
    > cites 2: Skipping the first step is the usual cause of a burst of failed requests on every deploy: the process is already closing while the load balancer still believes it is healthy. A short pause of a few seconds between failing readiness and closing the socket gives the load balancer time to notice. Long-lived connections such as WebSockets need a separate rule. Tell clients to reconnect, then close the connections in small batches rather than all at once, or the remaining processes receive every reco

New:
  cited
  - CLAIM [2]: Make failing the readiness check the first step in your graceful shutdown sequence so the load balancer stops routing new requests before the process closes its socket.
    > cites 2: Skipping the first step is the usual cause of a burst of failed requests on every deploy: the process is already closing while the load balancer still believes it is healthy. A short pause of a few seconds between failing readiness and closing the socket gives the load balancer time to notice. Long-lived connections such as WebSockets need a separate rule. Tell clients to reconnect, then close the connections in small batches rather than all at once, or the remaining processes receive every reco

### hybrid s04-reader [reader]
Q: How can I be confident that my saved copies of the data will actually work when I need them?

Old:
  cited
  - CLAIM [7]: Schedule a restore drill at least once a quarter: take last night's backup, restore it into a scratch environment, and run a few queries that prove the data is complete.
    > cites 7: Chapter 2. Data Backups and Restore Drills A backup you have never restored is a hope, not a backup. Schedule a restore drill at least once a quarter: take last night's backup, restore it into a scratch environment, and run a few queries that prove the data is complete. Follow the 3-2-1 rule. Keep three copies of the data, on two different kinds of storage, with one copy in another location. A second disk in the same machine protects against a failed drive but not against a fire, a deleted cloud

New:
  cited
  - CLAIM [7]: Schedule a restore drill at least once a quarter: take last night's backup, restore it into a scratch environment, and run a few queries that prove the data is complete.
    > cites 7: Chapter 2. Data Backups and Restore Drills A backup you have never restored is a hope, not a backup. Schedule a restore drill at least once a quarter: take last night's backup, restore it into a scratch environment, and run a few queries that prove the data is complete. Follow the 3-2-1 rule. Keep three copies of the data, on two different kinds of storage, with one copy in another location. A second disk in the same machine protects against a failed drive but not against a fire, a deleted cloud

### hybrid s05-reader [reader] (changed)
Q: How can I change the database table layout without breaking the old version of the app that is still running?

Old:
  cited
  - CLAIM [8]: Use the expand and contract pattern for changes that are not purely additive, which involves adding a new column so the application writes to both columns, backfilling existing values into the new column in small batches, switching reads to the new column once every running version writes both, and finally stopping writing to the old column.
    > cites 8: Schema Migrations A schema migration changes the structure of the database: adding a column, renaming a table, changing a type. During a deploy, old and new versions of the application run side by side for a while, so every migration must work with both. Use the expand and contract pattern for changes that are not purely additive. To rename a column: 1. Expand: add the new column, and have the application write to both columns. 2. Backfill: copy existing values into the new column in small batch

New:
  cited
  - CLAIM [8]: Use the expand and contract pattern for changes that are not purely additive by adding a new column, having the application write to both columns, backfilling existing values in small batches, switching reads to the new column once every running version writes both, and finally stopping writing the old column and dropping it.
    > cites 8: Schema Migrations A schema migration changes the structure of the database: adding a column, renaming a table, changing a type. During a deploy, old and new versions of the application run side by side for a while, so every migration must work with both. Use the expand and contract pattern for changes that are not purely additive. To rename a column: 1. Expand: add the new column, and have the application write to both columns. 2. Backfill: copy existing values into the new column in small batch

### hybrid s06-reader [reader] (changed)
Q: After we added more app servers, the database started refusing new clients. Why?

Old:
  cited
  - CLAIM [9]: Every copy of the service has its own pool, so adding copies increases the total number of open connections which can exceed what many database servers accept.
    > cites 9: Remember that every copy of the service has its own pool. Twenty copies with a pool of fifty each can open a thousand connections, more than many database servers accept. When you add copies to handle more traffic, lower the per-copy pool size or put a shared pooler in front of the database. Pool exhaustion looks like a slow service rather than a broken one. Requests wait for a free connection, time out, and the logs show timeouts instead of database errors. Measure how long requests wait to bor

New:
  cited
  - CLAIM [9]: Every copy of the service has its own pool, so adding copies increases the total number of open connections; if these exceed what the database accepts, it will refuse new clients.
    > cites 9: Remember that every copy of the service has its own pool. Twenty copies with a pool of fifty each can open a thousand connections, more than many database servers accept. When you add copies to handle more traffic, lower the per-copy pool size or put a shared pooler in front of the database. Pool exhaustion looks like a slow service rather than a broken one. Requests wait for a free connection, time out, and the logs show timeouts instead of database errors. Measure how long requests wait to bor

### hybrid s07-reader [reader] (changed)
Q: Visitors get a security warning saying our site isn't safe anymore, even though we didn't change anything. What happened?

Old:
  cited
  - CLAIM [14]: A renewed certificate was written to disk but never loaded because the web server was not reloaded.
    > cites 14: Chapter 3. Traffic TLS Certificates and Renewal Browsers refuse to load a site whose certificate has expired, so an expired certificate is a complete outage that no code change caused. Certificates from automated authorities last ninety days or less, which makes renewal a routine job rather than a yearly chore. Automate renewal with an ACME client and renew when a third of the lifetime remains, not on the last day. That leaves several weeks to notice when renewal starts failing, for example afte

New:
  cited
  - CLAIM [14]: Browsers refuse to load a site whose certificate has expired, so an expired certificate is a complete outage that no code change caused.
    > cites 14: Chapter 3. Traffic TLS Certificates and Renewal Browsers refuse to load a site whose certificate has expired, so an expired certificate is a complete outage that no code change caused. Certificates from automated authorities last ninety days or less, which makes renewal a routine job rather than a yearly chore. Automate renewal with an ACME client and renew when a third of the lifetime remains, not on the last day. That leaves several weeks to notice when renewal starts failing, for example afte

### hybrid s08-reader [reader] (changed)
Q: We moved to a new server but some visitors still reach the old one hours later. How do we avoid this next time?

Old:
  cited
  - CLAIM [15]: Lower the TTL of DNS records to a few minutes before moving a service, then wait at least one full old TTL so that caches everywhere pick up the short value.
    > cites 15: DNS Records and TTL Every DNS answer carries a time to live, the number of seconds resolvers may cache it. A record with a TTL of one day can keep sending visitors to an old server for a day after you change it. Before moving a service to a new address, lower the TTL of its records to a few minutes, then wait at least one full old TTL so that caches everywhere pick up the short value. Make the switch, confirm the new server is healthy, and raise the TTL again a day later.

New:
  cited
  - CLAIM [15]: Lower the TTL of DNS records to a few minutes before moving the service, then wait at least one full old TTL so that caches everywhere pick up the short value.
    > cites 15: DNS Records and TTL Every DNS answer carries a time to live, the number of seconds resolvers may cache it. A record with a TTL of one day can keep sending visitors to an old server for a day after you change it. Before moving a service to a new address, lower the TTL of its records to a few minutes, then wait at least one full old TTL so that caches everywhere pick up the short value. Make the switch, confirm the new server is healthy, and raise the TTL again a day later.

### hybrid s10-reader [reader]
Q: One customer's script is flooding us with calls and slowing everyone else down. How do I cap it?

Old:
  cited
  - CLAIM [17]: Reject excess requests with status 429 Too Many Requests and a Retry-After header that says how many seconds to wait.
    > cites 17: Reject excess requests with status 429 Too Many Requests and a Retry-After header that says how many seconds to wait. Well-behaved clients slow down; badly behaved ones at least receive a cheap answer instead of tying up a worker. Choose the key carefully. Limiting by IP address treats everyone behind one office or mobile carrier gateway as a single client. Limiting by account or API key is fairer for signed-in traffic, with a stricter per-address limit for login and signup pages, which attract

New:
  cited
  - CLAIM [17]: Reject excess requests with status 429 Too Many Requests and a Retry-After header that says how many seconds to wait.
    > cites 17: Reject excess requests with status 429 Too Many Requests and a Retry-After header that says how many seconds to wait. Well-behaved clients slow down; badly behaved ones at least receive a cheap answer instead of tying up a worker. Choose the key carefully. Limiting by IP address treats everyone behind one office or mobile carrier gateway as a single client. Limiting by account or API key is fairer for signed-in traffic, with a stricter per-address limit for login and signup pages, which attract

### hybrid s11-reader [reader]
Q: When a service we depend on hangs, our whole app freezes instead of showing an error. Why?

Old:
  cited
  - CLAIM [24]: Without a timeout, a dependency that stops answering does not produce an error; it produces requests that wait forever, each holding a thread, a connection or memory, until the service itself stops responding.
    > cites 24: Chapter 4. Failure Timeouts Every call that crosses a network needs a timeout. Without one, a dependency that stops answering does not produce an error; it produces requests that wait forever, each holding a thread, a connection or memory, until the service itself stops responding. Set two limits on each call. The connect timeout covers establishing the connection and can be short, often a second. The read timeout covers waiting for the response and should reflect how long the dependency normall

New:
  cited
  - CLAIM [24]: Without a timeout, a dependency that stops answering does not produce an error; it produces requests that wait forever, each holding a thread, a connection or memory, until the service itself stops responding.
    > cites 24: Chapter 4. Failure Timeouts Every call that crosses a network needs a timeout. Without one, a dependency that stops answering does not produce an error; it produces requests that wait forever, each holding a thread, a connection or memory, until the service itself stops responding. Set two limits on each call. The connect timeout covers establishing the connection and can be short, often a second. The read timeout covers waiting for the response and should reflect how long the dependency normall

### hybrid s12-reader [reader]
Q: After an outage, all our clients reconnect at the same instant and knock the server over again. How do I prevent that?

Old:
  cited
  - CLAIM [25]: Add jitter: randomise each delay. With full jitter, each client waits a random time between zero and the current backoff ceiling.
    > cites 25: Backoff alone is not enough when many clients fail at the same moment. If a thousand clients lose their connections when a server restarts, and all of them wait exactly 100 milliseconds, then 200, they return in synchronised waves that knock the recovering server over again. This is the thundering herd problem. Add jitter: randomise each delay. With full jitter, each client waits a random time between zero and the current backoff ceiling.

New:
  cited
  - CLAIM [25]: Add jitter: randomise each delay. With full jitter, each client waits a random time between zero and the current backoff ceiling.
    > cites 25: Backoff alone is not enough when many clients fail at the same moment. If a thousand clients lose their connections when a server restarts, and all of them wait exactly 100 milliseconds, then 200, they return in synchronised waves that knock the recovering server over again. This is the thundering herd problem. Add jitter: randomise each delay. With full jitter, each client waits a random time between zero and the current backoff ceiling.

### hybrid s13-reader [reader]
Q: A customer was billed twice after pressing the pay button again when the page seemed stuck. How do we make sure it only happens once?

Old:
  cited
  - CLAIM [27]: The client generates a unique key, such as a random UUID, for each logical operation and sends it with every attempt.
    > cites 27: POST /charges Idempotency-Key: 9f1c2d7e-41b6-4a83-b0d2-6f0e5a7c3b18 The server stores the key with the result of the first request that used it. When a request arrives with a key it has seen, it returns the stored result instead of performing the operation again. A customer who taps "Pay" twice, or a client that retries after a timeout, is charged once. Store the key and the result in the same transaction as the operation itself, or a crash between the two reopens the gap. Keep keys for at least
  - CLAIM [27]: When a request arrives with a key it has seen, the server returns the stored result instead of performing the operation again.
    > cites 27: POST /charges Idempotency-Key: 9f1c2d7e-41b6-4a83-b0d2-6f0e5a7c3b18 The server stores the key with the result of the first request that used it. When a request arrives with a key it has seen, it returns the stored result instead of performing the operation again. A customer who taps "Pay" twice, or a client that retries after a timeout, is charged once. Store the key and the result in the same transaction as the operation itself, or a crash between the two reopens the gap. Keep keys for at least

New:
  cited
  - CLAIM [27]: The client generates a unique key, such as a random UUID, for each logical operation and sends it with every attempt.
    > cites 27: POST /charges Idempotency-Key: 9f1c2d7e-41b6-4a83-b0d2-6f0e5a7c3b18 The server stores the key with the result of the first request that used it. When a request arrives with a key it has seen, it returns the stored result instead of performing the operation again. A customer who taps "Pay" twice, or a client that retries after a timeout, is charged once. Store the key and the result in the same transaction as the operation itself, or a crash between the two reopens the gap. Keep keys for at least
  - CLAIM [27]: When a request arrives with a key it has seen, the server returns the stored result instead of performing the operation again.
    > cites 27: POST /charges Idempotency-Key: 9f1c2d7e-41b6-4a83-b0d2-6f0e5a7c3b18 The server stores the key with the result of the first request that used it. When a request arrives with a key it has seen, it returns the stored result instead of performing the operation again. A customer who taps "Pay" twice, or a client that retries after a timeout, is charged once. Store the key and the result in the same transaction as the operation itself, or a crash between the two reopens the gap. Keep keys for at least

### hybrid s15-reader [reader] (changed)
Q: How can I trace one user's failed request as it passes through several of our services?

Old:
  cited
  - CLAIM [33]: Generate a request ID at the edge of the system, pass it to every service the request touches, and include it in every log line so that a single search shows the whole path of one failing request across all services.
    > cites 33: Chapter 5. Observing Structured Logging Write logs as structured records, one JSON object per line, rather than as free-form sentences. Structured fields can be filtered and counted by a log system without fragile regular expressions. {"ts":"2024-05-02T09:14:03Z","level":"error","request_id":"r-7c1e", "route":"/checkout","status":502,"upstream":"payments","duration_ms":3001} Generate a request ID at the edge of the system, pass it to every service the request touches, and include it in every log

New:
  cited
  - CLAIM [33]: Generate a request ID at the edge of the system, pass it to every service the request touches, and include it in every log line. Then a single search shows the whole path of one failing request across all services.
    > cites 33: Chapter 5. Observing Structured Logging Write logs as structured records, one JSON object per line, rather than as free-form sentences. Structured fields can be filtered and counted by a log system without fragile regular expressions. {"ts":"2024-05-02T09:14:03Z","level":"error","request_id":"r-7c1e", "route":"/checkout","status":502,"upstream":"payments","duration_ms":3001} Generate a request ID at the edge of the system, pass it to every service the request touches, and include it in every log

### hybrid s17-reader [reader]
Q: Our dashboard says pages load fast on average, but some people complain the site is slow. Which number should we watch?

Old:
  cited
  - CLAIM [35]: Track at least p50, p95 and p99 for every important endpoint because averages hide the experience of users who suffer most.
    > cites 35: The slow tail matters more than it seems. A page that makes twenty backend calls is slowed by whichever call is slowest, so a call that is slow one time in a hundred slows nearly one page view in five. Percentiles cannot be averaged. The p99 of a whole cluster is not the mean of each server's p99. Record latencies in histograms, which can be merged across servers and over time, and compute percentiles from the merged histogram.

New:
  cited
  - CLAIM [35]: Track at least p50, p95 and p99 for every important endpoint because averages hide the experience of users who suffer most.
    > cites 35: The slow tail matters more than it seems. A page that makes twenty backend calls is slowed by whichever call is slowest, so a call that is slow one time in a hundred slows nearly one page view in five. Percentiles cannot be averaged. The p99 of a whole cluster is not the mean of each server's p99. Record latencies in histograms, which can be merged across servers and over time, and compute percentiles from the merged histogram.

### hybrid s18-reader [reader]
Q: Our team gets woken up at night by warnings that turn out not to matter. What should be allowed to wake someone?

Old:
  cited
  - CLAIM [36]: Every alert that pages a person should be urgent, actionable and real.
    > cites 36: Alerting on Symptoms Alert on symptoms that users notice, not on every internal cause. Users notice errors, slowness and missing data; they do not notice high CPU on one server while requests are still fast. An alert on CPU wakes someone for a condition that may need no action at all. Every alert that pages a person should be urgent, actionable and real. If the right response to an alert is to look at it and go back to sleep, change it into a ticket for working hours or delete it. Too many point

New:
  cited
  - CLAIM [36]: Every alert that pages a person should be urgent, actionable and real.
    > cites 36: Alerting on Symptoms Alert on symptoms that users notice, not on every internal cause. Users notice errors, slowness and missing data; they do not notice high CPU on one server while requests are still fast. An alert on CPU wakes someone for a condition that may need no action at all. Every alert that pages a person should be urgent, actionable and real. If the right response to an alert is to look at it and go back to sleep, change it into a ticket for working hours or delete it. Too many point

### hybrid s19-reader [reader]
Q: Our nightly script quietly stopped running weeks ago and nobody noticed. How do we catch that?

Old:
  cited
  - CLAIM [40]: Have each run send a heartbeat to a monitoring service when it finishes, and alert when the expected heartbeat does not arrive.
    > cites 40: Chapter 6. Operations Scheduled Jobs Scheduled jobs, such as nightly reports, cleanup tasks and invoice runs, fail quietly. Nobody is watching at three in the morning, and a job that has stopped running produces no error at all. Plan for that silence from the start. Report success, not only failure. Have each run send a heartbeat to a monitoring service when it finishes, and alert when the expected heartbeat does not arrive. This catches a job that crashed, a job that was never started because t

New:
  cited
  - CLAIM [40]: Have each run send a heartbeat to a monitoring service when it finishes, and alert when the expected heartbeat does not arrive.
    > cites 40: Chapter 6. Operations Scheduled Jobs Scheduled jobs, such as nightly reports, cleanup tasks and invoice runs, fail quietly. Nobody is watching at three in the morning, and a job that has stopped running produces no error at all. Plan for that silence from the start. Report success, not only failure. Have each run send a heartbeat to a monitoring service when it finishes, and alert when the expected heartbeat does not arrive. This catches a job that crashed, a job that was never started because t

### hybrid s22-reader [reader] (changed)
Q: After a big outage, how should the team look back on what went wrong without people getting defensive?

Old:
  cited
  - CLAIM [44]: Hold a written review within a few days after a serious incident to learn how the system allowed the failure while memories are fresh.
    > cites 44: Share the review widely. Other teams learn from incidents they did not have.

New:
  cited
  - CLAIM [44]: Hold a written review within a few days after a serious incident while memories are fresh to learn how the system allowed the failure rather than finding someone to blame.
    > cites 44: Share the review widely. Other teams learn from incidents they did not have.

### hybrid u1 [unsupported]
Q: How do I configure Kubernetes horizontal pod autoscaling?

Old:
  abstained

New:
  abstained

### hybrid u2 [unsupported]
Q: Which payment provider does the book recommend for card processing?

Old:
  abstained

New:
  abstained

### hybrid u3 [unsupported]
Q: How do I set up SPF and DKIM records so our email isn't marked as spam?

Old:
  abstained

New:
  abstained

### hybrid u4 [unsupported]
Q: How should I design a GraphQL schema for a public API?

Old:
  abstained

New:
  abstained

### hybrid u5 [unsupported]
Q: How long should an on-call rotation be, and how should new engineers be trained for it?

Old:
  abstained

New:
  abstained

### hybrid u6 [unsupported]
Q: What is the best way to shard a database across regions?

Old:
  abstained

New:
  abstained
