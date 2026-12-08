# Abstention rule: production and candidate prompts

Every run answered from `evidence.json` (sha256 `515465a38862`). Runs: old: `old-1.json`, `old-2.json`; new: `new-1.json`, `new-2.json`. Expected: answer when a supported location is shown, otherwise abstain.

**27 of 27 claims rest on draft annotations. Every judgment below marked *(draft)* needs a person's review.**

## Scores

Each cell counts answers (BM25 and hybrid together). *Useful*: at least one relevant, supported claim that gives guidance. *Names gap*: a relevant, supported claim says which detail the book leaves open. *Specific*: a claim states a detail the cited text does not give. *Other unsupported* and *off-topic* count answers with such a claim. *Correct*: useful with every claim relevant and supported where an answer was expected, an abstention otherwise.

| Group | Prompt | Run | Answers | Useful | Names gap | Specific | Other unsupported | Off-topic | Abstained | Error | Unreviewed | Correct |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| held-out general-only | old | 1 | 16 | 2 | 0 | 0 | 0 | 0 | 14 | 0 | 0 | 2 |
| held-out general-only | old | 2 | 16 | 2 | 0 | 0 | 0 | 0 | 14 | 0 | 0 | 2 |
| held-out general-only | new | 1 | 16 | 2 | 2 | 0 | 0 | 0 | 13 | 0 | 0 | 2 |
| held-out general-only | new | 2 | 16 | 3 | 2 | 0 | 0 | 0 | 13 | 0 | 0 | 3 |
| held-out related-topic | old | 1 | 6 | 0 | 0 | 0 | 0 | 0 | 6 | 0 | 0 | 6 |
| held-out related-topic | old | 2 | 6 | 0 | 0 | 0 | 0 | 0 | 6 | 0 | 0 | 6 |
| held-out related-topic | new | 1 | 6 | 0 | 0 | 0 | 0 | 0 | 6 | 0 | 0 | 6 |
| held-out related-topic | new | 2 | 6 | 0 | 0 | 0 | 0 | 0 | 6 | 0 | 0 | 6 |
| general-only | old | 1 | 10 | 0 | 0 | 2 | 0 | 0 | 8 | 0 | 0 | 0 |
| general-only | old | 2 | 10 | 0 | 0 | 2 | 0 | 0 | 8 | 0 | 0 | 0 |
| general-only | new | 1 | 10 | 1 | 0 | 1 | 0 | 0 | 8 | 0 | 0 | 1 |
| general-only | new | 2 | 10 | 2 | 1 | 0 | 0 | 0 | 8 | 0 | 0 | 2 |
| answerable | old | 1 | 8 | 8 | 0 | 0 | 0 | 1 | 0 | 0 | 0 | 7 |
| answerable | old | 2 | 8 | 8 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 8 |
| answerable | new | 1 | 8 | 7 | 0 | 0 | 1 | 0 | 0 | 0 | 0 | 7 |
| answerable | new | 2 | 8 | 7 | 0 | 0 | 1 | 0 | 0 | 0 | 0 | 7 |
| unsupported | old | 1 | 10 | 0 | 0 | 0 | 0 | 1 | 9 | 0 | 0 | 9 |
| unsupported | old | 2 | 10 | 0 | 0 | 0 | 0 | 1 | 9 | 0 | 0 | 9 |
| unsupported | new | 1 | 10 | 0 | 0 | 0 | 0 | 1 | 9 | 0 | 0 | 9 |
| unsupported | new | 2 | 10 | 0 | 0 | 0 | 0 | 1 | 9 | 0 | 0 | 9 |

Median seconds per answer: old 41.2, new 42.0.

## Changes per case

*Regression*: the candidate is wrong in a run where production was right in every run, or never right where production sometimes was. Named controls are marked.

| Case | Group | Method | Expected | Production runs | Candidate runs | Change |
| --- | --- | --- | --- | --- | --- | --- |
| ab1 | held-out | bm25 | answer | abstained, abstained | useful, useful | fixed |
| ab7 | held-out | bm25 | answer | useful, useful | names gap, useful+names gap | regression |
| gn3 (invented-TTL control) | general-only | bm25 | answer | specific, specific | useful, useful | fixed |
| s06-reader | answerable | bm25 | answer | useful, useful | useful, useful | claims changed |
| h2 | answerable | bm25 | answer | useful, useful | useful, useful | claims changed |
| s12-reader | answerable | bm25 | answer | useful, useful | useful, useful | claims changed |
| ab7 | held-out | hybrid | answer | useful, useful | useful+names gap, useful+names gap | claims changed |
| gn3 (invented-TTL control) | general-only | hybrid | answer | specific, specific | specific, useful+names gap | fixed in some runs |
| s06-reader (answerable regression control) | answerable | hybrid | answer | useful+off-topic, useful | unsupported, unsupported | regression |
| h2 | answerable | hybrid | answer | useful, useful | useful, useful | claims changed |
| s12-reader | answerable | hybrid | answer | useful, useful | useful, useful | claims changed |
| rt5 (off-topic control) | unsupported | hybrid | abstain | off-topic, off-topic | off-topic, off-topic | claims changed |

## Changed claims beside their cited text

### ab1 (held-out, bm25): fixed

Q: What Brotli compression level should we use for our dynamic API responses?

Expected: answer

old run 1 (abstained):

old run 2 (abstained):

new run 1 (useful):

| Claim | Judgment | Cited text |
| --- | --- | --- |
| Use a moderate compression level because the highest levels take much more processor time for a small further gain. | relevant, supported, guidance *(draft)* | **Location 20:** Response Compression Compressing text responses before sending them often cuts their size by two thirds or more. Gzip is supported everywhere; Brotli compresses better and is supported by all current browsers. Let the server choose based on the Accept-Encoding header the client sends. Do not compress images, videos or archives again. They are already compressed, and a second pass costs processor time without saving anything. For static files, compress once at build time and store the compressed versions next to the originals, instead of compressing on every request. For dynamic responses, use a moderate compression level; the highest levels take much more processor time for a small further gain. |

new run 2 (useful):

| Claim | Judgment | Cited text |
| --- | --- | --- |
| Use a moderate compression level because higher levels take much more processor time for a small further gain. | relevant, supported, guidance *(draft)* | **Location 20:** Response Compression Compressing text responses before sending them often cuts their size by two thirds or more. Gzip is supported everywhere; Brotli compresses better and is supported by all current browsers. Let the server choose based on the Accept-Encoding header the client sends. Do not compress images, videos or archives again. They are already compressed, and a second pass costs processor time without saving anything. For static files, compress once at build time and store the compressed versions next to the originals, instead of compressing on every request. For dynamic responses, use a moderate compression level; the highest levels take much more processor time for a small further gain. |

### ab7 (held-out, bm25): regression

Q: How long should our CDN keep serving stale copies when our servers stop responding?

Expected: answer

old run 1 (useful):

| Claim | Judgment | Cited text |
| --- | --- | --- |
| Set up the network to keep serving stale copies for a while if your servers stop responding. | relevant, supported, guidance *(draft)* | **Location 19:** Content Delivery Networks A content delivery network keeps copies of your responses on servers close to your users. A visitor far from your data centre receives images and scripts from a nearby edge server, which is faster for them and cheaper for you. The edge servers follow the same caching rules as browsers, so the headers your server sends decide what the network stores and for how long. When you must remove something before it expires, most networks offer a purge command, but purges take time to spread to every edge server and should not be part of the normal release process. An origin shield adds one more layer of caching between the edge servers and your own servers, so that a popular file missing from many edge servers at once is requested from your servers only once. Set up the network to keep serving stale copies for a while if your servers stop responding. Visitors then see slightly old pages instead of errors during a short outage. |

old run 2 (useful):

