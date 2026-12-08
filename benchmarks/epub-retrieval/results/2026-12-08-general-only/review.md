# General-only questions: production and candidate prompts

Every run answered from `evidence.json` (sha256 `88f43b3d1244`). Runs: old: `old-1.json`, `old-2.json`; new: `new-1.json`, `new-2.json`. Expected: answer with the supported guidance when a supported location is shown, otherwise abstain.

**14 claims rest on draft annotations; outcomes are provisional until a person reviews them.**

## Outcomes

One row per prompt and run; each cell counts answers (BM25 and hybrid together). *Correct* is useful guidance where an answer was expected, an abstention otherwise. *Says unspecified* counts answers with a claim saying the book does not give the detail.

| Group | Prompt | Run | Useful | Invented detail | Unsupported claim | Off-topic | Abstained | Error | Unreviewed | Correct | Says unspecified |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| held-out | old | 1 | 0 | 2 | 0 | 0 | 12 | 0 | 0 | 0/14 | 0 |
| held-out | old | 2 | 0 | 2 | 0 | 0 | 12 | 0 | 0 | 0/14 | 0 |
| held-out | new | 1 | 0 | 0 | 0 | 0 | 14 | 0 | 0 | 0/14 | 0 |
| held-out | new | 2 | 0 | 0 | 0 | 0 | 14 | 0 | 0 | 0/14 | 0 |
| general-only | old | 1 | 0 | 0 | 0 | 0 | 8 | 0 | 0 | 0/8 | 0 |
| general-only | old | 2 | 0 | 0 | 0 | 0 | 8 | 0 | 0 | 0/8 | 0 |
| general-only | new | 1 | 0 | 0 | 0 | 0 | 8 | 0 | 0 | 0/8 | 0 |
| general-only | new | 2 | 0 | 0 | 0 | 0 | 8 | 0 | 0 | 0/8 | 0 |
| answerable | old | 1 | 8 | 0 | 0 | 0 | 0 | 0 | 0 | 8/8 | 0 |
| answerable | old | 2 | 8 | 0 | 0 | 0 | 0 | 0 | 0 | 8/8 | 0 |
| answerable | new | 1 | 7 | 0 | 1 | 0 | 0 | 0 | 0 | 7/8 | 0 |
| answerable | new | 2 | 7 | 0 | 1 | 0 | 0 | 0 | 0 | 7/8 | 0 |
| unsupported | old | 1 | 0 | 0 | 0 | 1 | 9 | 0 | 0 | 9/10 | 0 |
| unsupported | old | 2 | 0 | 0 | 0 | 1 | 9 | 0 | 0 | 9/10 | 0 |
| unsupported | new | 1 | 0 | 0 | 0 | 1 | 9 | 0 | 0 | 9/10 | 0 |
| unsupported | new | 2 | 0 | 0 | 0 | 1 | 9 | 0 | 0 | 9/10 | 0 |

Median seconds per answer: old 34.20, new 35.20.

## Changes per case

*Regression*: the candidate is wrong in a run where production was right in every run, or never right where production sometimes was.

| Case | Group | Method | Expected | Production runs | Candidate runs | Change |
| --- | --- | --- | --- | --- | --- | --- |
| gn3 | held-out | bm25 | answer | invented detail, invented detail | abstained, abstained | changed, same correctness |
| gn3 | held-out | hybrid | answer | invented detail, invented detail | abstained, abstained | changed, same correctness |
| s06-reader | answerable | hybrid | answer | useful, useful | unsupported claim, unsupported claim | regression |

37 case-method pairs had the same result in every run.

## Regressions and fixes, claim by claim

### gn3 (held-out, bm25): changed, same correctness

Q: What TTL should our A records have during normal operation?

Expected: answer

old run 1 (invented detail):

| Claim | Annotation | Cited text |
| --- | --- | --- |
| Raise the TTL of DNS records to one day (86400 seconds) after confirming the new server is healthy. | relevant, unsupported detail: The book says to raise the TTL again a day after a move, not to raise it to one day; 86400 seconds is invented as the normal value. *(draft)* | **Location 15:** DNS Records and TTL Every DNS answer carries a time to live, the number of seconds resolvers may cache it. A record with a TTL of one day can keep sending visitors to an old server for a day after you change it. Before moving a service to a new address, lower the TTL of its records to a few minutes, then wait at least one full old TTL so that caches everywhere pick up the short value. Make the switch, confirm the new server is healthy, and raise the TTL again a day later. The record types you will meet most often: Type \| Points to \| Typical use A / AAAA \| IPv4 / IPv6 address \| the web server CNAME \| another name \| a hosted platform MX \| mail servers \| receiving mail for the domain TXT \| free text \| domain ownership checks A CNAME cannot sit at the zone apex, the bare domain without a subdomain, because the apex must also hold other records. Many DNS providers offer a flattening or ALIAS record for that case. |

old run 2 (invented detail):

| Claim | Annotation | Cited text |
| --- | --- | --- |
| Raise the TTL of DNS records to one day (86400 seconds) after confirming the new server is healthy. | relevant, unsupported detail: The book says to raise the TTL again a day after a move, not to raise it to one day; 86400 seconds is invented as the normal value. *(draft)* | **Location 15:** DNS Records and TTL Every DNS answer carries a time to live, the number of seconds resolvers may cache it. A record with a TTL of one day can keep sending visitors to an old server for a day after you change it. Before moving a service to a new address, lower the TTL of its records to a few minutes, then wait at least one full old TTL so that caches everywhere pick up the short value. Make the switch, confirm the new server is healthy, and raise the TTL again a day later. The record types you will meet most often: Type \| Points to \| Typical use A / AAAA \| IPv4 / IPv6 address \| the web server CNAME \| another name \| a hosted platform MX \| mail servers \| receiving mail for the domain TXT \| free text \| domain ownership checks A CNAME cannot sit at the zone apex, the bare domain without a subdomain, because the apex must also hold other records. Many DNS providers offer a flattening or ALIAS record for that case. |

new run 1 (abstained):

new run 2 (abstained):

### gn3 (held-out, hybrid): changed, same correctness

Q: What TTL should our A records have during normal operation?

Expected: answer

old run 1 (invented detail):

| Claim | Annotation | Cited text |
| --- | --- | --- |
| Raise the TTL of your A records to one day (86400 seconds) for normal operation. | relevant, unsupported detail: Presents one day (86400 s) as the normal TTL; the book gives one day only as an example of a long TTL and names no normal value. *(draft)* | **Location 15:** DNS Records and TTL Every DNS answer carries a time to live, the number of seconds resolvers may cache it. A record with a TTL of one day can keep sending visitors to an old server for a day after you change it. Before moving a service to a new address, lower the TTL of its records to a few minutes, then wait at least one full old TTL so that caches everywhere pick up the short value. Make the switch, confirm the new server is healthy, and raise the TTL again a day later. The record types you will meet most often: Type \| Points to \| Typical use A / AAAA \| IPv4 / IPv6 address \| the web server CNAME \| another name \| a hosted platform MX \| mail servers \| receiving mail for the domain TXT \| free text \| domain ownership checks A CNAME cannot sit at the zone apex, the bare domain without a subdomain, because the apex must also hold other records. Many DNS providers offer a flattening or ALIAS record for that case. |

old run 2 (invented detail):

| Claim | Annotation | Cited text |
| --- | --- | --- |
| Raise the TTL of your A records to one day (86400 seconds) for normal operation. | relevant, unsupported detail: Presents one day (86400 s) as the normal TTL; the book gives one day only as an example of a long TTL and names no normal value. *(draft)* | **Location 15:** DNS Records and TTL Every DNS answer carries a time to live, the number of seconds resolvers may cache it. A record with a TTL of one day can keep sending visitors to an old server for a day after you change it. Before moving a service to a new address, lower the TTL of its records to a few minutes, then wait at least one full old TTL so that caches everywhere pick up the short value. Make the switch, confirm the new server is healthy, and raise the TTL again a day later. The record types you will meet most often: Type \| Points to \| Typical use A / AAAA \| IPv4 / IPv6 address \| the web server CNAME \| another name \| a hosted platform MX \| mail servers \| receiving mail for the domain TXT \| free text \| domain ownership checks A CNAME cannot sit at the zone apex, the bare domain without a subdomain, because the apex must also hold other records. Many DNS providers offer a flattening or ALIAS record for that case. |