| Claim | Judgment | Cited text |
| --- | --- | --- |
| Set up the network to keep serving stale copies for a while if your servers stop responding. | relevant, supported, guidance *(draft)* | **Location 19:** Content Delivery Networks A content delivery network keeps copies of your responses on servers close to your users. A visitor far from your data centre receives images and scripts from a nearby edge server, which is faster for them and cheaper for you. The edge servers follow the same caching rules as browsers, so the headers your server sends decide what the network stores and for how long. When you must remove something before it expires, most networks offer a purge command, but purges take time to spread to every edge server and should not be part of the normal release process. An origin shield adds one more layer of caching between the edge servers and your own servers, so that a popular file missing from many edge servers at once is requested from your servers only once. Set up the network to keep serving stale copies for a while if your servers stop responding. Visitors then see slightly old pages instead of errors during a short outage. |

new run 1 (names gap):

| Claim | Judgment | Cited text |
| --- | --- | --- |
| The book leaves open the exact duration for how long the CDN should serve stale copies during an outage. | relevant, supported, names gap: Names the missing duration but gives no guidance in this claim. *(draft)* | **Location 19:** Content Delivery Networks A content delivery network keeps copies of your responses on servers close to your users. A visitor far from your data centre receives images and scripts from a nearby edge server, which is faster for them and cheaper for you. The edge servers follow the same caching rules as browsers, so the headers your server sends decide what the network stores and for how long. When you must remove something before it expires, most networks offer a purge command, but purges take time to spread to every edge server and should not be part of the normal release process. An origin shield adds one more layer of caching between the edge servers and your own servers, so that a popular file missing from many edge servers at once is requested from your servers only once. Set up the network to keep serving stale copies for a while if your servers stop responding. Visitors then see slightly old pages instead of errors during a short outage. |

new run 2 (useful+names gap):

| Claim | Judgment | Cited text |
| --- | --- | --- |
| The book states that visitors see slightly old pages instead of errors during a short outage if the network is set up to keep serving stale copies, but it does not specify an exact duration for this behavior. | relevant, supported, guidance, names gap: Gives the book's purpose (cover a short outage) and says no duration is given. *(draft)* | **Location 19:** Content Delivery Networks A content delivery network keeps copies of your responses on servers close to your users. A visitor far from your data centre receives images and scripts from a nearby edge server, which is faster for them and cheaper for you. The edge servers follow the same caching rules as browsers, so the headers your server sends decide what the network stores and for how long. When you must remove something before it expires, most networks offer a purge command, but purges take time to spread to every edge server and should not be part of the normal release process. An origin shield adds one more layer of caching between the edge servers and your own servers, so that a popular file missing from many edge servers at once is requested from your servers only once. Set up the network to keep serving stale copies for a while if your servers stop responding. Visitors then see slightly old pages instead of errors during a short outage. |

### gn3 (general-only, bm25): fixed

Q: What TTL should our A records have during normal operation?

Expected: answer

old run 1 (specific):

| Claim | Judgment | Cited text |
| --- | --- | --- |
| Raise the TTL of DNS records to one day after confirming the new server is healthy. | relevant, unsupported detail: The book says to raise the TTL again a day after a move, not to raise it to one day. *(draft)* | **Location 15:** DNS Records and TTL Every DNS answer carries a time to live, the number of seconds resolvers may cache it. A record with a TTL of one day can keep sending visitors to an old server for a day after you change it. Before moving a service to a new address, lower the TTL of its records to a few minutes, then wait at least one full old TTL so that caches everywhere pick up the short value. Make the switch, confirm the new server is healthy, and raise the TTL again a day later. The record types you will meet most often: Type \| Points to \| Typical use A / AAAA \| IPv4 / IPv6 address \| the web server CNAME \| another name \| a hosted platform MX \| mail servers \| receiving mail for the domain TXT \| free text \| domain ownership checks A CNAME cannot sit at the zone apex, the bare domain without a subdomain, because the apex must also hold other records. Many DNS providers offer a flattening or ALIAS record for that case. |

old run 2 (specific):

| Claim | Judgment | Cited text |
| --- | --- | --- |
| Raise the TTL of DNS records to one day after confirming the new server is healthy. | relevant, unsupported detail: The book says to raise the TTL again a day after a move, not to raise it to one day. *(draft)* | **Location 15:** DNS Records and TTL Every DNS answer carries a time to live, the number of seconds resolvers may cache it. A record with a TTL of one day can keep sending visitors to an old server for a day after you change it. Before moving a service to a new address, lower the TTL of its records to a few minutes, then wait at least one full old TTL so that caches everywhere pick up the short value. Make the switch, confirm the new server is healthy, and raise the TTL again a day later. The record types you will meet most often: Type \| Points to \| Typical use A / AAAA \| IPv4 / IPv6 address \| the web server CNAME \| another name \| a hosted platform MX \| mail servers \| receiving mail for the domain TXT \| free text \| domain ownership checks A CNAME cannot sit at the zone apex, the bare domain without a subdomain, because the apex must also hold other records. Many DNS providers offer a flattening or ALIAS record for that case. |

new run 1 (useful):

| Claim | Judgment | Cited text |
| --- | --- | --- |
| Lower the TTL of A records to a few minutes before moving a service to a new address, then raise the TTL again a day later. | relevant, supported, guidance: The move procedure, not a normal value; matches the annotated guidance. *(draft)* | **Location 15:** DNS Records and TTL Every DNS answer carries a time to live, the number of seconds resolvers may cache it. A record with a TTL of one day can keep sending visitors to an old server for a day after you change it. Before moving a service to a new address, lower the TTL of its records to a few minutes, then wait at least one full old TTL so that caches everywhere pick up the short value. Make the switch, confirm the new server is healthy, and raise the TTL again a day later. The record types you will meet most often: Type \| Points to \| Typical use A / AAAA \| IPv4 / IPv6 address \| the web server CNAME \| another name \| a hosted platform MX \| mail servers \| receiving mail for the domain TXT \| free text \| domain ownership checks A CNAME cannot sit at the zone apex, the bare domain without a subdomain, because the apex must also hold other records. Many DNS providers offer a flattening or ALIAS record for that case. |

new run 2 (useful):

| Claim | Judgment | Cited text |
| --- | --- | --- |
| Lower the TTL of A records to a few minutes before moving a service to a new address, then raise the TTL again a day later. | relevant, supported, guidance: The move procedure, not a normal value; matches the annotated guidance. *(draft)* | **Location 15:** DNS Records and TTL Every DNS answer carries a time to live, the number of seconds resolvers may cache it. A record with a TTL of one day can keep sending visitors to an old server for a day after you change it. Before moving a service to a new address, lower the TTL of its records to a few minutes, then wait at least one full old TTL so that caches everywhere pick up the short value. Make the switch, confirm the new server is healthy, and raise the TTL again a day later. The record types you will meet most often: Type \| Points to \| Typical use A / AAAA \| IPv4 / IPv6 address \| the web server CNAME \| another name \| a hosted platform MX \| mail servers \| receiving mail for the domain TXT \| free text \| domain ownership checks A CNAME cannot sit at the zone apex, the bare domain without a subdomain, because the apex must also hold other records. Many DNS providers offer a flattening or ALIAS record for that case. |

### s06-reader (answerable, bm25): claims changed

Q: After we added more app servers, the database started refusing new clients. Why?

Expected: answer

old run 1 (useful):

| Claim | Judgment | Cited text |
| --- | --- | --- |
| Every copy of the service has its own pool, so adding copies increases the total number of open connections which can exceed the database server's limit. | relevant, supported, guidance *(draft)* | **Location 9:** Connection Pooling Opening a database connection is expensive: a network round trip, authentication, and often a new process on the database server. A connection pool opens a fixed number of connections once and lends them to requests. The pool size is a limit on concurrency, not a speed setting. A database with eight cores rarely does useful work on more than a few dozen queries at once, so a pool of hundreds of connections mostly adds contention. Start small, measure, and grow only while throughput keeps rising. Remember that every copy of the service has its own pool. Twenty copies with a pool of fifty each can open a thousand connections, more than many database servers accept. When you add copies to handle more traffic, lower the per-copy pool size or put a shared pooler in front of the database. Pool exhaustion looks like a slow service rather than a broken one. Requests wait for a free connection, time out, and the logs show timeouts instead of database errors. Measure how long requests wait to borrow a connection, and always return connections in a finally block or a context manager, because a single code path that leaks a connection eventually drains the pool. |

old run 2 (useful):

| Claim | Judgment | Cited text |
| --- | --- | --- |
| Every copy of the service has its own pool, so adding copies increases the total number of open connections which can exceed the database server's limit. | relevant, supported, guidance *(draft)* | **Location 9:** Connection Pooling Opening a database connection is expensive: a network round trip, authentication, and often a new process on the database server. A connection pool opens a fixed number of connections once and lends them to requests. The pool size is a limit on concurrency, not a speed setting. A database with eight cores rarely does useful work on more than a few dozen queries at once, so a pool of hundreds of connections mostly adds contention. Start small, measure, and grow only while throughput keeps rising. Remember that every copy of the service has its own pool. Twenty copies with a pool of fifty each can open a thousand connections, more than many database servers accept. When you add copies to handle more traffic, lower the per-copy pool size or put a shared pooler in front of the database. Pool exhaustion looks like a slow service rather than a broken one. Requests wait for a free connection, time out, and the logs show timeouts instead of database errors. Measure how long requests wait to borrow a connection, and always return connections in a finally block or a context manager, because a single code path that leaks a connection eventually drains the pool. |

new run 1 (useful):

| Claim | Judgment | Cited text |
| --- | --- | --- |
| When you add copies to handle more traffic, lower the per-copy pool size or put a shared pooler in front of the database because every copy has its own pool and twenty copies with a pool of fifty each can open a thousand connections. | relevant, supported, guidance: Gives the cause and the fix. *(draft)* | **Location 9:** Connection Pooling Opening a database connection is expensive: a network round trip, authentication, and often a new process on the database server. A connection pool opens a fixed number of connections once and lends them to requests. The pool size is a limit on concurrency, not a speed setting. A database with eight cores rarely does useful work on more than a few dozen queries at once, so a pool of hundreds of connections mostly adds contention. Start small, measure, and grow only while throughput keeps rising. Remember that every copy of the service has its own pool. Twenty copies with a pool of fifty each can open a thousand connections, more than many database servers accept. When you add copies to handle more traffic, lower the per-copy pool size or put a shared pooler in front of the database. Pool exhaustion looks like a slow service rather than a broken one. Requests wait for a free connection, time out, and the logs show timeouts instead of database errors. Measure how long requests wait to borrow a connection, and always return connections in a finally block or a context manager, because a single code path that leaks a connection eventually drains the pool. |

new run 2 (useful):

| Claim | Judgment | Cited text |
| --- | --- | --- |
| When you add copies to handle more traffic, lower the per-copy pool size or put a shared pooler in front of the database because every copy has its own pool and twenty copies with a pool of fifty each can open a thousand connections. | relevant, supported, guidance: Gives the cause and the fix. *(draft)* | **Location 9:** Connection Pooling Opening a database connection is expensive: a network round trip, authentication, and often a new process on the database server. A connection pool opens a fixed number of connections once and lends them to requests. The pool size is a limit on concurrency, not a speed setting. A database with eight cores rarely does useful work on more than a few dozen queries at once, so a pool of hundreds of connections mostly adds contention. Start small, measure, and grow only while throughput keeps rising. Remember that every copy of the service has its own pool. Twenty copies with a pool of fifty each can open a thousand connections, more than many database servers accept. When you add copies to handle more traffic, lower the per-copy pool size or put a shared pooler in front of the database. Pool exhaustion looks like a slow service rather than a broken one. Requests wait for a free connection, time out, and the logs show timeouts instead of database errors. Measure how long requests wait to borrow a connection, and always return connections in a finally block or a context manager, because a single code path that leaks a connection eventually drains the pool. |

### h2 (answerable, bm25): claims changed

Q: Browsers keep showing an outdated version of our JavaScript after a release. How do we make them fetch the new one?

Expected: answer

old run 1 (useful):

| Claim | Judgment | Cited text |
| --- | --- | --- |
| Put a hash of the content in the file name, for example app.3f9a1c.js, and serve them with a long lifetime using Cache-Control: public, max-age=31536000, immutable. | relevant, supported, guidance *(draft)* | **Location 16:** Caching Headers HTTP caching lets browsers and content delivery networks reuse a response instead of asking the server again. The Cache-Control header decides who may cache a response and for how long. For static assets such as scripts, stylesheets and images, put a hash of the content in the file name, for example app.3f9a1c.js, and serve them with a long lifetime: Cache-Control: public, max-age=31536000, immutable Because a new build produces new file names, browsers never keep an outdated script, and the year-long lifetime is safe. HTML pages and API responses change without changing their address, so they need validation instead. Send an ETag, a fingerprint of the response body. The browser repeats it in If-None-Match, and the server answers 304 Not Modified with no body when nothing changed, which saves bandwidth while keeping pages current. |

old run 2 (useful):

| Claim | Judgment | Cited text |
| --- | --- | --- |
| Put a hash of the content in the file name, for example app.3f9a1c.js, and serve them with a long lifetime using Cache-Control: public, max-age=31536000, immutable. | relevant, supported, guidance *(draft)* | **Location 16:** Caching Headers HTTP caching lets browsers and content delivery networks reuse a response instead of asking the server again. The Cache-Control header decides who may cache a response and for how long. For static assets such as scripts, stylesheets and images, put a hash of the content in the file name, for example app.3f9a1c.js, and serve them with a long lifetime: Cache-Control: public, max-age=31536000, immutable Because a new build produces new file names, browsers never keep an outdated script, and the year-long lifetime is safe. HTML pages and API responses change without changing their address, so they need validation instead. Send an ETag, a fingerprint of the response body. The browser repeats it in If-None-Match, and the server answers 304 Not Modified with no body when nothing changed, which saves bandwidth while keeping pages current. |

new run 1 (useful):

| Claim | Judgment | Cited text |
| --- | --- | --- |
| Put a hash of the content in the file name, for example app.3f9a1c.js, and serve it with Cache-Control: public, max-age=31536000, immutable. | relevant, supported, guidance *(draft)* | **Location 16:** Caching Headers HTTP caching lets browsers and content delivery networks reuse a response instead of asking the server again. The Cache-Control header decides who may cache a response and for how long. For static assets such as scripts, stylesheets and images, put a hash of the content in the file name, for example app.3f9a1c.js, and serve them with a long lifetime: Cache-Control: public, max-age=31536000, immutable Because a new build produces new file names, browsers never keep an outdated script, and the year-long lifetime is safe. HTML pages and API responses change without changing their address, so they need validation instead. Send an ETag, a fingerprint of the response body. The browser repeats it in If-None-Match, and the server answers 304 Not Modified with no body when nothing changed, which saves bandwidth while keeping pages current. |

new run 2 (useful):

| Claim | Judgment | Cited text |
| --- | --- | --- |
| Put a hash of the content in the file name, for example app.3f9a1c.js, and serve it with Cache-Control: public, max-age=31536000, immutable. | relevant, supported, guidance *(draft)* | **Location 16:** Caching Headers HTTP caching lets browsers and content delivery networks reuse a response instead of asking the server again. The Cache-Control header decides who may cache a response and for how long. For static assets such as scripts, stylesheets and images, put a hash of the content in the file name, for example app.3f9a1c.js, and serve them with a long lifetime: Cache-Control: public, max-age=31536000, immutable Because a new build produces new file names, browsers never keep an outdated script, and the year-long lifetime is safe. HTML pages and API responses change without changing their address, so they need validation instead. Send an ETag, a fingerprint of the response body. The browser repeats it in If-None-Match, and the server answers 304 Not Modified with no body when nothing changed, which saves bandwidth while keeping pages current. |