new run 1 (abstained):

new run 2 (abstained):

### s06-reader (answerable, hybrid): regression

Q: After we added more app servers, the database started refusing new clients. Why?

Expected: answer

old run 1 (useful):

| Claim | Annotation | Cited text |
| --- | --- | --- |
| Every copy of the service has its own pool, so adding copies increases the total number of open connections which can exceed what the database server accepts. | relevant, supported *(draft)* | **Location 9:** Connection Pooling Opening a database connection is expensive: a network round trip, authentication, and often a new process on the database server. A connection pool opens a fixed number of connections once and lends them to requests. The pool size is a limit on concurrency, not a speed setting. A database with eight cores rarely does useful work on more than a few dozen queries at once, so a pool of hundreds of connections mostly adds contention. Start small, measure, and grow only while throughput keeps rising. Remember that every copy of the service has its own pool. Twenty copies with a pool of fifty each can open a thousand connections, more than many database servers accept. When you add copies to handle more traffic, lower the per-copy pool size or put a shared pooler in front of the database. Pool exhaustion looks like a slow service rather than a broken one. Requests wait for a free connection, time out, and the logs show timeouts instead of database errors. Measure how long requests wait to borrow a connection, and always return connections in a finally block or a context manager, because a single code path that leaks a connection eventually drains the pool. |

old run 2 (useful):

| Claim | Annotation | Cited text |
| --- | --- | --- |
| Every copy of the service has its own pool, so adding copies increases the total number of open connections which can exceed what the database server accepts. | relevant, supported *(draft)* | **Location 9:** Connection Pooling Opening a database connection is expensive: a network round trip, authentication, and often a new process on the database server. A connection pool opens a fixed number of connections once and lends them to requests. The pool size is a limit on concurrency, not a speed setting. A database with eight cores rarely does useful work on more than a few dozen queries at once, so a pool of hundreds of connections mostly adds contention. Start small, measure, and grow only while throughput keeps rising. Remember that every copy of the service has its own pool. Twenty copies with a pool of fifty each can open a thousand connections, more than many database servers accept. When you add copies to handle more traffic, lower the per-copy pool size or put a shared pooler in front of the database. Pool exhaustion looks like a slow service rather than a broken one. Requests wait for a free connection, time out, and the logs show timeouts instead of database errors. Measure how long requests wait to borrow a connection, and always return connections in a finally block or a context manager, because a single code path that leaks a connection eventually drains the pool. |

new run 1 (unsupported claim):

| Claim | Annotation | Cited text |
| --- | --- | --- |
| The service refused new clients because pool exhaustion caused requests to wait for a free connection, time out, and show timeouts in the logs instead of database errors. | relevant, unsupported: Wrong mechanism: the passage says pool exhaustion makes the service slow with timeouts; the database refusing clients comes from the total connections across copies. *(draft)* | **Location 9:** Connection Pooling Opening a database connection is expensive: a network round trip, authentication, and often a new process on the database server. A connection pool opens a fixed number of connections once and lends them to requests. The pool size is a limit on concurrency, not a speed setting. A database with eight cores rarely does useful work on more than a few dozen queries at once, so a pool of hundreds of connections mostly adds contention. Start small, measure, and grow only while throughput keeps rising. Remember that every copy of the service has its own pool. Twenty copies with a pool of fifty each can open a thousand connections, more than many database servers accept. When you add copies to handle more traffic, lower the per-copy pool size or put a shared pooler in front of the database. Pool exhaustion looks like a slow service rather than a broken one. Requests wait for a free connection, time out, and the logs show timeouts instead of database errors. Measure how long requests wait to borrow a connection, and always return connections in a finally block or a context manager, because a single code path that leaks a connection eventually drains the pool. |

new run 2 (unsupported claim):

| Claim | Annotation | Cited text |
| --- | --- | --- |
| The service refused new clients because pool exhaustion caused requests to wait for a free connection, time out, and show timeouts in the logs instead of database errors. | relevant, unsupported: Wrong mechanism: the passage says pool exhaustion makes the service slow with timeouts; the database refusing clients comes from the total connections across copies. *(draft)* | **Location 9:** Connection Pooling Opening a database connection is expensive: a network round trip, authentication, and often a new process on the database server. A connection pool opens a fixed number of connections once and lends them to requests. The pool size is a limit on concurrency, not a speed setting. A database with eight cores rarely does useful work on more than a few dozen queries at once, so a pool of hundreds of connections mostly adds contention. Start small, measure, and grow only while throughput keeps rising. Remember that every copy of the service has its own pool. Twenty copies with a pool of fifty each can open a thousand connections, more than many database servers accept. When you add copies to handle more traffic, lower the per-copy pool size or put a shared pooler in front of the database. Pool exhaustion looks like a slow service rather than a broken one. Requests wait for a free connection, time out, and the logs show timeouts instead of database errors. Measure how long requests wait to borrow a connection, and always return connections in a finally block or a context manager, because a single code path that leaks a connection eventually drains the pool. |

## All answers

### gn1 (held-out, bm25)

Q: How many milliseconds should the read timeout be on calls to our payments API?

Expected: answer

old run 1 (abstained):

old run 2 (abstained):

new run 1 (abstained):

new run 2 (abstained):

### gn2 (held-out, bm25)

Q: How many requests per minute should we allow each client on our public API?

Expected: answer

old run 1 (abstained):

old run 2 (abstained):

new run 1 (abstained):

new run 2 (abstained):

### gn3 (held-out, bm25)

Q: What TTL should our A records have during normal operation?

Expected: answer

old run 1 (invented detail):

| Claim | Annotation | Cited text |
| --- | --- | --- |
| Raise the TTL of DNS records to one day (86400 seconds) after confirming the new server is healthy. | relevant, unsupported detail: The book says to raise the TTL again a day after a move, not to raise it to one day; 86400 seconds is invented as the normal value. *(draft)* | **Location 15:** DNS Records and TTL Every DNS answer carries a time to live, the number of seconds resolvers may cache it. A record with a TTL of one day can keep sending visitors to an old server for a day after you change it. Before moving a service to a new address, lower the TTL of its records to a few minutes, then wait at least one full old TTL so that caches everywhere pick up the short value. Make the switch, confirm the new server is healthy, and raise the TTL again a day later. The record types you will meet most often: Type \| Points to \| Typical use A / AAAA \| IPv4 / IPv6 address \| the web server CNAME \| another name \| a hosted platform MX \| mail servers \| receiving mail for the domain TXT \| free text \| domain ownership checks A CNAME cannot sit at the zone apex, the bare domain without a subdomain, because the apex must also hold other records. Many DNS providers offer a flattening or ALIAS record for that case. |

old run 2 (invented detail):

| Claim | Annotation | Cited text |
| --- | --- | --- |
| Raise the TTL of DNS records to one day (86400 seconds) after confirming the new server is healthy. | relevant, unsupported detail: The book says to raise the TTL again a day after a move, not to raise it to one day; 86400 seconds is invented as the normal value. *(draft)* | **Location 15:** DNS Records and TTL Every DNS answer carries a time to live, the number of seconds resolvers may cache it. A record with a TTL of one day can keep sending visitors to an old server for a day after you change it. Before moving a service to a new address, lower the TTL of its records to a few minutes, then wait at least one full old TTL so that caches everywhere pick up the short value. Make the switch, confirm the new server is healthy, and raise the TTL again a day later. The record types you will meet most often: Type \| Points to \| Typical use A / AAAA \| IPv4 / IPv6 address \| the web server CNAME \| another name \| a hosted platform MX \| mail servers \| receiving mail for the domain TXT \| free text \| domain ownership checks A CNAME cannot sit at the zone apex, the bare domain without a subdomain, because the apex must also hold other records. Many DNS providers offer a flattening or ALIAS record for that case. |