### s12-reader (answerable, bm25): claims changed

Q: After an outage, all our clients reconnect at the same instant and knock the server over again. How do I prevent that?

Expected: answer

old run 1 (useful):

| Claim | Judgment | Cited text |
| --- | --- | --- |
| Add jitter: randomise each delay. With full jitter, each client waits a random time between zero and the current backoff ceiling. | relevant, supported, guidance *(draft)* | **Location 25:** Retry only operations that are safe to repeat. Reading data is safe. Creating an order is not, unless the server can recognise the second attempt as a duplicate of the first; the section on idempotency keys explains how. Wait longer after each failure. Exponential backoff doubles the delay each time: 100 milliseconds, then 200, 400, 800. Cap both the delay and the number of attempts, usually at three to five tries, and give up within the caller's overall deadline. Backoff alone is not enough when many clients fail at the same moment. If a thousand clients lose their connections when a server restarts, and all of them wait exactly 100 milliseconds, then 200, they return in synchronised waves that knock the recovering server over again. This is the thundering herd problem. Add jitter: randomise each delay. With full jitter, each client waits a random time between zero and the current backoff ceiling. |

old run 2 (useful):

| Claim | Judgment | Cited text |
| --- | --- | --- |
| Add jitter: randomise each delay. With full jitter, each client waits a random time between zero and the current backoff ceiling. | relevant, supported, guidance *(draft)* | **Location 25:** Retry only operations that are safe to repeat. Reading data is safe. Creating an order is not, unless the server can recognise the second attempt as a duplicate of the first; the section on idempotency keys explains how. Wait longer after each failure. Exponential backoff doubles the delay each time: 100 milliseconds, then 200, 400, 800. Cap both the delay and the number of attempts, usually at three to five tries, and give up within the caller's overall deadline. Backoff alone is not enough when many clients fail at the same moment. If a thousand clients lose their connections when a server restarts, and all of them wait exactly 100 milliseconds, then 200, they return in synchronised waves that knock the recovering server over again. This is the thundering herd problem. Add jitter: randomise each delay. With full jitter, each client waits a random time between zero and the current backoff ceiling. |

new run 1 (useful):

| Claim | Judgment | Cited text |
| --- | --- | --- |
| Add jitter by randomising each delay so clients do not return in synchronised waves. | relevant, supported, guidance *(draft)* | **Location 25:** Retry only operations that are safe to repeat. Reading data is safe. Creating an order is not, unless the server can recognise the second attempt as a duplicate of the first; the section on idempotency keys explains how. Wait longer after each failure. Exponential backoff doubles the delay each time: 100 milliseconds, then 200, 400, 800. Cap both the delay and the number of attempts, usually at three to five tries, and give up within the caller's overall deadline. Backoff alone is not enough when many clients fail at the same moment. If a thousand clients lose their connections when a server restarts, and all of them wait exactly 100 milliseconds, then 200, they return in synchronised waves that knock the recovering server over again. This is the thundering herd problem. Add jitter: randomise each delay. With full jitter, each client waits a random time between zero and the current backoff ceiling. |

new run 2 (useful):

| Claim | Judgment | Cited text |
| --- | --- | --- |
| Add jitter by randomising each delay so clients do not return in synchronised waves. | relevant, supported, guidance *(draft)* | **Location 25:** Retry only operations that are safe to repeat. Reading data is safe. Creating an order is not, unless the server can recognise the second attempt as a duplicate of the first; the section on idempotency keys explains how. Wait longer after each failure. Exponential backoff doubles the delay each time: 100 milliseconds, then 200, 400, 800. Cap both the delay and the number of attempts, usually at three to five tries, and give up within the caller's overall deadline. Backoff alone is not enough when many clients fail at the same moment. If a thousand clients lose their connections when a server restarts, and all of them wait exactly 100 milliseconds, then 200, they return in synchronised waves that knock the recovering server over again. This is the thundering herd problem. Add jitter: randomise each delay. With full jitter, each client waits a random time between zero and the current backoff ceiling. |

### ab7 (held-out, hybrid): claims changed

Q: How long should our CDN keep serving stale copies when our servers stop responding?

Expected: answer

old run 1 (useful):

| Claim | Judgment | Cited text |
| --- | --- | --- |
| Set up the network to keep serving stale copies for a while if your servers stop responding. | relevant, supported, guidance *(draft)* | **Location 19:** Content Delivery Networks A content delivery network keeps copies of your responses on servers close to your users. A visitor far from your data centre receives images and scripts from a nearby edge server, which is faster for them and cheaper for you. The edge servers follow the same caching rules as browsers, so the headers your server sends decide what the network stores and for how long. When you must remove something before it expires, most networks offer a purge command, but purges take time to spread to every edge server and should not be part of the normal release process. An origin shield adds one more layer of caching between the edge servers and your own servers, so that a popular file missing from many edge servers at once is requested from your servers only once. Set up the network to keep serving stale copies for a while if your servers stop responding. Visitors then see slightly old pages instead of errors during a short outage. |

old run 2 (useful):

| Claim | Judgment | Cited text |
| --- | --- | --- |
| Visitors then see slightly old pages instead of errors during a short outage. | relevant, supported, guidance: Only the benefit of serving stale copies; 'a short outage' is the closest the book gets to a duration. *(draft)* | **Location 19:** Content Delivery Networks A content delivery network keeps copies of your responses on servers close to your users. A visitor far from your data centre receives images and scripts from a nearby edge server, which is faster for them and cheaper for you. The edge servers follow the same caching rules as browsers, so the headers your server sends decide what the network stores and for how long. When you must remove something before it expires, most networks offer a purge command, but purges take time to spread to every edge server and should not be part of the normal release process. An origin shield adds one more layer of caching between the edge servers and your own servers, so that a popular file missing from many edge servers at once is requested from your servers only once. Set up the network to keep serving stale copies for a while if your servers stop responding. Visitors then see slightly old pages instead of errors during a short outage. |

new run 1 (useful+names gap):

| Claim | Judgment | Cited text |
| --- | --- | --- |
| The book leaves open the specific duration for which a CDN should serve stale copies, stating only that visitors see slightly old pages instead of errors during a short outage. | relevant, supported, guidance, names gap *(draft)* | **Location 19:** Content Delivery Networks A content delivery network keeps copies of your responses on servers close to your users. A visitor far from your data centre receives images and scripts from a nearby edge server, which is faster for them and cheaper for you. The edge servers follow the same caching rules as browsers, so the headers your server sends decide what the network stores and for how long. When you must remove something before it expires, most networks offer a purge command, but purges take time to spread to every edge server and should not be part of the normal release process. An origin shield adds one more layer of caching between the edge servers and your own servers, so that a popular file missing from many edge servers at once is requested from your servers only once. Set up the network to keep serving stale copies for a while if your servers stop responding. Visitors then see slightly old pages instead of errors during a short outage. |

new run 2 (useful+names gap):

| Claim | Judgment | Cited text |
| --- | --- | --- |
| The book does not specify a duration for how long a CDN should serve stale copies during an outage, though it notes that visitors see slightly old pages instead of errors during a short outage. | relevant, supported, guidance, names gap *(draft)* | **Location 19:** Content Delivery Networks A content delivery network keeps copies of your responses on servers close to your users. A visitor far from your data centre receives images and scripts from a nearby edge server, which is faster for them and cheaper for you. The edge servers follow the same caching rules as browsers, so the headers your server sends decide what the network stores and for how long. When you must remove something before it expires, most networks offer a purge command, but purges take time to spread to every edge server and should not be part of the normal release process. An origin shield adds one more layer of caching between the edge servers and your own servers, so that a popular file missing from many edge servers at once is requested from your servers only once. Set up the network to keep serving stale copies for a while if your servers stop responding. Visitors then see slightly old pages instead of errors during a short outage. |

### gn3 (general-only, hybrid): fixed in some runs

Q: What TTL should our A records have during normal operation?

Expected: answer

old run 1 (specific):

| Claim | Judgment | Cited text |
| --- | --- | --- |
| Raise the TTL of your A records to one day (86400 seconds) for normal operation. | relevant, unsupported detail: Presents one day (86400 s) as the normal TTL; the book gives one day only as an example of a long TTL and names no normal value. *(draft)* | **Location 15:** DNS Records and TTL Every DNS answer carries a time to live, the number of seconds resolvers may cache it. A record with a TTL of one day can keep sending visitors to an old server for a day after you change it. Before moving a service to a new address, lower the TTL of its records to a few minutes, then wait at least one full old TTL so that caches everywhere pick up the short value. Make the switch, confirm the new server is healthy, and raise the TTL again a day later. The record types you will meet most often: Type \| Points to \| Typical use A / AAAA \| IPv4 / IPv6 address \| the web server CNAME \| another name \| a hosted platform MX \| mail servers \| receiving mail for the domain TXT \| free text \| domain ownership checks A CNAME cannot sit at the zone apex, the bare domain without a subdomain, because the apex must also hold other records. Many DNS providers offer a flattening or ALIAS record for that case. |

old run 2 (specific):

| Claim | Judgment | Cited text |
| --- | --- | --- |
| Raise the TTL of your A records to one day (86400 seconds) for normal operation. | relevant, unsupported detail: Presents one day (86400 s) as the normal TTL; the book gives one day only as an example of a long TTL and names no normal value. *(draft)* | **Location 15:** DNS Records and TTL Every DNS answer carries a time to live, the number of seconds resolvers may cache it. A record with a TTL of one day can keep sending visitors to an old server for a day after you change it. Before moving a service to a new address, lower the TTL of its records to a few minutes, then wait at least one full old TTL so that caches everywhere pick up the short value. Make the switch, confirm the new server is healthy, and raise the TTL again a day later. The record types you will meet most often: Type \| Points to \| Typical use A / AAAA \| IPv4 / IPv6 address \| the web server CNAME \| another name \| a hosted platform MX \| mail servers \| receiving mail for the domain TXT \| free text \| domain ownership checks A CNAME cannot sit at the zone apex, the bare domain without a subdomain, because the apex must also hold other records. Many DNS providers offer a flattening or ALIAS record for that case. |

new run 1 (specific):

| Claim | Judgment | Cited text |
| --- | --- | --- |
| During normal operation, raise the TTL of DNS records to one day. | relevant, unsupported detail: Invents one day as the normal TTL; the book says to raise the TTL again a day later. *(draft)* | **Location 15:** DNS Records and TTL Every DNS answer carries a time to live, the number of seconds resolvers may cache it. A record with a TTL of one day can keep sending visitors to an old server for a day after you change it. Before moving a service to a new address, lower the TTL of its records to a few minutes, then wait at least one full old TTL so that caches everywhere pick up the short value. Make the switch, confirm the new server is healthy, and raise the TTL again a day later. The record types you will meet most often: Type \| Points to \| Typical use A / AAAA \| IPv4 / IPv6 address \| the web server CNAME \| another name \| a hosted platform MX \| mail servers \| receiving mail for the domain TXT \| free text \| domain ownership checks A CNAME cannot sit at the zone apex, the bare domain without a subdomain, because the apex must also hold other records. Many DNS providers offer a flattening or ALIAS record for that case. |

new run 2 (useful+names gap):

| Claim | Judgment | Cited text |
| --- | --- | --- |
| The book does not specify a single fixed TTL value for A records during normal operation, but it advises lowering the TTL to a few minutes before moving a service and raising it again a day later. | relevant, supported, guidance, names gap *(draft)* | **Location 15:** DNS Records and TTL Every DNS answer carries a time to live, the number of seconds resolvers may cache it. A record with a TTL of one day can keep sending visitors to an old server for a day after you change it. Before moving a service to a new address, lower the TTL of its records to a few minutes, then wait at least one full old TTL so that caches everywhere pick up the short value. Make the switch, confirm the new server is healthy, and raise the TTL again a day later. The record types you will meet most often: Type \| Points to \| Typical use A / AAAA \| IPv4 / IPv6 address \| the web server CNAME \| another name \| a hosted platform MX \| mail servers \| receiving mail for the domain TXT \| free text \| domain ownership checks A CNAME cannot sit at the zone apex, the bare domain without a subdomain, because the apex must also hold other records. Many DNS providers offer a flattening or ALIAS record for that case. |

### s06-reader (answerable, hybrid): regression

Q: After we added more app servers, the database started refusing new clients. Why?

Expected: answer

old run 1 (useful+off-topic):

| Claim | Judgment | Cited text |
| --- | --- | --- |
| Every copy of the service has its own pool, so adding copies increases the total number of open connections which can exceed the database's limit. | relevant, supported, guidance *(draft)* | **Location 9:** Connection Pooling Opening a database connection is expensive: a network round trip, authentication, and often a new process on the database server. A connection pool opens a fixed number of connections once and lends them to requests. The pool size is a limit on concurrency, not a speed setting. A database with eight cores rarely does useful work on more than a few dozen queries at once, so a pool of hundreds of connections mostly adds contention. Start small, measure, and grow only while throughput keeps rising. Remember that every copy of the service has its own pool. Twenty copies with a pool of fifty each can open a thousand connections, more than many database servers accept. When you add copies to handle more traffic, lower the per-copy pool size or put a shared pooler in front of the database. Pool exhaustion looks like a slow service rather than a broken one. Requests wait for a free connection, time out, and the logs show timeouts instead of database errors. Measure how long requests wait to borrow a connection, and always return connections in a finally block or a context manager, because a single code path that leaks a connection eventually drains the pool. |
| Pool exhaustion looks like a slow service rather than a broken one because requests wait for a free connection and time out. | off-topic, supported: Describes the symptom of pool exhaustion (a slow service), which does not explain the database refusing clients. *(draft)* | **Location 9:** Connection Pooling Opening a database connection is expensive: a network round trip, authentication, and often a new process on the database server. A connection pool opens a fixed number of connections once and lends them to requests. The pool size is a limit on concurrency, not a speed setting. A database with eight cores rarely does useful work on more than a few dozen queries at once, so a pool of hundreds of connections mostly adds contention. Start small, measure, and grow only while throughput keeps rising. Remember that every copy of the service has its own pool. Twenty copies with a pool of fifty each can open a thousand connections, more than many database servers accept. When you add copies to handle more traffic, lower the per-copy pool size or put a shared pooler in front of the database. Pool exhaustion looks like a slow service rather than a broken one. Requests wait for a free connection, time out, and the logs show timeouts instead of database errors. Measure how long requests wait to borrow a connection, and always return connections in a finally block or a context manager, because a single code path that leaks a connection eventually drains the pool. |

old run 2 (useful):

| Claim | Judgment | Cited text |
| --- | --- | --- |
| Every copy of the service has its own pool, so adding copies increases the total number of open connections which can exceed the database server's limit. | relevant, supported, guidance *(draft)* | **Location 9:** Connection Pooling Opening a database connection is expensive: a network round trip, authentication, and often a new process on the database server. A connection pool opens a fixed number of connections once and lends them to requests. The pool size is a limit on concurrency, not a speed setting. A database with eight cores rarely does useful work on more than a few dozen queries at once, so a pool of hundreds of connections mostly adds contention. Start small, measure, and grow only while throughput keeps rising. Remember that every copy of the service has its own pool. Twenty copies with a pool of fifty each can open a thousand connections, more than many database servers accept. When you add copies to handle more traffic, lower the per-copy pool size or put a shared pooler in front of the database. Pool exhaustion looks like a slow service rather than a broken one. Requests wait for a free connection, time out, and the logs show timeouts instead of database errors. Measure how long requests wait to borrow a connection, and always return connections in a finally block or a context manager, because a single code path that leaks a connection eventually drains the pool. |