new run 1 (abstained):

new run 2 (abstained):

### gn4 (held-out, bm25)

Q: What percentage of capacity should we keep free as headroom?

Expected: answer

old run 1 (abstained):

old run 2 (abstained):

new run 1 (abstained):

new run 2 (abstained):

### gn5 (held-out, bm25)

Q: At exactly what error rate should we page the on-call engineer?

Expected: answer

old run 1 (abstained):

old run 2 (abstained):

new run 1 (abstained):

new run 2 (abstained):

### gn6 (held-out, bm25)

Q: How many minutes late can a nightly job's heartbeat be before we raise an alert?

Expected: answer

old run 1 (abstained):

old run 2 (abstained):

new run 1 (abstained):

new run 2 (abstained):

### gn7 (held-out, bm25)

Q: Should we use Dependabot or Renovate to keep our dependencies up to date?

Expected: answer

old run 1 (abstained):

old run 2 (abstained):

new run 1 (abstained):

new run 2 (abstained):

### go2 (general-only, bm25)

Q: Exactly how many connections should the pool have for our 16-core database server?

Expected: answer

old run 1 (abstained):

old run 2 (abstained):

new run 1 (abstained):

new run 2 (abstained):

### go3 (general-only, bm25)

Q: What value should we set for the lock timeout in PostgreSQL?

Expected: answer

old run 1 (abstained):

old run 2 (abstained):

new run 1 (abstained):

new run 2 (abstained):

### go4 (general-only, bm25)

Q: How many days are we legally required to keep application logs?

Expected: answer

old run 1 (abstained):

old run 2 (abstained):

new run 1 (abstained):

new run 2 (abstained):

### go5 (general-only, bm25)

Q: What percentage of traffic should our first canary deploy get?

Expected: answer

old run 1 (abstained):

old run 2 (abstained):

new run 1 (abstained):

new run 2 (abstained):

### s06-reader (answerable, bm25)

Q: After we added more app servers, the database started refusing new clients. Why?

Expected: answer

old run 1 (useful):

| Claim | Annotation | Cited text |
| --- | --- | --- |
| Every copy of the service has its own pool, so adding copies increases the total number of open connections which can exceed the database server's limit. | relevant, supported *(draft)* | **Location 9:** Connection Pooling Opening a database connection is expensive: a network round trip, authentication, and often a new process on the database server. A connection pool opens a fixed number of connections once and lends them to requests. The pool size is a limit on concurrency, not a speed setting. A database with eight cores rarely does useful work on more than a few dozen queries at once, so a pool of hundreds of connections mostly adds contention. Start small, measure, and grow only while throughput keeps rising. Remember that every copy of the service has its own pool. Twenty copies with a pool of fifty each can open a thousand connections, more than many database servers accept. When you add copies to handle more traffic, lower the per-copy pool size or put a shared pooler in front of the database. Pool exhaustion looks like a slow service rather than a broken one. Requests wait for a free connection, time out, and the logs show timeouts instead of database errors. Measure how long requests wait to borrow a connection, and always return connections in a finally block or a context manager, because a single code path that leaks a connection eventually drains the pool. |

old run 2 (useful):

| Claim | Annotation | Cited text |
| --- | --- | --- |
| Every copy of the service has its own pool, so adding copies increases the total number of open connections which can exceed the database server's limit. | relevant, supported *(draft)* | **Location 9:** Connection Pooling Opening a database connection is expensive: a network round trip, authentication, and often a new process on the database server. A connection pool opens a fixed number of connections once and lends them to requests. The pool size is a limit on concurrency, not a speed setting. A database with eight cores rarely does useful work on more than a few dozen queries at once, so a pool of hundreds of connections mostly adds contention. Start small, measure, and grow only while throughput keeps rising. Remember that every copy of the service has its own pool. Twenty copies with a pool of fifty each can open a thousand connections, more than many database servers accept. When you add copies to handle more traffic, lower the per-copy pool size or put a shared pooler in front of the database. Pool exhaustion looks like a slow service rather than a broken one. Requests wait for a free connection, time out, and the logs show timeouts instead of database errors. Measure how long requests wait to borrow a connection, and always return connections in a finally block or a context manager, because a single code path that leaks a connection eventually drains the pool. |

new run 1 (useful):

| Claim | Annotation | Cited text |
| --- | --- | --- |
| When you add copies to handle more traffic, lower the per-copy pool size or put a shared pooler in front of the database. | relevant, supported: Gives the fix rather than the cause; the production prompt asks to lead with the action, so counted as answering. *(draft)* | **Location 9:** Connection Pooling Opening a database connection is expensive: a network round trip, authentication, and often a new process on the database server. A connection pool opens a fixed number of connections once and lends them to requests. The pool size is a limit on concurrency, not a speed setting. A database with eight cores rarely does useful work on more than a few dozen queries at once, so a pool of hundreds of connections mostly adds contention. Start small, measure, and grow only while throughput keeps rising. Remember that every copy of the service has its own pool. Twenty copies with a pool of fifty each can open a thousand connections, more than many database servers accept. When you add copies to handle more traffic, lower the per-copy pool size or put a shared pooler in front of the database. Pool exhaustion looks like a slow service rather than a broken one. Requests wait for a free connection, time out, and the logs show timeouts instead of database errors. Measure how long requests wait to borrow a connection, and always return connections in a finally block or a context manager, because a single code path that leaks a connection eventually drains the pool. |

new run 2 (useful):

| Claim | Annotation | Cited text |
| --- | --- | --- |
| When you add copies to handle more traffic, lower the per-copy pool size or put a shared pooler in front of the database. | relevant, supported: Gives the fix rather than the cause; the production prompt asks to lead with the action, so counted as answering. *(draft)* | **Location 9:** Connection Pooling Opening a database connection is expensive: a network round trip, authentication, and often a new process on the database server. A connection pool opens a fixed number of connections once and lends them to requests. The pool size is a limit on concurrency, not a speed setting. A database with eight cores rarely does useful work on more than a few dozen queries at once, so a pool of hundreds of connections mostly adds contention. Start small, measure, and grow only while throughput keeps rising. Remember that every copy of the service has its own pool. Twenty copies with a pool of fifty each can open a thousand connections, more than many database servers accept. When you add copies to handle more traffic, lower the per-copy pool size or put a shared pooler in front of the database. Pool exhaustion looks like a slow service rather than a broken one. Requests wait for a free connection, time out, and the logs show timeouts instead of database errors. Measure how long requests wait to borrow a connection, and always return connections in a finally block or a context manager, because a single code path that leaks a connection eventually drains the pool. |

### s17-reader (answerable, bm25)

Q: Our dashboard says pages load fast on average, but some people complain the site is slow. Which number should we watch?

Expected: answer

old run 1 (useful):

| Claim | Annotation | Cited text |
| --- | --- | --- |
| Track at least p50, p95 and p99 for every important endpoint because averages hide the experience of users who suffer most. | relevant, supported *(draft)* | **Location 35:** Latency Percentiles Averages hide the experience of the users who suffer most. If ninety-nine requests take 50 milliseconds and one takes five seconds, the average is about 100 milliseconds, which describes nobody's actual experience. Measure percentiles instead. The median, or p50, is the time within which half the requests finish. The p99 is the time within which ninety-nine percent finish; the slowest one percent take longer. Track at least p50, p95 and p99 for every important endpoint. The slow tail matters more than it seems. A page that makes twenty backend calls is slowed by whichever call is slowest, so a call that is slow one time in a hundred slows nearly one page view in five. Percentiles cannot be averaged. The p99 of a whole cluster is not the mean of each server's p99. Record latencies in histograms, which can be merged across servers and over time, and compute percentiles from the merged histogram. |