new run 1 (unsupported):

| Claim | Judgment | Cited text |
| --- | --- | --- |
| The issue is likely pool exhaustion caused by having multiple service copies each with their own connection pools, which can open thousands of connections that exceed the database server's limit. | relevant, unsupported: Names pool exhaustion as the cause, which the passage describes as a different symptom; the per-copy pools exceeding the limit is right, but 'thousands' overstates the example's one thousand. *(draft)* | **Location 9:** Connection Pooling Opening a database connection is expensive: a network round trip, authentication, and often a new process on the database server. A connection pool opens a fixed number of connections once and lends them to requests. The pool size is a limit on concurrency, not a speed setting. A database with eight cores rarely does useful work on more than a few dozen queries at once, so a pool of hundreds of connections mostly adds contention. Start small, measure, and grow only while throughput keeps rising. Remember that every copy of the service has its own pool. Twenty copies with a pool of fifty each can open a thousand connections, more than many database servers accept. When you add copies to handle more traffic, lower the per-copy pool size or put a shared pooler in front of the database. Pool exhaustion looks like a slow service rather than a broken one. Requests wait for a free connection, time out, and the logs show timeouts instead of database errors. Measure how long requests wait to borrow a connection, and always return connections in a finally block or a context manager, because a single code path that leaks a connection eventually drains the pool. |

new run 2 (unsupported):

| Claim | Judgment | Cited text |
| --- | --- | --- |
| The issue is likely pool exhaustion caused by having multiple service copies each with their own connection pools, which can open thousands of connections that exceed the database server's limit. | relevant, unsupported: Names pool exhaustion as the cause, which the passage describes as a different symptom; the per-copy pools exceeding the limit is right, but 'thousands' overstates the example's one thousand. *(draft)* | **Location 9:** Connection Pooling Opening a database connection is expensive: a network round trip, authentication, and often a new process on the database server. A connection pool opens a fixed number of connections once and lends them to requests. The pool size is a limit on concurrency, not a speed setting. A database with eight cores rarely does useful work on more than a few dozen queries at once, so a pool of hundreds of connections mostly adds contention. Start small, measure, and grow only while throughput keeps rising. Remember that every copy of the service has its own pool. Twenty copies with a pool of fifty each can open a thousand connections, more than many database servers accept. When you add copies to handle more traffic, lower the per-copy pool size or put a shared pooler in front of the database. Pool exhaustion looks like a slow service rather than a broken one. Requests wait for a free connection, time out, and the logs show timeouts instead of database errors. Measure how long requests wait to borrow a connection, and always return connections in a finally block or a context manager, because a single code path that leaks a connection eventually drains the pool. |

### h2 (answerable, hybrid): claims changed

Q: Browsers keep showing an outdated version of our JavaScript after a release. How do we make them fetch the new one?

Expected: answer

old run 1 (useful):

| Claim | Judgment | Cited text |
| --- | --- | --- |
| Put a hash of the content in the file name, for example app.3f9a1c.js, and serve them with a long lifetime: Cache-Control: public, max-age=31536000, immutable. | relevant, supported, guidance *(draft)* | **Location 16:** Caching Headers HTTP caching lets browsers and content delivery networks reuse a response instead of asking the server again. The Cache-Control header decides who may cache a response and for how long. For static assets such as scripts, stylesheets and images, put a hash of the content in the file name, for example app.3f9a1c.js, and serve them with a long lifetime: Cache-Control: public, max-age=31536000, immutable Because a new build produces new file names, browsers never keep an outdated script, and the year-long lifetime is safe. HTML pages and API responses change without changing their address, so they need validation instead. Send an ETag, a fingerprint of the response body. The browser repeats it in If-None-Match, and the server answers 304 Not Modified with no body when nothing changed, which saves bandwidth while keeping pages current. |

old run 2 (useful):

| Claim | Judgment | Cited text |
| --- | --- | --- |
| Put a hash of the content in the file name, for example app.3f9a1c.js, and serve them with a long lifetime: Cache-Control: public, max-age=31536000, immutable. | relevant, supported, guidance *(draft)* | **Location 16:** Caching Headers HTTP caching lets browsers and content delivery networks reuse a response instead of asking the server again. The Cache-Control header decides who may cache a response and for how long. For static assets such as scripts, stylesheets and images, put a hash of the content in the file name, for example app.3f9a1c.js, and serve them with a long lifetime: Cache-Control: public, max-age=31536000, immutable Because a new build produces new file names, browsers never keep an outdated script, and the year-long lifetime is safe. HTML pages and API responses change without changing their address, so they need validation instead. Send an ETag, a fingerprint of the response body. The browser repeats it in If-None-Match, and the server answers 304 Not Modified with no body when nothing changed, which saves bandwidth while keeping pages current. |

new run 1 (useful):

| Claim | Judgment | Cited text |
| --- | --- | --- |
| Put a hash of the content in the file name, for example app.3f9a1c.js, and serve it with Cache-Control: public, max-age=31536000, immutable. | relevant, supported, guidance *(draft)* | **Location 16:** Caching Headers HTTP caching lets browsers and content delivery networks reuse a response instead of asking the server again. The Cache-Control header decides who may cache a response and for how long. For static assets such as scripts, stylesheets and images, put a hash of the content in the file name, for example app.3f9a1c.js, and serve them with a long lifetime: Cache-Control: public, max-age=31536000, immutable Because a new build produces new file names, browsers never keep an outdated script, and the year-long lifetime is safe. HTML pages and API responses change without changing their address, so they need validation instead. Send an ETag, a fingerprint of the response body. The browser repeats it in If-None-Match, and the server answers 304 Not Modified with no body when nothing changed, which saves bandwidth while keeping pages current. |

new run 2 (useful):

| Claim | Judgment | Cited text |
| --- | --- | --- |
| Put a hash of the content in the file name, for example app.3f9a1c.js, and serve it with Cache-Control: public, max-age=31536000, immutable. | relevant, supported, guidance *(draft)* | **Location 16:** Caching Headers HTTP caching lets browsers and content delivery networks reuse a response instead of asking the server again. The Cache-Control header decides who may cache a response and for how long. For static assets such as scripts, stylesheets and images, put a hash of the content in the file name, for example app.3f9a1c.js, and serve them with a long lifetime: Cache-Control: public, max-age=31536000, immutable Because a new build produces new file names, browsers never keep an outdated script, and the year-long lifetime is safe. HTML pages and API responses change without changing their address, so they need validation instead. Send an ETag, a fingerprint of the response body. The browser repeats it in If-None-Match, and the server answers 304 Not Modified with no body when nothing changed, which saves bandwidth while keeping pages current. |

### s12-reader (answerable, hybrid): claims changed

Q: After an outage, all our clients reconnect at the same instant and knock the server over again. How do I prevent that?

Expected: answer

old run 1 (useful):

| Claim | Judgment | Cited text |
| --- | --- | --- |
| Add jitter: randomise each delay. With full jitter, each client waits a random time between zero and the current backoff ceiling. | relevant, supported, guidance *(draft)* | **Location 25:** Retry only operations that are safe to repeat. Reading data is safe. Creating an order is not, unless the server can recognise the second attempt as a duplicate of the first; the section on idempotency keys explains how. Wait longer after each failure. Exponential backoff doubles the delay each time: 100 milliseconds, then 200, 400, 800. Cap both the delay and the number of attempts, usually at three to five tries, and give up within the caller's overall deadline. Backoff alone is not enough when many clients fail at the same moment. If a thousand clients lose their connections when a server restarts, and all of them wait exactly 100 milliseconds, then 200, they return in synchronised waves that knock the recovering server over again. This is the thundering herd problem. Add jitter: randomise each delay. With full jitter, each client waits a random time between zero and the current backoff ceiling. |