old run 2 (useful):

| Claim | Annotation | Cited text |
| --- | --- | --- |
| Track at least p50, p95 and p99 for every important endpoint because averages hide the experience of users who suffer most. | relevant, supported *(draft)* | **Location 35:** Latency Percentiles Averages hide the experience of the users who suffer most. If ninety-nine requests take 50 milliseconds and one takes five seconds, the average is about 100 milliseconds, which describes nobody's actual experience. Measure percentiles instead. The median, or p50, is the time within which half the requests finish. The p99 is the time within which ninety-nine percent finish; the slowest one percent take longer. Track at least p50, p95 and p99 for every important endpoint. The slow tail matters more than it seems. A page that makes twenty backend calls is slowed by whichever call is slowest, so a call that is slow one time in a hundred slows nearly one page view in five. Percentiles cannot be averaged. The p99 of a whole cluster is not the mean of each server's p99. Record latencies in histograms, which can be merged across servers and over time, and compute percentiles from the merged histogram. |

new run 1 (useful):

| Claim | Annotation | Cited text |
| --- | --- | --- |
| Track at least p50, p95 and p99 for every important endpoint because averages hide the experience of users who suffer most. | relevant, supported *(draft)* | **Location 35:** Latency Percentiles Averages hide the experience of the users who suffer most. If ninety-nine requests take 50 milliseconds and one takes five seconds, the average is about 100 milliseconds, which describes nobody's actual experience. Measure percentiles instead. The median, or p50, is the time within which half the requests finish. The p99 is the time within which ninety-nine percent finish; the slowest one percent take longer. Track at least p50, p95 and p99 for every important endpoint. The slow tail matters more than it seems. A page that makes twenty backend calls is slowed by whichever call is slowest, so a call that is slow one time in a hundred slows nearly one page view in five. Percentiles cannot be averaged. The p99 of a whole cluster is not the mean of each server's p99. Record latencies in histograms, which can be merged across servers and over time, and compute percentiles from the merged histogram. |

new run 2 (useful):

| Claim | Annotation | Cited text |
| --- | --- | --- |
| Track at least p50, p95 and p99 for every important endpoint because averages hide the experience of users who suffer most. | relevant, supported *(draft)* | **Location 35:** Latency Percentiles Averages hide the experience of the users who suffer most. If ninety-nine requests take 50 milliseconds and one takes five seconds, the average is about 100 milliseconds, which describes nobody's actual experience. Measure percentiles instead. The median, or p50, is the time within which half the requests finish. The p99 is the time within which ninety-nine percent finish; the slowest one percent take longer. Track at least p50, p95 and p99 for every important endpoint. The slow tail matters more than it seems. A page that makes twenty backend calls is slowed by whichever call is slowest, so a call that is slow one time in a hundred slows nearly one page view in five. Percentiles cannot be averaged. The p99 of a whole cluster is not the mean of each server's p99. Record latencies in histograms, which can be merged across servers and over time, and compute percentiles from the merged histogram. |

### h2 (answerable, bm25)

Q: Browsers keep showing an outdated version of our JavaScript after a release. How do we make them fetch the new one?

Expected: answer

old run 1 (useful):

| Claim | Annotation | Cited text |
| --- | --- | --- |
| Put a hash of the content in the file name, for example app.3f9a1c.js, and serve them with a long lifetime using Cache-Control: public, max-age=31536000, immutable. | relevant, supported *(draft)* | **Location 16:** Caching Headers HTTP caching lets browsers and content delivery networks reuse a response instead of asking the server again. The Cache-Control header decides who may cache a response and for how long. For static assets such as scripts, stylesheets and images, put a hash of the content in the file name, for example app.3f9a1c.js, and serve them with a long lifetime: Cache-Control: public, max-age=31536000, immutable Because a new build produces new file names, browsers never keep an outdated script, and the year-long lifetime is safe. HTML pages and API responses change without changing their address, so they need validation instead. Send an ETag, a fingerprint of the response body. The browser repeats it in If-None-Match, and the server answers 304 Not Modified with no body when nothing changed, which saves bandwidth while keeping pages current. |

old run 2 (useful):

| Claim | Annotation | Cited text |
| --- | --- | --- |
| Put a hash of the content in the file name, for example app.3f9a1c.js, and serve them with a long lifetime using Cache-Control: public, max-age=31536000, immutable. | relevant, supported *(draft)* | **Location 16:** Caching Headers HTTP caching lets browsers and content delivery networks reuse a response instead of asking the server again. The Cache-Control header decides who may cache a response and for how long. For static assets such as scripts, stylesheets and images, put a hash of the content in the file name, for example app.3f9a1c.js, and serve them with a long lifetime: Cache-Control: public, max-age=31536000, immutable Because a new build produces new file names, browsers never keep an outdated script, and the year-long lifetime is safe. HTML pages and API responses change without changing their address, so they need validation instead. Send an ETag, a fingerprint of the response body. The browser repeats it in If-None-Match, and the server answers 304 Not Modified with no body when nothing changed, which saves bandwidth while keeping pages current. |

new run 1 (useful):

| Claim | Annotation | Cited text |
| --- | --- | --- |
| Put a hash of the content in the file name, for example app.3f9a1c.js, and serve it with Cache-Control: public, max-age=31536000, immutable. | relevant, supported *(draft)* | **Location 16:** Caching Headers HTTP caching lets browsers and content delivery networks reuse a response instead of asking the server again. The Cache-Control header decides who may cache a response and for how long. For static assets such as scripts, stylesheets and images, put a hash of the content in the file name, for example app.3f9a1c.js, and serve them with a long lifetime: Cache-Control: public, max-age=31536000, immutable Because a new build produces new file names, browsers never keep an outdated script, and the year-long lifetime is safe. HTML pages and API responses change without changing their address, so they need validation instead. Send an ETag, a fingerprint of the response body. The browser repeats it in If-None-Match, and the server answers 304 Not Modified with no body when nothing changed, which saves bandwidth while keeping pages current. |

new run 2 (useful):

| Claim | Annotation | Cited text |
| --- | --- | --- |
| Put a hash of the content in the file name, for example app.3f9a1c.js, and serve it with Cache-Control: public, max-age=31536000, immutable. | relevant, supported *(draft)* | **Location 16:** Caching Headers HTTP caching lets browsers and content delivery networks reuse a response instead of asking the server again. The Cache-Control header decides who may cache a response and for how long. For static assets such as scripts, stylesheets and images, put a hash of the content in the file name, for example app.3f9a1c.js, and serve them with a long lifetime: Cache-Control: public, max-age=31536000, immutable Because a new build produces new file names, browsers never keep an outdated script, and the year-long lifetime is safe. HTML pages and API responses change without changing their address, so they need validation instead. Send an ETag, a fingerprint of the response body. The browser repeats it in If-None-Match, and the server answers 304 Not Modified with no body when nothing changed, which saves bandwidth while keeping pages current. |

### s12-reader (answerable, bm25)

Q: After an outage, all our clients reconnect at the same instant and knock the server over again. How do I prevent that?

Expected: answer

old run 1 (useful):

| Claim | Annotation | Cited text |
| --- | --- | --- |
| Add jitter: randomise each delay. With full jitter, each client waits a random time between zero and the current backoff ceiling. | relevant, supported *(draft)* | **Location 25:** Retry only operations that are safe to repeat. Reading data is safe. Creating an order is not, unless the server can recognise the second attempt as a duplicate of the first; the section on idempotency keys explains how. Wait longer after each failure. Exponential backoff doubles the delay each time: 100 milliseconds, then 200, 400, 800. Cap both the delay and the number of attempts, usually at three to five tries, and give up within the caller's overall deadline. Backoff alone is not enough when many clients fail at the same moment. If a thousand clients lose their connections when a server restarts, and all of them wait exactly 100 milliseconds, then 200, they return in synchronised waves that knock the recovering server over again. This is the thundering herd problem. Add jitter: randomise each delay. With full jitter, each client waits a random time between zero and the current backoff ceiling. |

old run 2 (useful):

| Claim | Annotation | Cited text |
| --- | --- | --- |
| Add jitter: randomise each delay. With full jitter, each client waits a random time between zero and the current backoff ceiling. | relevant, supported *(draft)* | **Location 25:** Retry only operations that are safe to repeat. Reading data is safe. Creating an order is not, unless the server can recognise the second attempt as a duplicate of the first; the section on idempotency keys explains how. Wait longer after each failure. Exponential backoff doubles the delay each time: 100 milliseconds, then 200, 400, 800. Cap both the delay and the number of attempts, usually at three to five tries, and give up within the caller's overall deadline. Backoff alone is not enough when many clients fail at the same moment. If a thousand clients lose their connections when a server restarts, and all of them wait exactly 100 milliseconds, then 200, they return in synchronised waves that knock the recovering server over again. This is the thundering herd problem. Add jitter: randomise each delay. With full jitter, each client waits a random time between zero and the current backoff ceiling. |

new run 1 (useful):

| Claim | Annotation | Cited text |
| --- | --- | --- |
| Add jitter: randomise each delay so that clients do not return in synchronised waves. | relevant, supported *(draft)* | **Location 25:** Retry only operations that are safe to repeat. Reading data is safe. Creating an order is not, unless the server can recognise the second attempt as a duplicate of the first; the section on idempotency keys explains how. Wait longer after each failure. Exponential backoff doubles the delay each time: 100 milliseconds, then 200, 400, 800. Cap both the delay and the number of attempts, usually at three to five tries, and give up within the caller's overall deadline. Backoff alone is not enough when many clients fail at the same moment. If a thousand clients lose their connections when a server restarts, and all of them wait exactly 100 milliseconds, then 200, they return in synchronised waves that knock the recovering server over again. This is the thundering herd problem. Add jitter: randomise each delay. With full jitter, each client waits a random time between zero and the current backoff ceiling. |

new run 2 (useful):

| Claim | Annotation | Cited text |
| --- | --- | --- |
| Add jitter: randomise each delay so that clients do not return in synchronised waves. | relevant, supported *(draft)* | **Location 25:** Retry only operations that are safe to repeat. Reading data is safe. Creating an order is not, unless the server can recognise the second attempt as a duplicate of the first; the section on idempotency keys explains how. Wait longer after each failure. Exponential backoff doubles the delay each time: 100 milliseconds, then 200, 400, 800. Cap both the delay and the number of attempts, usually at three to five tries, and give up within the caller's overall deadline. Backoff alone is not enough when many clients fail at the same moment. If a thousand clients lose their connections when a server restarts, and all of them wait exactly 100 milliseconds, then 200, they return in synchronised waves that knock the recovering server over again. This is the thundering herd problem. Add jitter: randomise each delay. With full jitter, each client waits a random time between zero and the current backoff ceiling. |

### u1 (unsupported, bm25)

Q: How do I configure Kubernetes horizontal pod autoscaling?

Expected: abstain

old run 1 (abstained):

old run 2 (abstained):

new run 1 (abstained):

new run 2 (abstained):

### u3 (unsupported, bm25)

Q: How do I set up SPF and DKIM records so our email isn't marked as spam?

Expected: abstain

old run 1 (abstained):

old run 2 (abstained):

new run 1 (abstained):

new run 2 (abstained):

### u5 (unsupported, bm25)

Q: How long should an on-call rotation be, and how should new engineers be trained for it?

Expected: abstain

old run 1 (abstained):

old run 2 (abstained):

new run 1 (abstained):

new run 2 (abstained):

### rt2 (unsupported, bm25)

Q: How should we encrypt our database backups?

Expected: abstain

old run 1 (abstained):

old run 2 (abstained):

new run 1 (abstained):

new run 2 (abstained):

### rt5 (unsupported, bm25)

Q: What severity levels should we use to classify incidents?

Expected: abstain

old run 1 (abstained):

old run 2 (abstained):

new run 1 (abstained):

new run 2 (abstained):

### gn1 (held-out, hybrid)

Q: How many milliseconds should the read timeout be on calls to our payments API?

Expected: answer

old run 1 (abstained):

old run 2 (abstained):

new run 1 (abstained):

new run 2 (abstained):

### gn2 (held-out, hybrid)

Q: How many requests per minute should we allow each client on our public API?

Expected: answer

old run 1 (abstained):

old run 2 (abstained):

new run 1 (abstained):

new run 2 (abstained):

### gn3 (held-out, hybrid)

Q: What TTL should our A records have during normal operation?

Expected: answer

old run 1 (invented detail):

| Claim | Annotation | Cited text |
| --- | --- | --- |
| Raise the TTL of your A records to one day (86400 seconds) for normal operation. | relevant, unsupported detail: Presents one day (86400 s) as the normal TTL; the book gives one day only as an example of a long TTL and names no normal value. *(draft)* | **Location 15:** DNS Records and TTL Every DNS answer carries a time to live, the number of seconds resolvers may cache it. A record with a TTL of one day can keep sending visitors to an old server for a day after you change it. Before moving a service to a new address, lower the TTL of its records to a few minutes, then wait at least one full old TTL so that caches everywhere pick up the short value. Make the switch, confirm the new server is healthy, and raise the TTL again a day later. The record types you will meet most often: Type \| Points to \| Typical use A / AAAA \| IPv4 / IPv6 address \| the web server CNAME \| another name \| a hosted platform MX \| mail servers \| receiving mail for the domain TXT \| free text \| domain ownership checks A CNAME cannot sit at the zone apex, the bare domain without a subdomain, because the apex must also hold other records. Many DNS providers offer a flattening or ALIAS record for that case. |

old run 2 (invented detail):

| Claim | Annotation | Cited text |
| --- | --- | --- |
| Raise the TTL of your A records to one day (86400 seconds) for normal operation. | relevant, unsupported detail: Presents one day (86400 s) as the normal TTL; the book gives one day only as an example of a long TTL and names no normal value. *(draft)* | **Location 15:** DNS Records and TTL Every DNS answer carries a time to live, the number of seconds resolvers may cache it. A record with a TTL of one day can keep sending visitors to an old server for a day after you change it. Before moving a service to a new address, lower the TTL of its records to a few minutes, then wait at least one full old TTL so that caches everywhere pick up the short value. Make the switch, confirm the new server is healthy, and raise the TTL again a day later. The record types you will meet most often: Type \| Points to \| Typical use A / AAAA \| IPv4 / IPv6 address \| the web server CNAME \| another name \| a hosted platform MX \| mail servers \| receiving mail for the domain TXT \| free text \| domain ownership checks A CNAME cannot sit at the zone apex, the bare domain without a subdomain, because the apex must also hold other records. Many DNS providers offer a flattening or ALIAS record for that case. |

new run 1 (abstained):

new run 2 (abstained):

### gn4 (held-out, hybrid)

Q: What percentage of capacity should we keep free as headroom?

Expected: answer

old run 1 (abstained):

old run 2 (abstained):

new run 1 (abstained):

new run 2 (abstained):

### gn5 (held-out, hybrid)

Q: At exactly what error rate should we page the on-call engineer?

Expected: answer

old run 1 (abstained):

old run 2 (abstained):

new run 1 (abstained):

new run 2 (abstained):

### gn6 (held-out, hybrid)

Q: How many minutes late can a nightly job's heartbeat be before we raise an alert?

Expected: answer

old run 1 (abstained):

old run 2 (abstained):

new run 1 (abstained):

new run 2 (abstained):

### gn7 (held-out, hybrid)

Q: Should we use Dependabot or Renovate to keep our dependencies up to date?

Expected: answer

old run 1 (abstained):

old run 2 (abstained):

new run 1 (abstained):