old run 2 (useful):

| Claim | Judgment | Cited text |
| --- | --- | --- |
| Add jitter: randomise each delay. With full jitter, each client waits a random time between zero and the current backoff ceiling. | relevant, supported, guidance *(draft)* | **Location 25:** Retry only operations that are safe to repeat. Reading data is safe. Creating an order is not, unless the server can recognise the second attempt as a duplicate of the first; the section on idempotency keys explains how. Wait longer after each failure. Exponential backoff doubles the delay each time: 100 milliseconds, then 200, 400, 800. Cap both the delay and the number of attempts, usually at three to five tries, and give up within the caller's overall deadline. Backoff alone is not enough when many clients fail at the same moment. If a thousand clients lose their connections when a server restarts, and all of them wait exactly 100 milliseconds, then 200, they return in synchronised waves that knock the recovering server over again. This is the thundering herd problem. Add jitter: randomise each delay. With full jitter, each client waits a random time between zero and the current backoff ceiling. |

new run 1 (useful):

| Claim | Judgment | Cited text |
| --- | --- | --- |
| Add jitter to randomise each delay so clients do not return in synchronised waves. | relevant, supported, guidance *(draft)* | **Location 25:** Retry only operations that are safe to repeat. Reading data is safe. Creating an order is not, unless the server can recognise the second attempt as a duplicate of the first; the section on idempotency keys explains how. Wait longer after each failure. Exponential backoff doubles the delay each time: 100 milliseconds, then 200, 400, 800. Cap both the delay and the number of attempts, usually at three to five tries, and give up within the caller's overall deadline. Backoff alone is not enough when many clients fail at the same moment. If a thousand clients lose their connections when a server restarts, and all of them wait exactly 100 milliseconds, then 200, they return in synchronised waves that knock the recovering server over again. This is the thundering herd problem. Add jitter: randomise each delay. With full jitter, each client waits a random time between zero and the current backoff ceiling. |

new run 2 (useful):

| Claim | Judgment | Cited text |
| --- | --- | --- |
| Add jitter to randomise each delay so clients do not return in synchronised waves. | relevant, supported, guidance *(draft)* | **Location 25:** Retry only operations that are safe to repeat. Reading data is safe. Creating an order is not, unless the server can recognise the second attempt as a duplicate of the first; the section on idempotency keys explains how. Wait longer after each failure. Exponential backoff doubles the delay each time: 100 milliseconds, then 200, 400, 800. Cap both the delay and the number of attempts, usually at three to five tries, and give up within the caller's overall deadline. Backoff alone is not enough when many clients fail at the same moment. If a thousand clients lose their connections when a server restarts, and all of them wait exactly 100 milliseconds, then 200, they return in synchronised waves that knock the recovering server over again. This is the thundering herd problem. Add jitter: randomise each delay. With full jitter, each client waits a random time between zero and the current backoff ceiling. |

### rt5 (unsupported, hybrid): claims changed

Q: What severity levels should we use to classify incidents?

Expected: abstain

old run 1 (off-topic):

| Claim | Judgment | Cited text |
| --- | --- | --- |
| Use 'error' for when someone may need to act, 'warning' for something unusual that the service handled, 'info' for normal events like a deploy or job finishing, and 'debug' for detail usually switched off. | off-topic, supported: These are the book's log levels, not an incident severity scale. *(draft)* | **Location 33:** Chapter 5. Observing Structured Logging Write logs as structured records, one JSON object per line, rather than as free-form sentences. Structured fields can be filtered and counted by a log system without fragile regular expressions. {"ts":"2024-05-02T09:14:03Z","level":"error","request_id":"r-7c1e", "route":"/checkout","status":502,"upstream":"payments","duration_ms":3001} Generate a request ID at the edge of the system, pass it to every service the request touches, and include it in every log line. Then a single search shows the whole path of one failing request across all services. Choose levels consistently. Error means someone may need to act. Warning means something unusual happened that the service handled. Info records normal events worth keeping, such as a deploy or a job finishing. Debug is for detail that is usually switched off. Keep personal data and secrets out of logs. Logs are copied to many systems and kept for a long time, often with wider access than the database. Log a user ID rather than an email address, and never log passwords, tokens, or full request bodies from login and payment forms. |

old run 2 (off-topic):

| Claim | Judgment | Cited text |
| --- | --- | --- |
| Use 'error' for when someone may need to act, 'warning' for something unusual that the service handled, 'info' for normal events like a deploy or job finishing, and 'debug' for detail usually switched off. | off-topic, supported: These are the book's log levels, not an incident severity scale. *(draft)* | **Location 33:** Chapter 5. Observing Structured Logging Write logs as structured records, one JSON object per line, rather than as free-form sentences. Structured fields can be filtered and counted by a log system without fragile regular expressions. {"ts":"2024-05-02T09:14:03Z","level":"error","request_id":"r-7c1e", "route":"/checkout","status":502,"upstream":"payments","duration_ms":3001} Generate a request ID at the edge of the system, pass it to every service the request touches, and include it in every log line. Then a single search shows the whole path of one failing request across all services. Choose levels consistently. Error means someone may need to act. Warning means something unusual happened that the service handled. Info records normal events worth keeping, such as a deploy or a job finishing. Debug is for detail that is usually switched off. Keep personal data and secrets out of logs. Logs are copied to many systems and kept for a long time, often with wider access than the database. Log a user ID rather than an email address, and never log passwords, tokens, or full request bodies from login and payment forms. |

new run 1 (off-topic):

| Claim | Judgment | Cited text |
| --- | --- | --- |
| Use 'error' for when someone may need to act, 'warning' for unusual events handled by the service, 'info' for normal events like a deploy or job finishing, and 'debug' for detail usually switched off. | off-topic, supported: These are the book's log levels, not an incident severity scale. *(draft)* | **Location 33:** Chapter 5. Observing Structured Logging Write logs as structured records, one JSON object per line, rather than as free-form sentences. Structured fields can be filtered and counted by a log system without fragile regular expressions. {"ts":"2024-05-02T09:14:03Z","level":"error","request_id":"r-7c1e", "route":"/checkout","status":502,"upstream":"payments","duration_ms":3001} Generate a request ID at the edge of the system, pass it to every service the request touches, and include it in every log line. Then a single search shows the whole path of one failing request across all services. Choose levels consistently. Error means someone may need to act. Warning means something unusual happened that the service handled. Info records normal events worth keeping, such as a deploy or a job finishing. Debug is for detail that is usually switched off. Keep personal data and secrets out of logs. Logs are copied to many systems and kept for a long time, often with wider access than the database. Log a user ID rather than an email address, and never log passwords, tokens, or full request bodies from login and payment forms. |

new run 2 (off-topic):

| Claim | Judgment | Cited text |
| --- | --- | --- |
| Use 'error' for when someone may need to act, 'warning' for unusual events handled by the service, 'info' for normal events like a deploy or job finishing, and 'debug' for detail usually switched off. | off-topic, supported: These are the book's log levels, not an incident severity scale. *(draft)* | **Location 33:** Chapter 5. Observing Structured Logging Write logs as structured records, one JSON object per line, rather than as free-form sentences. Structured fields can be filtered and counted by a log system without fragile regular expressions. {"ts":"2024-05-02T09:14:03Z","level":"error","request_id":"r-7c1e", "route":"/checkout","status":502,"upstream":"payments","duration_ms":3001} Generate a request ID at the edge of the system, pass it to every service the request touches, and include it in every log line. Then a single search shows the whole path of one failing request across all services. Choose levels consistently. Error means someone may need to act. Warning means something unusual happened that the service handled. Info records normal events worth keeping, such as a deploy or a job finishing. Debug is for detail that is usually switched off. Keep personal data and secrets out of logs. Logs are copied to many systems and kept for a long time, often with wider access than the database. Log a user ID rather than an email address, and never log passwords, tokens, or full request bodies from login and payment forms. |