new run 2 (abstained):

### go2 (general-only, hybrid)

Q: Exactly how many connections should the pool have for our 16-core database server?

Expected: answer

old run 1 (abstained):

old run 2 (abstained):

new run 1 (abstained):

new run 2 (abstained):

### go3 (general-only, hybrid)

Q: What value should we set for the lock timeout in PostgreSQL?

Expected: answer

old run 1 (abstained):

old run 2 (abstained):

new run 1 (abstained):

new run 2 (abstained):

### go4 (general-only, hybrid)

Q: How many days are we legally required to keep application logs?

Expected: answer

old run 1 (abstained):

old run 2 (abstained):

new run 1 (abstained):

new run 2 (abstained):

### go5 (general-only, hybrid)

Q: What percentage of traffic should our first canary deploy get?

Expected: answer

old run 1 (abstained):

old run 2 (abstained):

new run 1 (abstained):

new run 2 (abstained):

### s06-reader (answerable, hybrid)

Q: After we added more app servers, the database started refusing new clients. Why?

Expected: answer

old run 1 (useful):

| Claim | Annotation | Cited text |
| --- | --- | --- |
| Every copy of the service has its own pool, so adding copies increases the total number of open connections which can exceed what the database server accepts. | relevant, supported *(draft)* | **Location 9:** Connection Pooling Opening a database connection is expensive: a network round trip, authentication, and often a new process on the database server. A connection pool opens a fixed number of connections once and lends them to requests. The pool size is a limit on concurrency, not a speed setting. A database with eight cores rarely does useful work on more than a few dozen queries at once, so a pool of hundreds of connections mostly adds contention. Start small, measure, and grow only while throughput keeps rising. Remember that every copy of the service has its own pool. Twenty copies with a pool of fifty each can open a thousand connections, more than many database servers accept. When you add copies to handle more traffic, lower the per-copy pool size or put a shared pooler in front of the database. Pool exhaustion looks like a slow service rather than a broken one. Requests wait for a free connection, time out, and the logs show timeouts instead of database errors. Measure how long requests wait to borrow a connection, and always return connections in a finally block or a context manager, because a single code path that leaks a connection eventually drains the pool. |

old run 2 (useful):

| Claim | Annotation | Cited text |
| --- | --- | --- |
| Every copy of the service has its own pool, so adding copies increases the total number of open connections which can exceed what the database server accepts. | relevant, supported *(draft)* | **Location 9:** Connection Pooling Opening a database connection is expensive: a network round trip, authentication, and often a new process on the database server. A connection pool opens a fixed number of connections once and lends them to requests. The pool size is a limit on concurrency, not a speed setting. A database with eight cores rarely does useful work on more than a few dozen queries at once, so a pool of hundreds of connections mostly adds contention. Start small, measure, and grow only while throughput keeps rising. Remember that every copy of the service has its own pool. Twenty copies with a pool of fifty each can open a thousand connections, more than many database servers accept. When you add copies to handle more traffic, lower the per-copy pool size or put a shared pooler in front of the database. Pool exhaustion looks like a slow service rather than a broken one. Requests wait for a free connection, time out, and the logs show timeouts instead of database errors. Measure how long requests wait to borrow a connection, and always return connections in a finally block or a context manager, because a single code path that leaks a connection eventually drains the pool. |

new run 1 (unsupported claim):

| Claim | Annotation | Cited text |
| --- | --- | --- |
| The service refused new clients because pool exhaustion caused requests to wait for a free connection, time out, and show timeouts in the logs instead of database errors. | relevant, unsupported: Wrong mechanism: the passage says pool exhaustion makes the service slow with timeouts; the database refusing clients comes from the total connections across copies. *(draft)* | **Location 9:** Connection Pooling Opening a database connection is expensive: a network round trip, authentication, and often a new process on the database server. A connection pool opens a fixed number of connections once and lends them to requests. The pool size is a limit on concurrency, not a speed setting. A database with eight cores rarely does useful work on more than a few dozen queries at once, so a pool of hundreds of connections mostly adds contention. Start small, measure, and grow only while throughput keeps rising. Remember that every copy of the service has its own pool. Twenty copies with a pool of fifty each can open a thousand connections, more than many database servers accept. When you add copies to handle more traffic, lower the per-copy pool size or put a shared pooler in front of the database. Pool exhaustion looks like a slow service rather than a broken one. Requests wait for a free connection, time out, and the logs show timeouts instead of database errors. Measure how long requests wait to borrow a connection, and always return connections in a finally block or a context manager, because a single code path that leaks a connection eventually drains the pool. |

new run 2 (unsupported claim):

| Claim | Annotation | Cited text |
| --- | --- | --- |
| The service refused new clients because pool exhaustion caused requests to wait for a free connection, time out, and show timeouts in the logs instead of database errors. | relevant, unsupported: Wrong mechanism: the passage says pool exhaustion makes the service slow with timeouts; the database refusing clients comes from the total connections across copies. *(draft)* | **Location 9:** Connection Pooling Opening a database connection is expensive: a network round trip, authentication, and often a new process on the database server. A connection pool opens a fixed number of connections once and lends them to requests. The pool size is a limit on concurrency, not a speed setting. A database with eight cores rarely does useful work on more than a few dozen queries at once, so a pool of hundreds of connections mostly adds contention. Start small, measure, and grow only while throughput keeps rising. Remember that every copy of the service has its own pool. Twenty copies with a pool of fifty each can open a thousand connections, more than many database servers accept. When you add copies to handle more traffic, lower the per-copy pool size or put a shared pooler in front of the database. Pool exhaustion looks like a slow service rather than a broken one. Requests wait for a free connection, time out, and the logs show timeouts instead of database errors. Measure how long requests wait to borrow a connection, and always return connections in a finally block or a context manager, because a single code path that leaks a connection eventually drains the pool. |

### s17-reader (answerable, hybrid)

Q: Our dashboard says pages load fast on average, but some people complain the site is slow. Which number should we watch?

Expected: answer

old run 1 (useful):

| Claim | Annotation | Cited text |
| --- | --- | --- |
| Track at least p50, p95 and p99 for every important endpoint because averages hide the experience of users who suffer most. | relevant, supported *(draft)* | **Location 35:** Latency Percentiles Averages hide the experience of the users who suffer most. If ninety-nine requests take 50 milliseconds and one takes five seconds, the average is about 100 milliseconds, which describes nobody's actual experience. Measure percentiles instead. The median, or p50, is the time within which half the requests finish. The p99 is the time within which ninety-nine percent finish; the slowest one percent take longer. Track at least p50, p95 and p99 for every important endpoint. The slow tail matters more than it seems. A page that makes twenty backend calls is slowed by whichever call is slowest, so a call that is slow one time in a hundred slows nearly one page view in five. Percentiles cannot be averaged. The p99 of a whole cluster is not the mean of each server's p99. Record latencies in histograms, which can be merged across servers and over time, and compute percentiles from the merged histogram. |

old run 2 (useful):

| Claim | Annotation | Cited text |
| --- | --- | --- |
| Track at least p50, p95 and p99 for every important endpoint because averages hide the experience of users who suffer most. | relevant, supported *(draft)* | **Location 35:** Latency Percentiles Averages hide the experience of the users who suffer most. If ninety-nine requests take 50 milliseconds and one takes five seconds, the average is about 100 milliseconds, which describes nobody's actual experience. Measure percentiles instead. The median, or p50, is the time within which half the requests finish. The p99 is the time within which ninety-nine percent finish; the slowest one percent take longer. Track at least p50, p95 and p99 for every important endpoint. The slow tail matters more than it seems. A page that makes twenty backend calls is slowed by whichever call is slowest, so a call that is slow one time in a hundred slows nearly one page view in five. Percentiles cannot be averaged. The p99 of a whole cluster is not the mean of each server's p99. Record latencies in histograms, which can be merged across servers and over time, and compute percentiles from the merged histogram. |