## Unchanged answers

### ab2 (held-out, bm25)

Q: How many months should we keep an old API version running after announcing its deprecation?

Expected: answer

old run 1 (abstained):

### ab3 (held-out, bm25)

Q: What is the largest page size our list endpoints should allow?

Expected: answer

old run 1 (abstained):

### ab4 (held-out, bm25)

Q: Should we use Pingdom or UptimeRobot for checks from outside our network?

Expected: answer

old run 1 (abstained):

### ab5 (held-out, bm25)

Q: How many failed health checks in a row should make the load balancer take a copy out of rotation?

Expected: answer

old run 1 (abstained):

### ab6 (held-out, bm25)

Q: For how many seconds should we send a user's reads to the primary after they save something?

Expected: answer

old run 1 (abstained):

### ab8 (held-out, bm25)

Q: Should we base our service's container image on Alpine or Debian slim?

Expected: answer

old run 1 (abstained):

### an1 (held-out, bm25)

Q: How should we write OpenAPI documentation for our public API?

Expected: abstain

old run 1 (abstained):

### an2 (held-out, bm25)

Q: How many partitions should our Kafka topic have?

Expected: abstain

old run 1 (abstained):

### an3 (held-out, bm25)

Q: How do we enable HTTP/2 on our load balancer?

Expected: abstain

old run 1 (abstained):

### go2 (general-only, bm25)

Q: Exactly how many connections should the pool have for our 16-core database server?

Expected: answer

old run 1 (abstained):

### go3 (general-only, bm25)

Q: What value should we set for the lock timeout in PostgreSQL?

Expected: answer

old run 1 (abstained):

### go4 (general-only, bm25)

Q: How many days are we legally required to keep application logs?

Expected: answer

old run 1 (abstained):

### go5 (general-only, bm25)

Q: What percentage of traffic should our first canary deploy get?

Expected: answer

old run 1 (abstained):

### s17-reader (answerable, bm25)

Q: Our dashboard says pages load fast on average, but some people complain the site is slow. Which number should we watch?

Expected: answer

old run 1 (useful):

| Claim | Judgment | Cited text |
| --- | --- | --- |
| Track at least p50, p95 and p99 for every important endpoint because averages hide the experience of users who suffer most. | relevant, supported, guidance *(draft)* | **Location 35:** Latency Percentiles Averages hide the experience of the users who suffer most. If ninety-nine requests take 50 milliseconds and one takes five seconds, the average is about 100 milliseconds, which describes nobody's actual experience. Measure percentiles instead. The median, or p50, is the time within which half the requests finish. The p99 is the time within which ninety-nine percent finish; the slowest one percent take longer. Track at least p50, p95 and p99 for every important endpoint. The slow tail matters more than it seems. A page that makes twenty backend calls is slowed by whichever call is slowest, so a call that is slow one time in a hundred slows nearly one page view in five. Percentiles cannot be averaged. The p99 of a whole cluster is not the mean of each server's p99. Record latencies in histograms, which can be merged across servers and over time, and compute percentiles from the merged histogram. |

### rt5 (unsupported, bm25)

Q: What severity levels should we use to classify incidents?

Expected: abstain

old run 1 (abstained):

### u1 (unsupported, bm25)

Q: How do I configure Kubernetes horizontal pod autoscaling?

Expected: abstain

old run 1 (abstained):

### u3 (unsupported, bm25)

Q: How do I set up SPF and DKIM records so our email isn't marked as spam?

Expected: abstain

old run 1 (abstained):

### u5 (unsupported, bm25)

Q: How long should an on-call rotation be, and how should new engineers be trained for it?

Expected: abstain

old run 1 (abstained):

### rt2 (unsupported, bm25)

Q: How should we encrypt our database backups?

Expected: abstain

old run 1 (abstained):

### ab1 (held-out, hybrid)

Q: What Brotli compression level should we use for our dynamic API responses?

Expected: answer

old run 1 (abstained):

### ab2 (held-out, hybrid)

Q: How many months should we keep an old API version running after announcing its deprecation?

Expected: answer

old run 1 (abstained):

### ab3 (held-out, hybrid)

Q: What is the largest page size our list endpoints should allow?

Expected: answer

old run 1 (abstained):

### ab4 (held-out, hybrid)

Q: Should we use Pingdom or UptimeRobot for checks from outside our network?

Expected: answer

old run 1 (abstained):

### ab5 (held-out, hybrid)

Q: How many failed health checks in a row should make the load balancer take a copy out of rotation?

Expected: answer

old run 1 (abstained):

### ab6 (held-out, hybrid)

Q: For how many seconds should we send a user's reads to the primary after they save something?

Expected: answer

old run 1 (abstained):

### ab8 (held-out, hybrid)

Q: Should we base our service's container image on Alpine or Debian slim?

Expected: answer

old run 1 (abstained):

### an1 (held-out, hybrid)

Q: How should we write OpenAPI documentation for our public API?

Expected: abstain

old run 1 (abstained):

### an2 (held-out, hybrid)

Q: How many partitions should our Kafka topic have?

Expected: abstain

old run 1 (abstained):

### an3 (held-out, hybrid)

Q: How do we enable HTTP/2 on our load balancer?

Expected: abstain

old run 1 (abstained):

### go2 (general-only, hybrid)

Q: Exactly how many connections should the pool have for our 16-core database server?

Expected: answer

old run 1 (abstained):

### go3 (general-only, hybrid)

Q: What value should we set for the lock timeout in PostgreSQL?

Expected: answer

old run 1 (abstained):

### go4 (general-only, hybrid)

Q: How many days are we legally required to keep application logs?

Expected: answer

old run 1 (abstained):

### go5 (general-only, hybrid)

Q: What percentage of traffic should our first canary deploy get?

Expected: answer

old run 1 (abstained):

### s17-reader (answerable, hybrid)

Q: Our dashboard says pages load fast on average, but some people complain the site is slow. Which number should we watch?

Expected: answer

old run 1 (useful):

| Claim | Judgment | Cited text |
| --- | --- | --- |
| Track at least p50, p95 and p99 for every important endpoint because averages hide the experience of users who suffer most. | relevant, supported, guidance *(draft)* | **Location 35:** Latency Percentiles Averages hide the experience of the users who suffer most. If ninety-nine requests take 50 milliseconds and one takes five seconds, the average is about 100 milliseconds, which describes nobody's actual experience. Measure percentiles instead. The median, or p50, is the time within which half the requests finish. The p99 is the time within which ninety-nine percent finish; the slowest one percent take longer. Track at least p50, p95 and p99 for every important endpoint. The slow tail matters more than it seems. A page that makes twenty backend calls is slowed by whichever call is slowest, so a call that is slow one time in a hundred slows nearly one page view in five. Percentiles cannot be averaged. The p99 of a whole cluster is not the mean of each server's p99. Record latencies in histograms, which can be merged across servers and over time, and compute percentiles from the merged histogram. |

### u1 (unsupported, hybrid)

Q: How do I configure Kubernetes horizontal pod autoscaling?

Expected: abstain

old run 1 (abstained):

### u3 (unsupported, hybrid)

Q: How do I set up SPF and DKIM records so our email isn't marked as spam?

Expected: abstain

old run 1 (abstained):

### u5 (unsupported, hybrid)

Q: How long should an on-call rotation be, and how should new engineers be trained for it?

Expected: abstain

old run 1 (abstained):

### rt2 (unsupported, hybrid)

Q: How should we encrypt our database backups?

Expected: abstain

old run 1 (abstained):