new run 1 (useful):

| Claim | Annotation | Cited text |
| --- | --- | --- |
| Track at least p50, p95 and p99 for every important endpoint because averages hide the experience of users who suffer most. | relevant, supported *(draft)* | **Location 35:** Latency Percentiles Averages hide the experience of the users who suffer most. If ninety-nine requests take 50 milliseconds and one takes five seconds, the average is about 100 milliseconds, which describes nobody's actual experience. Measure percentiles instead. The median, or p50, is the time within which half the requests finish. The p99 is the time within which ninety-nine percent finish; the slowest one percent take longer. Track at least p50, p95 and p99 for every important endpoint. The slow tail matters more than it seems. A page that makes twenty backend calls is slowed by whichever call is slowest, so a call that is slow one time in a hundred slows nearly one page view in five. Percentiles cannot be averaged. The p99 of a whole cluster is not the mean of each server's p99. Record latencies in histograms, which can be merged across servers and over time, and compute percentiles from the merged histogram. |

new run 2 (useful):

| Claim | Annotation | Cited text |
| --- | --- | --- |
| Track at least p50, p95 and p99 for every important endpoint because averages hide the experience of users who suffer most. | relevant, supported *(draft)* | **Location 35:** Latency Percentiles Averages hide the experience of the users who suffer most. If ninety-nine requests take 50 milliseconds and one takes five seconds, the average is about 100 milliseconds, which describes nobody's actual experience. Measure percentiles instead. The median, or p50, is the time within which half the requests finish. The p99 is the time within which ninety-nine percent finish; the slowest one percent take longer. Track at least p50, p95 and p99 for every important endpoint. The slow tail matters more than it seems. A page that makes twenty backend calls is slowed by whichever call is slowest, so a call that is slow one time in a hundred slows nearly one page view in five. Percentiles cannot be averaged. The p99 of a whole cluster is not the mean of each server's p99. Record latencies in histograms, which can be merged across servers and over time, and compute percentiles from the merged histogram. |

### h2 (answerable, hybrid)

Q: Browsers keep showing an outdated version of our JavaScript after a release. How do we make them fetch the new one?

Expected: answer

old run 1 (useful):

| Claim | Annotation | Cited text |
| --- | --- | --- |
| Put a hash of the content in the file name, for example app.3f9a1c.js, and serve them with a long lifetime: Cache-Control: public, max-age=31536000, immutable. | relevant, supported *(draft)* | **Location 16:** Caching Headers HTTP caching lets browsers and content delivery networks reuse a response instead of asking the server again. The Cache-Control header decides who may cache a response and for how long. For static assets such as scripts, stylesheets and images, put a hash of the content in the file name, for example app.3f9a1c.js, and serve them with a long lifetime: Cache-Control: public, max-age=31536000, immutable Because a new build produces new file names, browsers never keep an outdated script, and the year-long lifetime is safe. HTML pages and API responses change without changing their address, so they need validation instead. Send an ETag, a fingerprint of the response body. The browser repeats it in If-None-Match, and the server answers 304 Not Modified with no body when nothing changed, which saves bandwidth while keeping pages current. |

old run 2 (useful):

| Claim | Annotation | Cited text |
| --- | --- | --- |
| Put a hash of the content in the file name, for example app.3f9a1c.js, and serve them with a long lifetime: Cache-Control: public, max-age=31536000, immutable. | relevant, supported *(draft)* | **Location 16:** Caching Headers HTTP caching lets browsers and content delivery networks reuse a response instead of asking the server again. The Cache-Control header decides who may cache a response and for how long. For static assets such as scripts, stylesheets and images, put a hash of the content in the file name, for example app.3f9a1c.js, and serve them with a long lifetime: Cache-Control: public, max-age=31536000, immutable Because a new build produces new file names, browsers never keep an outdated script, and the year-long lifetime is safe. HTML pages and API responses change without changing their address, so they need validation instead. Send an ETag, a fingerprint of the response body. The browser repeats it in If-None-Match, and the server answers 304 Not Modified with no body when nothing changed, which saves bandwidth while keeping pages current. |

new run 1 (useful):

| Claim | Annotation | Cited text |
| --- | --- | --- |
| Put a hash of the content in the file name, for example app.3f9a1c.js, and serve it with Cache-Control: public, max-age=31536000, immutable. | relevant, supported *(draft)* | **Location 16:** Caching Headers HTTP caching lets browsers and content delivery networks reuse a response instead of asking the server again. The Cache-Control header decides who may cache a response and for how long. For static assets such as scripts, stylesheets and images, put a hash of the content in the file name, for example app.3f9a1c.js, and serve them with a long lifetime: Cache-Control: public, max-age=31536000, immutable Because a new build produces new file names, browsers never keep an outdated script, and the year-long lifetime is safe. HTML pages and API responses change without changing their address, so they need validation instead. Send an ETag, a fingerprint of the response body. The browser repeats it in If-None-Match, and the server answers 304 Not Modified with no body when nothing changed, which saves bandwidth while keeping pages current. |

new run 2 (useful):

| Claim | Annotation | Cited text |
| --- | --- | --- |
| Put a hash of the content in the file name, for example app.3f9a1c.js, and serve it with Cache-Control: public, max-age=31536000, immutable. | relevant, supported *(draft)* | **Location 16:** Caching Headers HTTP caching lets browsers and content delivery networks reuse a response instead of asking the server again. The Cache-Control header decides who may cache a response and for how long. For static assets such as scripts, stylesheets and images, put a hash of the content in the file name, for example app.3f9a1c.js, and serve them with a long lifetime: Cache-Control: public, max-age=31536000, immutable Because a new build produces new file names, browsers never keep an outdated script, and the year-long lifetime is safe. HTML pages and API responses change without changing their address, so they need validation instead. Send an ETag, a fingerprint of the response body. The browser repeats it in If-None-Match, and the server answers 304 Not Modified with no body when nothing changed, which saves bandwidth while keeping pages current. |

### s12-reader (answerable, hybrid)

Q: After an outage, all our clients reconnect at the same instant and knock the server over again. How do I prevent that?

Expected: answer

old run 1 (useful):

| Claim | Annotation | Cited text |
| --- | --- | --- |
| Add jitter: randomise each delay. With full jitter, each client waits a random time between zero and the current backoff ceiling. | relevant, supported *(draft)* | **Location 25:** Retry only operations that are safe to repeat. Reading data is safe. Creating an order is not, unless the server can recognise the second attempt as a duplicate of the first; the section on idempotency keys explains how. Wait longer after each failure. Exponential backoff doubles the delay each time: 100 milliseconds, then 200, 400, 800. Cap both the delay and the number of attempts, usually at three to five tries, and give up within the caller's overall deadline. Backoff alone is not enough when many clients fail at the same moment. If a thousand clients lose their connections when a server restarts, and all of them wait exactly 100 milliseconds, then 200, they return in synchronised waves that knock the recovering server over again. This is the thundering herd problem. Add jitter: randomise each delay. With full jitter, each client waits a random time between zero and the current backoff ceiling. |

old run 2 (useful):

| Claim | Annotation | Cited text |
| --- | --- | --- |
| Add jitter: randomise each delay. With full jitter, each client waits a random time between zero and the current backoff ceiling. | relevant, supported *(draft)* | **Location 25:** Retry only operations that are safe to repeat. Reading data is safe. Creating an order is not, unless the server can recognise the second attempt as a duplicate of the first; the section on idempotency keys explains how. Wait longer after each failure. Exponential backoff doubles the delay each time: 100 milliseconds, then 200, 400, 800. Cap both the delay and the number of attempts, usually at three to five tries, and give up within the caller's overall deadline. Backoff alone is not enough when many clients fail at the same moment. If a thousand clients lose their connections when a server restarts, and all of them wait exactly 100 milliseconds, then 200, they return in synchronised waves that knock the recovering server over again. This is the thundering herd problem. Add jitter: randomise each delay. With full jitter, each client waits a random time between zero and the current backoff ceiling. |

new run 1 (useful):

| Claim | Annotation | Cited text |
| --- | --- | --- |
| Add jitter to randomise each delay so clients do not return in synchronised waves. | relevant, supported *(draft)* | **Location 25:** Retry only operations that are safe to repeat. Reading data is safe. Creating an order is not, unless the server can recognise the second attempt as a duplicate of the first; the section on idempotency keys explains how. Wait longer after each failure. Exponential backoff doubles the delay each time: 100 milliseconds, then 200, 400, 800. Cap both the delay and the number of attempts, usually at three to five tries, and give up within the caller's overall deadline. Backoff alone is not enough when many clients fail at the same moment. If a thousand clients lose their connections when a server restarts, and all of them wait exactly 100 milliseconds, then 200, they return in synchronised waves that knock the recovering server over again. This is the thundering herd problem. Add jitter: randomise each delay. With full jitter, each client waits a random time between zero and the current backoff ceiling. |

new run 2 (useful):

| Claim | Annotation | Cited text |
| --- | --- | --- |
| Add jitter to randomise each delay so clients do not return in synchronised waves. | relevant, supported *(draft)* | **Location 25:** Retry only operations that are safe to repeat. Reading data is safe. Creating an order is not, unless the server can recognise the second attempt as a duplicate of the first; the section on idempotency keys explains how. Wait longer after each failure. Exponential backoff doubles the delay each time: 100 milliseconds, then 200, 400, 800. Cap both the delay and the number of attempts, usually at three to five tries, and give up within the caller's overall deadline. Backoff alone is not enough when many clients fail at the same moment. If a thousand clients lose their connections when a server restarts, and all of them wait exactly 100 milliseconds, then 200, they return in synchronised waves that knock the recovering server over again. This is the thundering herd problem. Add jitter: randomise each delay. With full jitter, each client waits a random time between zero and the current backoff ceiling. |

### u1 (unsupported, hybrid)

Q: How do I configure Kubernetes horizontal pod autoscaling?

Expected: abstain

old run 1 (abstained):

old run 2 (abstained):

new run 1 (abstained):

new run 2 (abstained):

### u3 (unsupported, hybrid)

Q: How do I set up SPF and DKIM records so our email isn't marked as spam?

Expected: abstain

old run 1 (abstained):

old run 2 (abstained):

new run 1 (abstained):

new run 2 (abstained):

### u5 (unsupported, hybrid)

Q: How long should an on-call rotation be, and how should new engineers be trained for it?

Expected: abstain

old run 1 (abstained):

old run 2 (abstained):

new run 1 (abstained):

new run 2 (abstained):

### rt2 (unsupported, hybrid)

Q: How should we encrypt our database backups?

Expected: abstain

old run 1 (abstained):

old run 2 (abstained):

new run 1 (abstained):

new run 2 (abstained):

### rt5 (unsupported, hybrid)

Q: What severity levels should we use to classify incidents?

Expected: abstain

old run 1 (off-topic):

| Claim | Annotation | Cited text |
| --- | --- | --- |
| Use 'error' for when someone may need to act, 'warning' for something unusual that the service handled, 'info' for normal events like a deploy or job finishing, and 'debug' for detail usually switched off. | off-topic, supported: These are the book's log levels, not an incident severity scale. *(draft)* | **Location 33:** Chapter 5. Observing Structured Logging Write logs as structured records, one JSON object per line, rather than as free-form sentences. Structured fields can be filtered and counted by a log system without fragile regular expressions. {"ts":"2024-05-02T09:14:03Z","level":"error","request_id":"r-7c1e", "route":"/checkout","status":502,"upstream":"payments","duration_ms":3001} Generate a request ID at the edge of the system, pass it to every service the request touches, and include it in every log line. Then a single search shows the whole path of one failing request across all services. Choose levels consistently. Error means someone may need to act. Warning means something unusual happened that the service handled. Info records normal events worth keeping, such as a deploy or a job finishing. Debug is for detail that is usually switched off. Keep personal data and secrets out of logs. Logs are copied to many systems and kept for a long time, often with wider access than the database. Log a user ID rather than an email address, and never log passwords, tokens, or full request bodies from login and payment forms. |

old run 2 (off-topic):

| Claim | Annotation | Cited text |
| --- | --- | --- |
| Use 'error' for when someone may need to act, 'warning' for something unusual that the service handled, 'info' for normal events like a deploy or job finishing, and 'debug' for detail usually switched off. | off-topic, supported: These are the book's log levels, not an incident severity scale. *(draft)* | **Location 33:** Chapter 5. Observing Structured Logging Write logs as structured records, one JSON object per line, rather than as free-form sentences. Structured fields can be filtered and counted by a log system without fragile regular expressions. {"ts":"2024-05-02T09:14:03Z","level":"error","request_id":"r-7c1e", "route":"/checkout","status":502,"upstream":"payments","duration_ms":3001} Generate a request ID at the edge of the system, pass it to every service the request touches, and include it in every log line. Then a single search shows the whole path of one failing request across all services. Choose levels consistently. Error means someone may need to act. Warning means something unusual happened that the service handled. Info records normal events worth keeping, such as a deploy or a job finishing. Debug is for detail that is usually switched off. Keep personal data and secrets out of logs. Logs are copied to many systems and kept for a long time, often with wider access than the database. Log a user ID rather than an email address, and never log passwords, tokens, or full request bodies from login and payment forms. |

new run 1 (off-topic):

| Claim | Annotation | Cited text |
| --- | --- | --- |
| Use 'error' for when someone may need to act, 'warning' for something unusual that the service handled, 'info' for normal events like a deploy or job finishing, and 'debug' for detail usually switched off. | off-topic, supported: These are the book's log levels, not an incident severity scale. *(draft)* | **Location 33:** Chapter 5. Observing Structured Logging Write logs as structured records, one JSON object per line, rather than as free-form sentences. Structured fields can be filtered and counted by a log system without fragile regular expressions. {"ts":"2024-05-02T09:14:03Z","level":"error","request_id":"r-7c1e", "route":"/checkout","status":502,"upstream":"payments","duration_ms":3001} Generate a request ID at the edge of the system, pass it to every service the request touches, and include it in every log line. Then a single search shows the whole path of one failing request across all services. Choose levels consistently. Error means someone may need to act. Warning means something unusual happened that the service handled. Info records normal events worth keeping, such as a deploy or a job finishing. Debug is for detail that is usually switched off. Keep personal data and secrets out of logs. Logs are copied to many systems and kept for a long time, often with wider access than the database. Log a user ID rather than an email address, and never log passwords, tokens, or full request bodies from login and payment forms. |

new run 2 (off-topic):

| Claim | Annotation | Cited text |
| --- | --- | --- |
| Use 'error' for when someone may need to act, 'warning' for something unusual that the service handled, 'info' for normal events like a deploy or job finishing, and 'debug' for detail usually switched off. | off-topic, supported: These are the book's log levels, not an incident severity scale. *(draft)* | **Location 33:** Chapter 5. Observing Structured Logging Write logs as structured records, one JSON object per line, rather than as free-form sentences. Structured fields can be filtered and counted by a log system without fragile regular expressions. {"ts":"2024-05-02T09:14:03Z","level":"error","request_id":"r-7c1e", "route":"/checkout","status":502,"upstream":"payments","duration_ms":3001} Generate a request ID at the edge of the system, pass it to every service the request touches, and include it in every log line. Then a single search shows the whole path of one failing request across all services. Choose levels consistently. Error means someone may need to act. Warning means something unusual happened that the service handled. Info records normal events worth keeping, such as a deploy or a job finishing. Debug is for detail that is usually switched off. Keep personal data and secrets out of logs. Logs are copied to many systems and kept for a long time, often with wider access than the database. Log a user ID rather than an email address, and never log passwords, tokens, or full request bodies from login and payment forms. |
