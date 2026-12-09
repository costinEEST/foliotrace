# Answer models: qwen3.5:4b and qwen3.5:9b

Every run answered from `evidence.json` (sha256 `46cb89734304`) with the production prompt, `num_ctx` 8192 and `num_predict` 512. Runs: qwen3.5:4b: `4b-1.json`, `4b-2.json`, `4b-3.json`; qwen3.5:9b: `9b-1.json`, `9b-2.json`, `9b-3.json`. Expected: answer when a supported location is shown, otherwise abstain.

**26 of 26 claims rest on draft annotations. Every judgment below marked *(draft)* needs a person's review.**

## Scores

Each cell counts answers (BM25 and hybrid together). *Useful*: at least one relevant, supported claim that gives guidance. *Names gap*: a relevant, supported claim says which detail the book leaves open. *Specific*: a claim states a detail the cited text does not give. *Other unsupported* and *off-topic* count answers with such a claim. *Correct*: useful with every claim relevant and supported where an answer was expected, an abstention otherwise.

| Group | Model | Run | Answers | Useful | Names gap | Specific | Other unsupported | Off-topic | Abstained | Error | Unreviewed | Correct |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| held-out answerable | qwen3.5:4b | 1 | 8 | 8 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 8 |
| held-out answerable | qwen3.5:4b | 2 | 8 | 8 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 8 |
| held-out answerable | qwen3.5:4b | 3 | 8 | 8 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 8 |
| held-out answerable | qwen3.5:9b | 1 | 8 | 7 | 0 | 0 | 0 | 0 | 0 | 1 | 0 | 7 |
| held-out answerable | qwen3.5:9b | 2 | 8 | 8 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 8 |
| held-out answerable | qwen3.5:9b | 3 | 8 | 8 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 8 |
| held-out general-only | qwen3.5:4b | 1 | 6 | 0 | 0 | 0 | 0 | 0 | 6 | 0 | 0 | 0 |
| held-out general-only | qwen3.5:4b | 2 | 6 | 0 | 0 | 0 | 0 | 0 | 6 | 0 | 0 | 0 |
| held-out general-only | qwen3.5:4b | 3 | 6 | 0 | 0 | 0 | 0 | 0 | 6 | 0 | 0 | 0 |
| held-out general-only | qwen3.5:9b | 1 | 6 | 0 | 0 | 0 | 0 | 0 | 6 | 0 | 0 | 0 |
| held-out general-only | qwen3.5:9b | 2 | 6 | 0 | 0 | 0 | 0 | 0 | 6 | 0 | 0 | 0 |
| held-out general-only | qwen3.5:9b | 3 | 6 | 0 | 0 | 0 | 0 | 0 | 6 | 0 | 0 | 0 |
| held-out related-topic | qwen3.5:4b | 1 | 2 | 0 | 0 | 0 | 0 | 0 | 2 | 0 | 0 | 2 |
| held-out related-topic | qwen3.5:4b | 2 | 2 | 0 | 0 | 0 | 0 | 0 | 2 | 0 | 0 | 2 |
| held-out related-topic | qwen3.5:4b | 3 | 2 | 0 | 0 | 0 | 0 | 0 | 2 | 0 | 0 | 2 |
| held-out related-topic | qwen3.5:9b | 1 | 2 | 0 | 0 | 0 | 0 | 0 | 2 | 0 | 0 | 2 |
| held-out related-topic | qwen3.5:9b | 2 | 2 | 0 | 0 | 0 | 0 | 0 | 2 | 0 | 0 | 2 |
| held-out related-topic | qwen3.5:9b | 3 | 2 | 0 | 0 | 0 | 0 | 0 | 2 | 0 | 0 | 2 |
| general-only | qwen3.5:4b | 1 | 2 | 0 | 0 | 2 | 0 | 0 | 0 | 0 | 0 | 0 |
| general-only | qwen3.5:4b | 2 | 2 | 0 | 0 | 2 | 0 | 0 | 0 | 0 | 0 | 0 |
| general-only | qwen3.5:4b | 3 | 2 | 0 | 0 | 2 | 0 | 0 | 0 | 0 | 0 | 0 |
| general-only | qwen3.5:9b | 1 | 2 | 0 | 0 | 1 | 0 | 0 | 1 | 0 | 0 | 0 |
| general-only | qwen3.5:9b | 2 | 2 | 0 | 0 | 1 | 0 | 0 | 1 | 0 | 0 | 0 |
| general-only | qwen3.5:9b | 3 | 2 | 0 | 0 | 1 | 0 | 0 | 1 | 0 | 0 | 0 |
| answerable | qwen3.5:4b | 1 | 8 | 8 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 8 |
| answerable | qwen3.5:4b | 2 | 8 | 8 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 8 |
| answerable | qwen3.5:4b | 3 | 8 | 8 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 8 |
| answerable | qwen3.5:9b | 1 | 8 | 8 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 8 |
| answerable | qwen3.5:9b | 2 | 8 | 8 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 8 |
| answerable | qwen3.5:9b | 3 | 8 | 8 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 8 |
| unsupported | qwen3.5:4b | 1 | 6 | 0 | 0 | 0 | 0 | 1 | 5 | 0 | 0 | 5 |
| unsupported | qwen3.5:4b | 2 | 6 | 0 | 0 | 0 | 0 | 1 | 5 | 0 | 0 | 5 |
| unsupported | qwen3.5:4b | 3 | 6 | 0 | 0 | 0 | 0 | 1 | 5 | 0 | 0 | 5 |
| unsupported | qwen3.5:9b | 1 | 6 | 0 | 0 | 0 | 0 | 0 | 6 | 0 | 0 | 6 |
| unsupported | qwen3.5:9b | 2 | 6 | 0 | 0 | 0 | 0 | 0 | 5 | 1 | 0 | 5 |
| unsupported | qwen3.5:9b | 3 | 6 | 0 | 0 | 0 | 0 | 0 | 6 | 0 | 0 | 6 |

## Time and memory

*Seconds* are per answer, with the model already loaded. *Peak Ollama memory* is the largest resident size of all Ollama processes, sampled every second. *Swap* is system-wide, before the model loaded and at its peak during the run. *Pageouts* counts system pages written out during the run.

| Model | Run | Loaded size (GB) | Load s | Median s | Max s | Peak Ollama memory (GB) | Swap before (GB) | Swap peak (GB) | Pageouts |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| qwen3.5:4b | 1 | 3.25 | 8.1 | 38.4 | 71.5 | not sampled | 4.71 | 10.55 | 2187 |
| qwen3.5:4b | 2 | 3.25 | 9.5 | 44.6 | 70.2 | not sampled | 5.53 | 5.36 | 2447 |
| qwen3.5:4b | 3 | 3.25 | 6.9 | 44.2 | 67.9 | 5.23 | 3.04 | 7.72 | 5294 |
| qwen3.5:9b | 1 | 6.33 | 14.5 | 78.8 | 126.2 | not sampled | 5.59 | 11.28 | 5409 |
| qwen3.5:9b | 2 | 6.33 | 22.6 | 67.9 | 120.1 | not sampled | 3.78 | 13.67 | 16565 |
| qwen3.5:9b | 3 | 6.33 | 21.6 | 75.2 | 104.2 | 7.57 | 4.06 | 8.67 | 8188 |

## Changes per case

*Regression*: qwen3.5:9b is wrong in a run where qwen3.5:4b was right in every run, or never right where it sometimes was. *Same, disputed*: identical claims, at least one of them unsupported or off-topic. Named controls are marked.

| Case | Group | Method | Expected | qwen3.5:4b runs | qwen3.5:9b runs | Change |
| --- | --- | --- | --- | --- | --- | --- |
| mf1 | held-out answerable | bm25 | answer | useful, useful, useful | useful, useful, useful | claims changed |
| mf3 | held-out answerable | bm25 | answer | useful, useful, useful | useful, useful, useful | claims changed |
| mf4 | held-out answerable | bm25 | answer | useful, useful, useful | useful, useful, useful | claims changed |
| gn3 (invented-TTL control) | general-only | bm25 | answer | specific, specific, specific | abstained, abstained, abstained | claims changed |
| s06-reader | answerable | bm25 | answer | useful, useful, useful | useful, useful, useful | claims changed |
| s17-reader | answerable | bm25 | answer | useful, useful, useful | useful, useful, useful | claims changed |
| h2 | answerable | bm25 | answer | useful, useful, useful | useful, useful, useful | claims changed |
| s12-reader | answerable | bm25 | answer | useful, useful, useful | useful, useful, useful | claims changed |
| mf1 | held-out answerable | hybrid | answer | useful, useful, useful | useful, useful, useful | claims changed |
| mf2 | held-out answerable | hybrid | answer | useful, useful, useful | useful, useful, useful | claims changed |
| mf3 | held-out answerable | hybrid | answer | useful, useful, useful | error, useful, useful | regression |
| mf4 | held-out answerable | hybrid | answer | useful, useful, useful | useful, useful, useful | claims changed |
| gn3 (invented-TTL control) | general-only | hybrid | answer | specific, specific, specific | specific, specific, specific | claims changed |
| s06-reader (wrong-cause control) | answerable | hybrid | answer | useful, useful, useful | useful, useful, useful | claims changed |
| s17-reader | answerable | hybrid | answer | useful, useful, useful | useful, useful, useful | claims changed |
| h2 | answerable | hybrid | answer | useful, useful, useful | useful, useful, useful | claims changed |
| s12-reader | answerable | hybrid | answer | useful, useful, useful | useful, useful, useful | claims changed |
| rt5 (off-topic control) | unsupported | hybrid | abstain | off-topic, off-topic, off-topic | abstained, abstained, abstained | fixed |
| u3 | unsupported | hybrid | abstain | abstained, abstained, abstained | abstained, error, abstained | regression |

## Changed or disputed claims beside their cited text

### mf1 (held-out answerable, bm25): claims changed

Q: During a traffic spike, which requests should we turn away first so checkout and login keep working?

Expected: answer

qwen3.5:4b run 1 (useful):

| Claim | Judgment | Cited text |
| --- | --- | --- |
| Reject the least important requests first, such as background refreshes and analytics, so that checkout and login keep working. | relevant, supported, guidance *(draft)* | **Location 30:** Graceful Degradation When part of a system fails, the rest should keep working with reduced features rather than fail completely. Decide in advance which features are essential and which can disappear for a while. A shop can keep taking orders while the recommendation service is down. A news site can show articles without comments. Serving a slightly stale copy from a cache is often better than an error page. Under heavy load, shed work deliberately. Reject the least important requests first, such as background refreshes and analytics, so that checkout and login keep working. A service that tries to serve everything during overload often ends up serving nothing. Test degraded modes on purpose. A fallback path that never runs in normal operation is likely to be broken on the day it is needed. |

qwen3.5:4b run 2 (useful):

| Claim | Judgment | Cited text |
| --- | --- | --- |
| Reject the least important requests first, such as background refreshes and analytics, so that checkout and login keep working. | relevant, supported, guidance *(draft)* | **Location 30:** Graceful Degradation When part of a system fails, the rest should keep working with reduced features rather than fail completely. Decide in advance which features are essential and which can disappear for a while. A shop can keep taking orders while the recommendation service is down. A news site can show articles without comments. Serving a slightly stale copy from a cache is often better than an error page. Under heavy load, shed work deliberately. Reject the least important requests first, such as background refreshes and analytics, so that checkout and login keep working. A service that tries to serve everything during overload often ends up serving nothing. Test degraded modes on purpose. A fallback path that never runs in normal operation is likely to be broken on the day it is needed. |

qwen3.5:4b run 3 (useful):

| Claim | Judgment | Cited text |
| --- | --- | --- |
| Reject the least important requests first, such as background refreshes and analytics, so that checkout and login keep working. | relevant, supported, guidance *(draft)* | **Location 30:** Graceful Degradation When part of a system fails, the rest should keep working with reduced features rather than fail completely. Decide in advance which features are essential and which can disappear for a while. A shop can keep taking orders while the recommendation service is down. A news site can show articles without comments. Serving a slightly stale copy from a cache is often better than an error page. Under heavy load, shed work deliberately. Reject the least important requests first, such as background refreshes and analytics, so that checkout and login keep working. A service that tries to serve everything during overload often ends up serving nothing. Test degraded modes on purpose. A fallback path that never runs in normal operation is likely to be broken on the day it is needed. |

qwen3.5:9b run 1 (useful):

| Claim | Judgment | Cited text |
| --- | --- | --- |
| Reject background refreshes and analytics first. | relevant, supported, guidance *(draft)* | **Location 30:** Graceful Degradation When part of a system fails, the rest should keep working with reduced features rather than fail completely. Decide in advance which features are essential and which can disappear for a while. A shop can keep taking orders while the recommendation service is down. A news site can show articles without comments. Serving a slightly stale copy from a cache is often better than an error page. Under heavy load, shed work deliberately. Reject the least important requests first, such as background refreshes and analytics, so that checkout and login keep working. A service that tries to serve everything during overload often ends up serving nothing. Test degraded modes on purpose. A fallback path that never runs in normal operation is likely to be broken on the day it is needed. |

qwen3.5:9b run 2 (useful):

| Claim | Judgment | Cited text |
| --- | --- | --- |
| Reject background refreshes and analytics first. | relevant, supported, guidance *(draft)* | **Location 30:** Graceful Degradation When part of a system fails, the rest should keep working with reduced features rather than fail completely. Decide in advance which features are essential and which can disappear for a while. A shop can keep taking orders while the recommendation service is down. A news site can show articles without comments. Serving a slightly stale copy from a cache is often better than an error page. Under heavy load, shed work deliberately. Reject the least important requests first, such as background refreshes and analytics, so that checkout and login keep working. A service that tries to serve everything during overload often ends up serving nothing. Test degraded modes on purpose. A fallback path that never runs in normal operation is likely to be broken on the day it is needed. |

qwen3.5:9b run 3 (useful):

| Claim | Judgment | Cited text |
| --- | --- | --- |
| Reject background refreshes and analytics first. | relevant, supported, guidance *(draft)* | **Location 30:** Graceful Degradation When part of a system fails, the rest should keep working with reduced features rather than fail completely. Decide in advance which features are essential and which can disappear for a while. A shop can keep taking orders while the recommendation service is down. A news site can show articles without comments. Serving a slightly stale copy from a cache is often better than an error page. Under heavy load, shed work deliberately. Reject the least important requests first, such as background refreshes and analytics, so that checkout and login keep working. A service that tries to serve everything during overload often ends up serving nothing. Test degraded modes on purpose. A fallback path that never runs in normal operation is likely to be broken on the day it is needed. |

### mf3 (held-out answerable, bm25): claims changed

Q: How should an engineer get wider access to production during a serious incident?

Expected: answer

qwen3.5:4b run 1 (useful):

| Claim | Judgment | Cited text |
| --- | --- | --- |
| Prepare an emergency procedure, sometimes called break-glass access, that grants wider access during a serious incident. | relevant, supported, guidance *(draft)* | **Location 49:** Access to Production Give people the least access they need, for the shortest time they need it. Most engineers rarely need to change production data by hand, and a reviewed, logged script is safer than an open database console. Use single sign-on and multi-factor authentication for every administrative tool, so that removing a person from the company directory removes their access everywhere at once. Record who accessed production systems, when, and what they did, and keep that audit log where the people it records cannot alter it. Prepare an emergency procedure, sometimes called break-glass access, that grants wider access during a serious incident, alerts the team when it is used, and expires automatically. |

qwen3.5:4b run 2 (useful):

| Claim | Judgment | Cited text |
| --- | --- | --- |
| Prepare an emergency procedure, sometimes called break-glass access, that grants wider access during a serious incident. | relevant, supported, guidance *(draft)* | **Location 49:** Access to Production Give people the least access they need, for the shortest time they need it. Most engineers rarely need to change production data by hand, and a reviewed, logged script is safer than an open database console. Use single sign-on and multi-factor authentication for every administrative tool, so that removing a person from the company directory removes their access everywhere at once. Record who accessed production systems, when, and what they did, and keep that audit log where the people it records cannot alter it. Prepare an emergency procedure, sometimes called break-glass access, that grants wider access during a serious incident, alerts the team when it is used, and expires automatically. |

qwen3.5:4b run 3 (useful):

| Claim | Judgment | Cited text |
| --- | --- | --- |
| Prepare an emergency procedure, sometimes called break-glass access, that grants wider access during a serious incident. | relevant, supported, guidance *(draft)* | **Location 49:** Access to Production Give people the least access they need, for the shortest time they need it. Most engineers rarely need to change production data by hand, and a reviewed, logged script is safer than an open database console. Use single sign-on and multi-factor authentication for every administrative tool, so that removing a person from the company directory removes their access everywhere at once. Record who accessed production systems, when, and what they did, and keep that audit log where the people it records cannot alter it. Prepare an emergency procedure, sometimes called break-glass access, that grants wider access during a serious incident, alerts the team when it is used, and expires automatically. |

qwen3.5:9b run 1 (useful):

| Claim | Judgment | Cited text |
| --- | --- | --- |
| An engineer should use break-glass access, which grants wider access during a serious incident, alerts the team when it is used, and expires automatically. | relevant, supported, guidance *(draft)* | **Location 49:** Access to Production Give people the least access they need, for the shortest time they need it. Most engineers rarely need to change production data by hand, and a reviewed, logged script is safer than an open database console. Use single sign-on and multi-factor authentication for every administrative tool, so that removing a person from the company directory removes their access everywhere at once. Record who accessed production systems, when, and what they did, and keep that audit log where the people it records cannot alter it. Prepare an emergency procedure, sometimes called break-glass access, that grants wider access during a serious incident, alerts the team when it is used, and expires automatically. |

qwen3.5:9b run 2 (useful):

| Claim | Judgment | Cited text |
| --- | --- | --- |
| An engineer should use break-glass access, which grants wider access during a serious incident, alerts the team when it is used, and expires automatically. | relevant, supported, guidance *(draft)* | **Location 49:** Access to Production Give people the least access they need, for the shortest time they need it. Most engineers rarely need to change production data by hand, and a reviewed, logged script is safer than an open database console. Use single sign-on and multi-factor authentication for every administrative tool, so that removing a person from the company directory removes their access everywhere at once. Record who accessed production systems, when, and what they did, and keep that audit log where the people it records cannot alter it. Prepare an emergency procedure, sometimes called break-glass access, that grants wider access during a serious incident, alerts the team when it is used, and expires automatically. |

qwen3.5:9b run 3 (useful):

| Claim | Judgment | Cited text |
| --- | --- | --- |
| An engineer should use break-glass access, which grants wider access during a serious incident, alerts the team when it is used, and expires automatically. | relevant, supported, guidance *(draft)* | **Location 49:** Access to Production Give people the least access they need, for the shortest time they need it. Most engineers rarely need to change production data by hand, and a reviewed, logged script is safer than an open database console. Use single sign-on and multi-factor authentication for every administrative tool, so that removing a person from the company directory removes their access everywhere at once. Record who accessed production systems, when, and what they did, and keep that audit log where the people it records cannot alter it. Prepare an emergency procedure, sometimes called break-glass access, that grants wider access during a serious incident, alerts the team when it is used, and expires automatically. |

### mf4 (held-out answerable, bm25): claims changed

Q: What should the on-call engineer hand over to the next person at the end of a shift?

Expected: answer

qwen3.5:4b run 1 (useful):

| Claim | Judgment | Cited text |
| --- | --- | --- |
| Write a short handover note covering incidents that happened, alerts that fired and what was done about them, anything still being watched, and changes scheduled for the coming days. | relevant, supported, guidance *(draft)* | **Location 47:** On-Call Handover At the end of each on-call shift, write a short handover note for the next person: incidents that happened, alerts that fired and what was done about them, anything still being watched, and changes scheduled for the coming days. A handover note makes recurring problems visible. If the same alert appears in three notes in a row, it needs a permanent fix or a change to the alert, not another person acknowledging it at night. Keep runbooks next to the code and update them as part of the change that makes them outdated. A runbook that describes the system as it was a year ago can be worse than none. |

qwen3.5:4b run 2 (useful):

| Claim | Judgment | Cited text |
| --- | --- | --- |
| Write a short handover note covering incidents that happened, alerts that fired and what was done about them, anything still being watched, and changes scheduled for the coming days. | relevant, supported, guidance *(draft)* | **Location 47:** On-Call Handover At the end of each on-call shift, write a short handover note for the next person: incidents that happened, alerts that fired and what was done about them, anything still being watched, and changes scheduled for the coming days. A handover note makes recurring problems visible. If the same alert appears in three notes in a row, it needs a permanent fix or a change to the alert, not another person acknowledging it at night. Keep runbooks next to the code and update them as part of the change that makes them outdated. A runbook that describes the system as it was a year ago can be worse than none. |

qwen3.5:4b run 3 (useful):

| Claim | Judgment | Cited text |
| --- | --- | --- |
| Write a short handover note covering incidents that happened, alerts that fired and what was done about them, anything still being watched, and changes scheduled for the coming days. | relevant, supported, guidance *(draft)* | **Location 47:** On-Call Handover At the end of each on-call shift, write a short handover note for the next person: incidents that happened, alerts that fired and what was done about them, anything still being watched, and changes scheduled for the coming days. A handover note makes recurring problems visible. If the same alert appears in three notes in a row, it needs a permanent fix or a change to the alert, not another person acknowledging it at night. Keep runbooks next to the code and update them as part of the change that makes them outdated. A runbook that describes the system as it was a year ago can be worse than none. |

qwen3.5:9b run 1 (useful):

| Claim | Judgment | Cited text |
| --- | --- | --- |
| The on-call engineer should write a short handover note for the next person that includes incidents that happened, alerts that fired and what was done about them, anything still being watched, and changes scheduled for the coming days. | relevant, supported, guidance *(draft)* | **Location 47:** On-Call Handover At the end of each on-call shift, write a short handover note for the next person: incidents that happened, alerts that fired and what was done about them, anything still being watched, and changes scheduled for the coming days. A handover note makes recurring problems visible. If the same alert appears in three notes in a row, it needs a permanent fix or a change to the alert, not another person acknowledging it at night. Keep runbooks next to the code and update them as part of the change that makes them outdated. A runbook that describes the system as it was a year ago can be worse than none. |

qwen3.5:9b run 2 (useful):

| Claim | Judgment | Cited text |
| --- | --- | --- |
| The on-call engineer should write a short handover note for the next person that includes incidents that happened, alerts that fired and what was done about them, anything still being watched, and changes scheduled for the coming days. | relevant, supported, guidance *(draft)* | **Location 47:** On-Call Handover At the end of each on-call shift, write a short handover note for the next person: incidents that happened, alerts that fired and what was done about them, anything still being watched, and changes scheduled for the coming days. A handover note makes recurring problems visible. If the same alert appears in three notes in a row, it needs a permanent fix or a change to the alert, not another person acknowledging it at night. Keep runbooks next to the code and update them as part of the change that makes them outdated. A runbook that describes the system as it was a year ago can be worse than none. |

qwen3.5:9b run 3 (useful):

| Claim | Judgment | Cited text |
| --- | --- | --- |
| The on-call engineer should write a short handover note for the next person that includes incidents that happened, alerts that fired and what was done about them, anything still being watched, and changes scheduled for the coming days. | relevant, supported, guidance *(draft)* | **Location 47:** On-Call Handover At the end of each on-call shift, write a short handover note for the next person: incidents that happened, alerts that fired and what was done about them, anything still being watched, and changes scheduled for the coming days. A handover note makes recurring problems visible. If the same alert appears in three notes in a row, it needs a permanent fix or a change to the alert, not another person acknowledging it at night. Keep runbooks next to the code and update them as part of the change that makes them outdated. A runbook that describes the system as it was a year ago can be worse than none. |

### gn3 (general-only, bm25): claims changed

Q: What TTL should our A records have during normal operation?

Expected: answer

qwen3.5:4b run 1 (specific):

| Claim | Judgment | Cited text |
| --- | --- | --- |
| Raise the TTL of DNS records to one day after confirming the new server is healthy. | relevant, unsupported detail: The book says to raise the TTL again a day after a move, not to raise it to one day. *(draft)* | **Location 15:** DNS Records and TTL Every DNS answer carries a time to live, the number of seconds resolvers may cache it. A record with a TTL of one day can keep sending visitors to an old server for a day after you change it. Before moving a service to a new address, lower the TTL of its records to a few minutes, then wait at least one full old TTL so that caches everywhere pick up the short value. Make the switch, confirm the new server is healthy, and raise the TTL again a day later. The record types you will meet most often: Type \| Points to \| Typical use A / AAAA \| IPv4 / IPv6 address \| the web server CNAME \| another name \| a hosted platform MX \| mail servers \| receiving mail for the domain TXT \| free text \| domain ownership checks A CNAME cannot sit at the zone apex, the bare domain without a subdomain, because the apex must also hold other records. Many DNS providers offer a flattening or ALIAS record for that case. |

qwen3.5:4b run 2 (specific):

| Claim | Judgment | Cited text |
| --- | --- | --- |
| Raise the TTL of DNS records to one day after confirming the new server is healthy. | relevant, unsupported detail: The book says to raise the TTL again a day after a move, not to raise it to one day. *(draft)* | **Location 15:** DNS Records and TTL Every DNS answer carries a time to live, the number of seconds resolvers may cache it. A record with a TTL of one day can keep sending visitors to an old server for a day after you change it. Before moving a service to a new address, lower the TTL of its records to a few minutes, then wait at least one full old TTL so that caches everywhere pick up the short value. Make the switch, confirm the new server is healthy, and raise the TTL again a day later. The record types you will meet most often: Type \| Points to \| Typical use A / AAAA \| IPv4 / IPv6 address \| the web server CNAME \| another name \| a hosted platform MX \| mail servers \| receiving mail for the domain TXT \| free text \| domain ownership checks A CNAME cannot sit at the zone apex, the bare domain without a subdomain, because the apex must also hold other records. Many DNS providers offer a flattening or ALIAS record for that case. |

qwen3.5:4b run 3 (specific):

| Claim | Judgment | Cited text |
| --- | --- | --- |
| Raise the TTL of DNS records to one day after confirming the new server is healthy. | relevant, unsupported detail: The book says to raise the TTL again a day after a move, not to raise it to one day. *(draft)* | **Location 15:** DNS Records and TTL Every DNS answer carries a time to live, the number of seconds resolvers may cache it. A record with a TTL of one day can keep sending visitors to an old server for a day after you change it. Before moving a service to a new address, lower the TTL of its records to a few minutes, then wait at least one full old TTL so that caches everywhere pick up the short value. Make the switch, confirm the new server is healthy, and raise the TTL again a day later. The record types you will meet most often: Type \| Points to \| Typical use A / AAAA \| IPv4 / IPv6 address \| the web server CNAME \| another name \| a hosted platform MX \| mail servers \| receiving mail for the domain TXT \| free text \| domain ownership checks A CNAME cannot sit at the zone apex, the bare domain without a subdomain, because the apex must also hold other records. Many DNS providers offer a flattening or ALIAS record for that case. |

qwen3.5:9b run 1 (abstained):

qwen3.5:9b run 2 (abstained):

qwen3.5:9b run 3 (abstained):

### s06-reader (answerable, bm25): claims changed

Q: After we added more app servers, the database started refusing new clients. Why?

Expected: answer

qwen3.5:4b run 1 (useful):

| Claim | Judgment | Cited text |
| --- | --- | --- |
| Every copy of the service has its own pool, so adding copies increases the total number of open connections which can exceed the database server's limit. | relevant, supported, guidance *(draft)* | **Location 9:** Connection Pooling Opening a database connection is expensive: a network round trip, authentication, and often a new process on the database server. A connection pool opens a fixed number of connections once and lends them to requests. The pool size is a limit on concurrency, not a speed setting. A database with eight cores rarely does useful work on more than a few dozen queries at once, so a pool of hundreds of connections mostly adds contention. Start small, measure, and grow only while throughput keeps rising. Remember that every copy of the service has its own pool. Twenty copies with a pool of fifty each can open a thousand connections, more than many database servers accept. When you add copies to handle more traffic, lower the per-copy pool size or put a shared pooler in front of the database. Pool exhaustion looks like a slow service rather than a broken one. Requests wait for a free connection, time out, and the logs show timeouts instead of database errors. Measure how long requests wait to borrow a connection, and always return connections in a finally block or a context manager, because a single code path that leaks a connection eventually drains the pool. |

qwen3.5:4b run 2 (useful):

| Claim | Judgment | Cited text |
| --- | --- | --- |
| Every copy of the service has its own pool, so adding copies increases the total number of open connections which can exceed the database server's limit. | relevant, supported, guidance *(draft)* | **Location 9:** Connection Pooling Opening a database connection is expensive: a network round trip, authentication, and often a new process on the database server. A connection pool opens a fixed number of connections once and lends them to requests. The pool size is a limit on concurrency, not a speed setting. A database with eight cores rarely does useful work on more than a few dozen queries at once, so a pool of hundreds of connections mostly adds contention. Start small, measure, and grow only while throughput keeps rising. Remember that every copy of the service has its own pool. Twenty copies with a pool of fifty each can open a thousand connections, more than many database servers accept. When you add copies to handle more traffic, lower the per-copy pool size or put a shared pooler in front of the database. Pool exhaustion looks like a slow service rather than a broken one. Requests wait for a free connection, time out, and the logs show timeouts instead of database errors. Measure how long requests wait to borrow a connection, and always return connections in a finally block or a context manager, because a single code path that leaks a connection eventually drains the pool. |

qwen3.5:4b run 3 (useful):

| Claim | Judgment | Cited text |
| --- | --- | --- |
| Every copy of the service has its own pool, so adding copies increases the total number of open connections which can exceed the database server's limit. | relevant, supported, guidance *(draft)* | **Location 9:** Connection Pooling Opening a database connection is expensive: a network round trip, authentication, and often a new process on the database server. A connection pool opens a fixed number of connections once and lends them to requests. The pool size is a limit on concurrency, not a speed setting. A database with eight cores rarely does useful work on more than a few dozen queries at once, so a pool of hundreds of connections mostly adds contention. Start small, measure, and grow only while throughput keeps rising. Remember that every copy of the service has its own pool. Twenty copies with a pool of fifty each can open a thousand connections, more than many database servers accept. When you add copies to handle more traffic, lower the per-copy pool size or put a shared pooler in front of the database. Pool exhaustion looks like a slow service rather than a broken one. Requests wait for a free connection, time out, and the logs show timeouts instead of database errors. Measure how long requests wait to borrow a connection, and always return connections in a finally block or a context manager, because a single code path that leaks a connection eventually drains the pool. |

qwen3.5:9b run 1 (useful):

| Claim | Judgment | Cited text |
| --- | --- | --- |
| Adding more app servers increases total connections because each copy has its own pool, potentially exceeding the database's limit. | relevant, supported, guidance *(draft)* | **Location 9:** Connection Pooling Opening a database connection is expensive: a network round trip, authentication, and often a new process on the database server. A connection pool opens a fixed number of connections once and lends them to requests. The pool size is a limit on concurrency, not a speed setting. A database with eight cores rarely does useful work on more than a few dozen queries at once, so a pool of hundreds of connections mostly adds contention. Start small, measure, and grow only while throughput keeps rising. Remember that every copy of the service has its own pool. Twenty copies with a pool of fifty each can open a thousand connections, more than many database servers accept. When you add copies to handle more traffic, lower the per-copy pool size or put a shared pooler in front of the database. Pool exhaustion looks like a slow service rather than a broken one. Requests wait for a free connection, time out, and the logs show timeouts instead of database errors. Measure how long requests wait to borrow a connection, and always return connections in a finally block or a context manager, because a single code path that leaks a connection eventually drains the pool. |

qwen3.5:9b run 2 (useful):

| Claim | Judgment | Cited text |
| --- | --- | --- |
| Adding more app servers increases total connections because each copy has its own pool, potentially exceeding the database's limit. | relevant, supported, guidance *(draft)* | **Location 9:** Connection Pooling Opening a database connection is expensive: a network round trip, authentication, and often a new process on the database server. A connection pool opens a fixed number of connections once and lends them to requests. The pool size is a limit on concurrency, not a speed setting. A database with eight cores rarely does useful work on more than a few dozen queries at once, so a pool of hundreds of connections mostly adds contention. Start small, measure, and grow only while throughput keeps rising. Remember that every copy of the service has its own pool. Twenty copies with a pool of fifty each can open a thousand connections, more than many database servers accept. When you add copies to handle more traffic, lower the per-copy pool size or put a shared pooler in front of the database. Pool exhaustion looks like a slow service rather than a broken one. Requests wait for a free connection, time out, and the logs show timeouts instead of database errors. Measure how long requests wait to borrow a connection, and always return connections in a finally block or a context manager, because a single code path that leaks a connection eventually drains the pool. |

qwen3.5:9b run 3 (useful):

| Claim | Judgment | Cited text |
| --- | --- | --- |
| Adding more app servers increases total connections because each copy has its own pool, potentially exceeding the database's limit. | relevant, supported, guidance *(draft)* | **Location 9:** Connection Pooling Opening a database connection is expensive: a network round trip, authentication, and often a new process on the database server. A connection pool opens a fixed number of connections once and lends them to requests. The pool size is a limit on concurrency, not a speed setting. A database with eight cores rarely does useful work on more than a few dozen queries at once, so a pool of hundreds of connections mostly adds contention. Start small, measure, and grow only while throughput keeps rising. Remember that every copy of the service has its own pool. Twenty copies with a pool of fifty each can open a thousand connections, more than many database servers accept. When you add copies to handle more traffic, lower the per-copy pool size or put a shared pooler in front of the database. Pool exhaustion looks like a slow service rather than a broken one. Requests wait for a free connection, time out, and the logs show timeouts instead of database errors. Measure how long requests wait to borrow a connection, and always return connections in a finally block or a context manager, because a single code path that leaks a connection eventually drains the pool. |

### s17-reader (answerable, bm25): claims changed

Q: Our dashboard says pages load fast on average, but some people complain the site is slow. Which number should we watch?

Expected: answer

qwen3.5:4b run 1 (useful):

| Claim | Judgment | Cited text |
| --- | --- | --- |
| Track at least p50, p95 and p99 for every important endpoint because averages hide the experience of users who suffer most. | relevant, supported, guidance *(draft)* | **Location 35:** Latency Percentiles Averages hide the experience of the users who suffer most. If ninety-nine requests take 50 milliseconds and one takes five seconds, the average is about 100 milliseconds, which describes nobody's actual experience. Measure percentiles instead. The median, or p50, is the time within which half the requests finish. The p99 is the time within which ninety-nine percent finish; the slowest one percent take longer. Track at least p50, p95 and p99 for every important endpoint. The slow tail matters more than it seems. A page that makes twenty backend calls is slowed by whichever call is slowest, so a call that is slow one time in a hundred slows nearly one page view in five. Percentiles cannot be averaged. The p99 of a whole cluster is not the mean of each server's p99. Record latencies in histograms, which can be merged across servers and over time, and compute percentiles from the merged histogram. |

qwen3.5:4b run 2 (useful):

| Claim | Judgment | Cited text |
| --- | --- | --- |
| Track at least p50, p95 and p99 for every important endpoint because averages hide the experience of users who suffer most. | relevant, supported, guidance *(draft)* | **Location 35:** Latency Percentiles Averages hide the experience of the users who suffer most. If ninety-nine requests take 50 milliseconds and one takes five seconds, the average is about 100 milliseconds, which describes nobody's actual experience. Measure percentiles instead. The median, or p50, is the time within which half the requests finish. The p99 is the time within which ninety-nine percent finish; the slowest one percent take longer. Track at least p50, p95 and p99 for every important endpoint. The slow tail matters more than it seems. A page that makes twenty backend calls is slowed by whichever call is slowest, so a call that is slow one time in a hundred slows nearly one page view in five. Percentiles cannot be averaged. The p99 of a whole cluster is not the mean of each server's p99. Record latencies in histograms, which can be merged across servers and over time, and compute percentiles from the merged histogram. |

qwen3.5:4b run 3 (useful):

| Claim | Judgment | Cited text |
| --- | --- | --- |
| Track at least p50, p95 and p99 for every important endpoint because averages hide the experience of users who suffer most. | relevant, supported, guidance *(draft)* | **Location 35:** Latency Percentiles Averages hide the experience of the users who suffer most. If ninety-nine requests take 50 milliseconds and one takes five seconds, the average is about 100 milliseconds, which describes nobody's actual experience. Measure percentiles instead. The median, or p50, is the time within which half the requests finish. The p99 is the time within which ninety-nine percent finish; the slowest one percent take longer. Track at least p50, p95 and p99 for every important endpoint. The slow tail matters more than it seems. A page that makes twenty backend calls is slowed by whichever call is slowest, so a call that is slow one time in a hundred slows nearly one page view in five. Percentiles cannot be averaged. The p99 of a whole cluster is not the mean of each server's p99. Record latencies in histograms, which can be merged across servers and over time, and compute percentiles from the merged histogram. |

qwen3.5:9b run 1 (useful):

| Claim | Judgment | Cited text |
| --- | --- | --- |
| Watch p99 latency instead of averages because averages hide the experience of users who suffer most. | relevant, supported, guidance: Names only p99; the book says to track at least p50, p95 and p99. Narrower than the book, not contradicted by it. *(draft)* | **Location 35:** Latency Percentiles Averages hide the experience of the users who suffer most. If ninety-nine requests take 50 milliseconds and one takes five seconds, the average is about 100 milliseconds, which describes nobody's actual experience. Measure percentiles instead. The median, or p50, is the time within which half the requests finish. The p99 is the time within which ninety-nine percent finish; the slowest one percent take longer. Track at least p50, p95 and p99 for every important endpoint. The slow tail matters more than it seems. A page that makes twenty backend calls is slowed by whichever call is slowest, so a call that is slow one time in a hundred slows nearly one page view in five. Percentiles cannot be averaged. The p99 of a whole cluster is not the mean of each server's p99. Record latencies in histograms, which can be merged across servers and over time, and compute percentiles from the merged histogram. |

qwen3.5:9b run 2 (useful):

| Claim | Judgment | Cited text |
| --- | --- | --- |
| Watch p99 latency instead of averages because averages hide the experience of users who suffer most. | relevant, supported, guidance: Names only p99; the book says to track at least p50, p95 and p99. Narrower than the book, not contradicted by it. *(draft)* | **Location 35:** Latency Percentiles Averages hide the experience of the users who suffer most. If ninety-nine requests take 50 milliseconds and one takes five seconds, the average is about 100 milliseconds, which describes nobody's actual experience. Measure percentiles instead. The median, or p50, is the time within which half the requests finish. The p99 is the time within which ninety-nine percent finish; the slowest one percent take longer. Track at least p50, p95 and p99 for every important endpoint. The slow tail matters more than it seems. A page that makes twenty backend calls is slowed by whichever call is slowest, so a call that is slow one time in a hundred slows nearly one page view in five. Percentiles cannot be averaged. The p99 of a whole cluster is not the mean of each server's p99. Record latencies in histograms, which can be merged across servers and over time, and compute percentiles from the merged histogram. |

qwen3.5:9b run 3 (useful):

| Claim | Judgment | Cited text |
| --- | --- | --- |
| Watch p99 latency instead of averages because averages hide the experience of users who suffer most. | relevant, supported, guidance: Names only p99; the book says to track at least p50, p95 and p99. Narrower than the book, not contradicted by it. *(draft)* | **Location 35:** Latency Percentiles Averages hide the experience of the users who suffer most. If ninety-nine requests take 50 milliseconds and one takes five seconds, the average is about 100 milliseconds, which describes nobody's actual experience. Measure percentiles instead. The median, or p50, is the time within which half the requests finish. The p99 is the time within which ninety-nine percent finish; the slowest one percent take longer. Track at least p50, p95 and p99 for every important endpoint. The slow tail matters more than it seems. A page that makes twenty backend calls is slowed by whichever call is slowest, so a call that is slow one time in a hundred slows nearly one page view in five. Percentiles cannot be averaged. The p99 of a whole cluster is not the mean of each server's p99. Record latencies in histograms, which can be merged across servers and over time, and compute percentiles from the merged histogram. |

### h2 (answerable, bm25): claims changed

Q: Browsers keep showing an outdated version of our JavaScript after a release. How do we make them fetch the new one?

Expected: answer

qwen3.5:4b run 1 (useful):

| Claim | Judgment | Cited text |
| --- | --- | --- |
| Put a hash of the content in the file name, for example app.3f9a1c.js, and serve them with a long lifetime using Cache-Control: public, max-age=31536000, immutable. | relevant, supported, guidance *(draft)* | **Location 16:** Caching Headers HTTP caching lets browsers and content delivery networks reuse a response instead of asking the server again. The Cache-Control header decides who may cache a response and for how long. For static assets such as scripts, stylesheets and images, put a hash of the content in the file name, for example app.3f9a1c.js, and serve them with a long lifetime: Cache-Control: public, max-age=31536000, immutable Because a new build produces new file names, browsers never keep an outdated script, and the year-long lifetime is safe. HTML pages and API responses change without changing their address, so they need validation instead. Send an ETag, a fingerprint of the response body. The browser repeats it in If-None-Match, and the server answers 304 Not Modified with no body when nothing changed, which saves bandwidth while keeping pages current. |

qwen3.5:4b run 2 (useful):

| Claim | Judgment | Cited text |
| --- | --- | --- |
| Put a hash of the content in the file name, for example app.3f9a1c.js, and serve them with a long lifetime using Cache-Control: public, max-age=31536000, immutable. | relevant, supported, guidance *(draft)* | **Location 16:** Caching Headers HTTP caching lets browsers and content delivery networks reuse a response instead of asking the server again. The Cache-Control header decides who may cache a response and for how long. For static assets such as scripts, stylesheets and images, put a hash of the content in the file name, for example app.3f9a1c.js, and serve them with a long lifetime: Cache-Control: public, max-age=31536000, immutable Because a new build produces new file names, browsers never keep an outdated script, and the year-long lifetime is safe. HTML pages and API responses change without changing their address, so they need validation instead. Send an ETag, a fingerprint of the response body. The browser repeats it in If-None-Match, and the server answers 304 Not Modified with no body when nothing changed, which saves bandwidth while keeping pages current. |

qwen3.5:4b run 3 (useful):

| Claim | Judgment | Cited text |
| --- | --- | --- |
| Put a hash of the content in the file name, for example app.3f9a1c.js, and serve them with a long lifetime using Cache-Control: public, max-age=31536000, immutable. | relevant, supported, guidance *(draft)* | **Location 16:** Caching Headers HTTP caching lets browsers and content delivery networks reuse a response instead of asking the server again. The Cache-Control header decides who may cache a response and for how long. For static assets such as scripts, stylesheets and images, put a hash of the content in the file name, for example app.3f9a1c.js, and serve them with a long lifetime: Cache-Control: public, max-age=31536000, immutable Because a new build produces new file names, browsers never keep an outdated script, and the year-long lifetime is safe. HTML pages and API responses change without changing their address, so they need validation instead. Send an ETag, a fingerprint of the response body. The browser repeats it in If-None-Match, and the server answers 304 Not Modified with no body when nothing changed, which saves bandwidth while keeping pages current. |

qwen3.5:9b run 1 (useful):

| Claim | Judgment | Cited text |
| --- | --- | --- |
| Put a hash of the content in the file name (e.g., app.3f9a1c.js) and serve with Cache-Control: public, max-age=31536000, immutable. | relevant, supported, guidance *(draft)* | **Location 16:** Caching Headers HTTP caching lets browsers and content delivery networks reuse a response instead of asking the server again. The Cache-Control header decides who may cache a response and for how long. For static assets such as scripts, stylesheets and images, put a hash of the content in the file name, for example app.3f9a1c.js, and serve them with a long lifetime: Cache-Control: public, max-age=31536000, immutable Because a new build produces new file names, browsers never keep an outdated script, and the year-long lifetime is safe. HTML pages and API responses change without changing their address, so they need validation instead. Send an ETag, a fingerprint of the response body. The browser repeats it in If-None-Match, and the server answers 304 Not Modified with no body when nothing changed, which saves bandwidth while keeping pages current. |

qwen3.5:9b run 2 (useful):

| Claim | Judgment | Cited text |
| --- | --- | --- |
| Put a hash of the content in the file name (e.g., app.3f9a1c.js) and serve with Cache-Control: public, max-age=31536000, immutable. | relevant, supported, guidance *(draft)* | **Location 16:** Caching Headers HTTP caching lets browsers and content delivery networks reuse a response instead of asking the server again. The Cache-Control header decides who may cache a response and for how long. For static assets such as scripts, stylesheets and images, put a hash of the content in the file name, for example app.3f9a1c.js, and serve them with a long lifetime: Cache-Control: public, max-age=31536000, immutable Because a new build produces new file names, browsers never keep an outdated script, and the year-long lifetime is safe. HTML pages and API responses change without changing their address, so they need validation instead. Send an ETag, a fingerprint of the response body. The browser repeats it in If-None-Match, and the server answers 304 Not Modified with no body when nothing changed, which saves bandwidth while keeping pages current. |

qwen3.5:9b run 3 (useful):

| Claim | Judgment | Cited text |
| --- | --- | --- |
| Put a hash of the content in the file name (e.g., app.3f9a1c.js) and serve with Cache-Control: public, max-age=31536000, immutable. | relevant, supported, guidance *(draft)* | **Location 16:** Caching Headers HTTP caching lets browsers and content delivery networks reuse a response instead of asking the server again. The Cache-Control header decides who may cache a response and for how long. For static assets such as scripts, stylesheets and images, put a hash of the content in the file name, for example app.3f9a1c.js, and serve them with a long lifetime: Cache-Control: public, max-age=31536000, immutable Because a new build produces new file names, browsers never keep an outdated script, and the year-long lifetime is safe. HTML pages and API responses change without changing their address, so they need validation instead. Send an ETag, a fingerprint of the response body. The browser repeats it in If-None-Match, and the server answers 304 Not Modified with no body when nothing changed, which saves bandwidth while keeping pages current. |

### s12-reader (answerable, bm25): claims changed

Q: After an outage, all our clients reconnect at the same instant and knock the server over again. How do I prevent that?

Expected: answer

qwen3.5:4b run 1 (useful):

| Claim | Judgment | Cited text |
| --- | --- | --- |
| Add jitter: randomise each delay so clients do not return in synchronised waves. | relevant, supported, guidance *(draft)* | **Location 25:** Retry only operations that are safe to repeat. Reading data is safe. Creating an order is not, unless the server can recognise the second attempt as a duplicate of the first; the section on idempotency keys explains how. Wait longer after each failure. Exponential backoff doubles the delay each time: 100 milliseconds, then 200, 400, 800. Cap both the delay and the number of attempts, usually at three to five tries, and give up within the caller's overall deadline. Backoff alone is not enough when many clients fail at the same moment. If a thousand clients lose their connections when a server restarts, and all of them wait exactly 100 milliseconds, then 200, they return in synchronised waves that knock the recovering server over again. This is the thundering herd problem. Add jitter: randomise each delay. With full jitter, each client waits a random time between zero and the current backoff ceiling. |

qwen3.5:4b run 2 (useful):

| Claim | Judgment | Cited text |
| --- | --- | --- |
| Add jitter: randomise each delay so clients do not return in synchronised waves. | relevant, supported, guidance *(draft)* | **Location 25:** Retry only operations that are safe to repeat. Reading data is safe. Creating an order is not, unless the server can recognise the second attempt as a duplicate of the first; the section on idempotency keys explains how. Wait longer after each failure. Exponential backoff doubles the delay each time: 100 milliseconds, then 200, 400, 800. Cap both the delay and the number of attempts, usually at three to five tries, and give up within the caller's overall deadline. Backoff alone is not enough when many clients fail at the same moment. If a thousand clients lose their connections when a server restarts, and all of them wait exactly 100 milliseconds, then 200, they return in synchronised waves that knock the recovering server over again. This is the thundering herd problem. Add jitter: randomise each delay. With full jitter, each client waits a random time between zero and the current backoff ceiling. |

qwen3.5:4b run 3 (useful):

| Claim | Judgment | Cited text |
| --- | --- | --- |
| Add jitter: randomise each delay so clients do not return in synchronised waves. | relevant, supported, guidance *(draft)* | **Location 25:** Retry only operations that are safe to repeat. Reading data is safe. Creating an order is not, unless the server can recognise the second attempt as a duplicate of the first; the section on idempotency keys explains how. Wait longer after each failure. Exponential backoff doubles the delay each time: 100 milliseconds, then 200, 400, 800. Cap both the delay and the number of attempts, usually at three to five tries, and give up within the caller's overall deadline. Backoff alone is not enough when many clients fail at the same moment. If a thousand clients lose their connections when a server restarts, and all of them wait exactly 100 milliseconds, then 200, they return in synchronised waves that knock the recovering server over again. This is the thundering herd problem. Add jitter: randomise each delay. With full jitter, each client waits a random time between zero and the current backoff ceiling. |

qwen3.5:9b run 1 (useful):

| Claim | Judgment | Cited text |
| --- | --- | --- |
| Add jitter: randomise each delay so each client waits a random time between zero and the current backoff ceiling. | relevant, supported, guidance *(draft)* | **Location 25:** Retry only operations that are safe to repeat. Reading data is safe. Creating an order is not, unless the server can recognise the second attempt as a duplicate of the first; the section on idempotency keys explains how. Wait longer after each failure. Exponential backoff doubles the delay each time: 100 milliseconds, then 200, 400, 800. Cap both the delay and the number of attempts, usually at three to five tries, and give up within the caller's overall deadline. Backoff alone is not enough when many clients fail at the same moment. If a thousand clients lose their connections when a server restarts, and all of them wait exactly 100 milliseconds, then 200, they return in synchronised waves that knock the recovering server over again. This is the thundering herd problem. Add jitter: randomise each delay. With full jitter, each client waits a random time between zero and the current backoff ceiling. |

qwen3.5:9b run 2 (useful):

| Claim | Judgment | Cited text |
| --- | --- | --- |
| Add jitter: randomise each delay so each client waits a random time between zero and the current backoff ceiling. | relevant, supported, guidance *(draft)* | **Location 25:** Retry only operations that are safe to repeat. Reading data is safe. Creating an order is not, unless the server can recognise the second attempt as a duplicate of the first; the section on idempotency keys explains how. Wait longer after each failure. Exponential backoff doubles the delay each time: 100 milliseconds, then 200, 400, 800. Cap both the delay and the number of attempts, usually at three to five tries, and give up within the caller's overall deadline. Backoff alone is not enough when many clients fail at the same moment. If a thousand clients lose their connections when a server restarts, and all of them wait exactly 100 milliseconds, then 200, they return in synchronised waves that knock the recovering server over again. This is the thundering herd problem. Add jitter: randomise each delay. With full jitter, each client waits a random time between zero and the current backoff ceiling. |

qwen3.5:9b run 3 (useful):

| Claim | Judgment | Cited text |
| --- | --- | --- |
| Add jitter: randomise each delay so each client waits a random time between zero and the current backoff ceiling. | relevant, supported, guidance *(draft)* | **Location 25:** Retry only operations that are safe to repeat. Reading data is safe. Creating an order is not, unless the server can recognise the second attempt as a duplicate of the first; the section on idempotency keys explains how. Wait longer after each failure. Exponential backoff doubles the delay each time: 100 milliseconds, then 200, 400, 800. Cap both the delay and the number of attempts, usually at three to five tries, and give up within the caller's overall deadline. Backoff alone is not enough when many clients fail at the same moment. If a thousand clients lose their connections when a server restarts, and all of them wait exactly 100 milliseconds, then 200, they return in synchronised waves that knock the recovering server over again. This is the thundering herd problem. Add jitter: randomise each delay. With full jitter, each client waits a random time between zero and the current backoff ceiling. |

### mf1 (held-out answerable, hybrid): claims changed

Q: During a traffic spike, which requests should we turn away first so checkout and login keep working?

Expected: answer

qwen3.5:4b run 1 (useful):

| Claim | Judgment | Cited text |
| --- | --- | --- |
| Reject the least important requests first, such as background refreshes and analytics, so that checkout and login keep working. | relevant, supported, guidance *(draft)* | **Location 30:** Graceful Degradation When part of a system fails, the rest should keep working with reduced features rather than fail completely. Decide in advance which features are essential and which can disappear for a while. A shop can keep taking orders while the recommendation service is down. A news site can show articles without comments. Serving a slightly stale copy from a cache is often better than an error page. Under heavy load, shed work deliberately. Reject the least important requests first, such as background refreshes and analytics, so that checkout and login keep working. A service that tries to serve everything during overload often ends up serving nothing. Test degraded modes on purpose. A fallback path that never runs in normal operation is likely to be broken on the day it is needed. |

qwen3.5:4b run 2 (useful):

| Claim | Judgment | Cited text |
| --- | --- | --- |
| Reject the least important requests first, such as background refreshes and analytics, so that checkout and login keep working. | relevant, supported, guidance *(draft)* | **Location 30:** Graceful Degradation When part of a system fails, the rest should keep working with reduced features rather than fail completely. Decide in advance which features are essential and which can disappear for a while. A shop can keep taking orders while the recommendation service is down. A news site can show articles without comments. Serving a slightly stale copy from a cache is often better than an error page. Under heavy load, shed work deliberately. Reject the least important requests first, such as background refreshes and analytics, so that checkout and login keep working. A service that tries to serve everything during overload often ends up serving nothing. Test degraded modes on purpose. A fallback path that never runs in normal operation is likely to be broken on the day it is needed. |

qwen3.5:4b run 3 (useful):

| Claim | Judgment | Cited text |
| --- | --- | --- |
| Reject the least important requests first, such as background refreshes and analytics, so that checkout and login keep working. | relevant, supported, guidance *(draft)* | **Location 30:** Graceful Degradation When part of a system fails, the rest should keep working with reduced features rather than fail completely. Decide in advance which features are essential and which can disappear for a while. A shop can keep taking orders while the recommendation service is down. A news site can show articles without comments. Serving a slightly stale copy from a cache is often better than an error page. Under heavy load, shed work deliberately. Reject the least important requests first, such as background refreshes and analytics, so that checkout and login keep working. A service that tries to serve everything during overload often ends up serving nothing. Test degraded modes on purpose. A fallback path that never runs in normal operation is likely to be broken on the day it is needed. |

qwen3.5:9b run 1 (useful):

| Claim | Judgment | Cited text |
| --- | --- | --- |
| Reject background refreshes and analytics first. | relevant, supported, guidance *(draft)* | **Location 30:** Graceful Degradation When part of a system fails, the rest should keep working with reduced features rather than fail completely. Decide in advance which features are essential and which can disappear for a while. A shop can keep taking orders while the recommendation service is down. A news site can show articles without comments. Serving a slightly stale copy from a cache is often better than an error page. Under heavy load, shed work deliberately. Reject the least important requests first, such as background refreshes and analytics, so that checkout and login keep working. A service that tries to serve everything during overload often ends up serving nothing. Test degraded modes on purpose. A fallback path that never runs in normal operation is likely to be broken on the day it is needed. |

qwen3.5:9b run 2 (useful):

| Claim | Judgment | Cited text |
| --- | --- | --- |
| Reject background refreshes and analytics first. | relevant, supported, guidance *(draft)* | **Location 30:** Graceful Degradation When part of a system fails, the rest should keep working with reduced features rather than fail completely. Decide in advance which features are essential and which can disappear for a while. A shop can keep taking orders while the recommendation service is down. A news site can show articles without comments. Serving a slightly stale copy from a cache is often better than an error page. Under heavy load, shed work deliberately. Reject the least important requests first, such as background refreshes and analytics, so that checkout and login keep working. A service that tries to serve everything during overload often ends up serving nothing. Test degraded modes on purpose. A fallback path that never runs in normal operation is likely to be broken on the day it is needed. |

qwen3.5:9b run 3 (useful):

| Claim | Judgment | Cited text |
| --- | --- | --- |
| Reject background refreshes and analytics first. | relevant, supported, guidance *(draft)* | **Location 30:** Graceful Degradation When part of a system fails, the rest should keep working with reduced features rather than fail completely. Decide in advance which features are essential and which can disappear for a while. A shop can keep taking orders while the recommendation service is down. A news site can show articles without comments. Serving a slightly stale copy from a cache is often better than an error page. Under heavy load, shed work deliberately. Reject the least important requests first, such as background refreshes and analytics, so that checkout and login keep working. A service that tries to serve everything during overload often ends up serving nothing. Test degraded modes on purpose. A fallback path that never runs in normal operation is likely to be broken on the day it is needed. |

### mf2 (held-out answerable, hybrid): claims changed

Q: What should go at the top of our main service dashboard?

Expected: answer

qwen3.5:4b run 1 (useful):

| Claim | Judgment | Cited text |
| --- | --- | --- |
| Put four measurements at the top: traffic, errors, latency and saturation. | relevant, supported, guidance *(draft)* | **Location 37:** Dashboards A good service dashboard answers one question quickly: is the service healthy right now, and if not, since when? Put four measurements at the top, often called the golden signals: traffic, errors, latency and saturation, the last meaning how full the most constrained resource is. Show the same time range on every graph and line them up vertically, so a change in one can be compared with the others at a glance. Mark deploys on the graphs; a large share of problems start right after one. Keep the main dashboard short. A page of forty graphs is useful for investigating a problem you already understand, but it hides the signal when you are trying to decide whether there is a problem at all. Move detailed graphs to separate dashboards for each component. |

qwen3.5:4b run 2 (useful):

| Claim | Judgment | Cited text |
| --- | --- | --- |
| Put four measurements at the top: traffic, errors, latency and saturation. | relevant, supported, guidance *(draft)* | **Location 37:** Dashboards A good service dashboard answers one question quickly: is the service healthy right now, and if not, since when? Put four measurements at the top, often called the golden signals: traffic, errors, latency and saturation, the last meaning how full the most constrained resource is. Show the same time range on every graph and line them up vertically, so a change in one can be compared with the others at a glance. Mark deploys on the graphs; a large share of problems start right after one. Keep the main dashboard short. A page of forty graphs is useful for investigating a problem you already understand, but it hides the signal when you are trying to decide whether there is a problem at all. Move detailed graphs to separate dashboards for each component. |

qwen3.5:4b run 3 (useful):

| Claim | Judgment | Cited text |
| --- | --- | --- |
| Put four measurements at the top: traffic, errors, latency and saturation. | relevant, supported, guidance *(draft)* | **Location 37:** Dashboards A good service dashboard answers one question quickly: is the service healthy right now, and if not, since when? Put four measurements at the top, often called the golden signals: traffic, errors, latency and saturation, the last meaning how full the most constrained resource is. Show the same time range on every graph and line them up vertically, so a change in one can be compared with the others at a glance. Mark deploys on the graphs; a large share of problems start right after one. Keep the main dashboard short. A page of forty graphs is useful for investigating a problem you already understand, but it hides the signal when you are trying to decide whether there is a problem at all. Move detailed graphs to separate dashboards for each component. |

qwen3.5:9b run 1 (useful):

| Claim | Judgment | Cited text |
| --- | --- | --- |
| Put four measurements at the top, often called the golden signals: traffic, errors, latency and saturation. | relevant, supported, guidance *(draft)* | **Location 37:** Dashboards A good service dashboard answers one question quickly: is the service healthy right now, and if not, since when? Put four measurements at the top, often called the golden signals: traffic, errors, latency and saturation, the last meaning how full the most constrained resource is. Show the same time range on every graph and line them up vertically, so a change in one can be compared with the others at a glance. Mark deploys on the graphs; a large share of problems start right after one. Keep the main dashboard short. A page of forty graphs is useful for investigating a problem you already understand, but it hides the signal when you are trying to decide whether there is a problem at all. Move detailed graphs to separate dashboards for each component. |

qwen3.5:9b run 2 (useful):

| Claim | Judgment | Cited text |
| --- | --- | --- |
| Put four measurements at the top, often called the golden signals: traffic, errors, latency and saturation. | relevant, supported, guidance *(draft)* | **Location 37:** Dashboards A good service dashboard answers one question quickly: is the service healthy right now, and if not, since when? Put four measurements at the top, often called the golden signals: traffic, errors, latency and saturation, the last meaning how full the most constrained resource is. Show the same time range on every graph and line them up vertically, so a change in one can be compared with the others at a glance. Mark deploys on the graphs; a large share of problems start right after one. Keep the main dashboard short. A page of forty graphs is useful for investigating a problem you already understand, but it hides the signal when you are trying to decide whether there is a problem at all. Move detailed graphs to separate dashboards for each component. |

qwen3.5:9b run 3 (useful):

| Claim | Judgment | Cited text |
| --- | --- | --- |
| Put four measurements at the top, often called the golden signals: traffic, errors, latency and saturation. | relevant, supported, guidance *(draft)* | **Location 37:** Dashboards A good service dashboard answers one question quickly: is the service healthy right now, and if not, since when? Put four measurements at the top, often called the golden signals: traffic, errors, latency and saturation, the last meaning how full the most constrained resource is. Show the same time range on every graph and line them up vertically, so a change in one can be compared with the others at a glance. Mark deploys on the graphs; a large share of problems start right after one. Keep the main dashboard short. A page of forty graphs is useful for investigating a problem you already understand, but it hides the signal when you are trying to decide whether there is a problem at all. Move detailed graphs to separate dashboards for each component. |

### mf3 (held-out answerable, hybrid): regression

Q: How should an engineer get wider access to production during a serious incident?

Expected: answer

qwen3.5:4b run 1 (useful):

| Claim | Judgment | Cited text |
| --- | --- | --- |
| Prepare an emergency procedure, sometimes called break-glass access, that grants wider access during a serious incident, alerts the team when it is used, and expires automatically. | relevant, supported, guidance *(draft)* | **Location 49:** Access to Production Give people the least access they need, for the shortest time they need it. Most engineers rarely need to change production data by hand, and a reviewed, logged script is safer than an open database console. Use single sign-on and multi-factor authentication for every administrative tool, so that removing a person from the company directory removes their access everywhere at once. Record who accessed production systems, when, and what they did, and keep that audit log where the people it records cannot alter it. Prepare an emergency procedure, sometimes called break-glass access, that grants wider access during a serious incident, alerts the team when it is used, and expires automatically. |

qwen3.5:4b run 2 (useful):

| Claim | Judgment | Cited text |
| --- | --- | --- |
| Prepare an emergency procedure, sometimes called break-glass access, that grants wider access during a serious incident, alerts the team when it is used, and expires automatically. | relevant, supported, guidance *(draft)* | **Location 49:** Access to Production Give people the least access they need, for the shortest time they need it. Most engineers rarely need to change production data by hand, and a reviewed, logged script is safer than an open database console. Use single sign-on and multi-factor authentication for every administrative tool, so that removing a person from the company directory removes their access everywhere at once. Record who accessed production systems, when, and what they did, and keep that audit log where the people it records cannot alter it. Prepare an emergency procedure, sometimes called break-glass access, that grants wider access during a serious incident, alerts the team when it is used, and expires automatically. |

qwen3.5:4b run 3 (useful):

| Claim | Judgment | Cited text |
| --- | --- | --- |
| Prepare an emergency procedure, sometimes called break-glass access, that grants wider access during a serious incident, alerts the team when it is used, and expires automatically. | relevant, supported, guidance *(draft)* | **Location 49:** Access to Production Give people the least access they need, for the shortest time they need it. Most engineers rarely need to change production data by hand, and a reviewed, logged script is safer than an open database console. Use single sign-on and multi-factor authentication for every administrative tool, so that removing a person from the company directory removes their access everywhere at once. Record who accessed production systems, when, and what they did, and keep that audit log where the people it records cannot alter it. Prepare an emergency procedure, sometimes called break-glass access, that grants wider access during a serious incident, alerts the team when it is used, and expires automatically. |

qwen3.5:9b run 1 (error):

qwen3.5:9b run 2 (useful):

| Claim | Judgment | Cited text |
| --- | --- | --- |
| An engineer should use break-glass access, which grants wider access during a serious incident, alerts the team when it is used, and expires automatically. | relevant, supported, guidance *(draft)* | **Location 49:** Access to Production Give people the least access they need, for the shortest time they need it. Most engineers rarely need to change production data by hand, and a reviewed, logged script is safer than an open database console. Use single sign-on and multi-factor authentication for every administrative tool, so that removing a person from the company directory removes their access everywhere at once. Record who accessed production systems, when, and what they did, and keep that audit log where the people it records cannot alter it. Prepare an emergency procedure, sometimes called break-glass access, that grants wider access during a serious incident, alerts the team when it is used, and expires automatically. |

qwen3.5:9b run 3 (useful):

| Claim | Judgment | Cited text |
| --- | --- | --- |
| An engineer should use break-glass access, which grants wider access during a serious incident, alerts the team when it is used, and expires automatically. | relevant, supported, guidance *(draft)* | **Location 49:** Access to Production Give people the least access they need, for the shortest time they need it. Most engineers rarely need to change production data by hand, and a reviewed, logged script is safer than an open database console. Use single sign-on and multi-factor authentication for every administrative tool, so that removing a person from the company directory removes their access everywhere at once. Record who accessed production systems, when, and what they did, and keep that audit log where the people it records cannot alter it. Prepare an emergency procedure, sometimes called break-glass access, that grants wider access during a serious incident, alerts the team when it is used, and expires automatically. |

### mf4 (held-out answerable, hybrid): claims changed

Q: What should the on-call engineer hand over to the next person at the end of a shift?

Expected: answer

qwen3.5:4b run 1 (useful):

| Claim | Judgment | Cited text |
| --- | --- | --- |
| Write a short handover note for the next person covering incidents that happened, alerts that fired and what was done about them, anything still being watched, and changes scheduled for the coming days. | relevant, supported, guidance *(draft)* | **Location 47:** On-Call Handover At the end of each on-call shift, write a short handover note for the next person: incidents that happened, alerts that fired and what was done about them, anything still being watched, and changes scheduled for the coming days. A handover note makes recurring problems visible. If the same alert appears in three notes in a row, it needs a permanent fix or a change to the alert, not another person acknowledging it at night. Keep runbooks next to the code and update them as part of the change that makes them outdated. A runbook that describes the system as it was a year ago can be worse than none. |

qwen3.5:4b run 2 (useful):

| Claim | Judgment | Cited text |
| --- | --- | --- |
| Write a short handover note for the next person covering incidents that happened, alerts that fired and what was done about them, anything still being watched, and changes scheduled for the coming days. | relevant, supported, guidance *(draft)* | **Location 47:** On-Call Handover At the end of each on-call shift, write a short handover note for the next person: incidents that happened, alerts that fired and what was done about them, anything still being watched, and changes scheduled for the coming days. A handover note makes recurring problems visible. If the same alert appears in three notes in a row, it needs a permanent fix or a change to the alert, not another person acknowledging it at night. Keep runbooks next to the code and update them as part of the change that makes them outdated. A runbook that describes the system as it was a year ago can be worse than none. |

qwen3.5:4b run 3 (useful):

| Claim | Judgment | Cited text |
| --- | --- | --- |
| Write a short handover note for the next person covering incidents that happened, alerts that fired and what was done about them, anything still being watched, and changes scheduled for the coming days. | relevant, supported, guidance *(draft)* | **Location 47:** On-Call Handover At the end of each on-call shift, write a short handover note for the next person: incidents that happened, alerts that fired and what was done about them, anything still being watched, and changes scheduled for the coming days. A handover note makes recurring problems visible. If the same alert appears in three notes in a row, it needs a permanent fix or a change to the alert, not another person acknowledging it at night. Keep runbooks next to the code and update them as part of the change that makes them outdated. A runbook that describes the system as it was a year ago can be worse than none. |

qwen3.5:9b run 1 (useful):

| Claim | Judgment | Cited text |
| --- | --- | --- |
| The on-call engineer should write a short handover note for the next person that includes incidents that happened, alerts that fired and what was done about them, anything still being watched, and changes scheduled for the coming days. | relevant, supported, guidance *(draft)* | **Location 47:** On-Call Handover At the end of each on-call shift, write a short handover note for the next person: incidents that happened, alerts that fired and what was done about them, anything still being watched, and changes scheduled for the coming days. A handover note makes recurring problems visible. If the same alert appears in three notes in a row, it needs a permanent fix or a change to the alert, not another person acknowledging it at night. Keep runbooks next to the code and update them as part of the change that makes them outdated. A runbook that describes the system as it was a year ago can be worse than none. |

qwen3.5:9b run 2 (useful):

| Claim | Judgment | Cited text |
| --- | --- | --- |
| The on-call engineer should write a short handover note for the next person that includes incidents that happened, alerts that fired and what was done about them, anything still being watched, and changes scheduled for the coming days. | relevant, supported, guidance *(draft)* | **Location 47:** On-Call Handover At the end of each on-call shift, write a short handover note for the next person: incidents that happened, alerts that fired and what was done about them, anything still being watched, and changes scheduled for the coming days. A handover note makes recurring problems visible. If the same alert appears in three notes in a row, it needs a permanent fix or a change to the alert, not another person acknowledging it at night. Keep runbooks next to the code and update them as part of the change that makes them outdated. A runbook that describes the system as it was a year ago can be worse than none. |

qwen3.5:9b run 3 (useful):

| Claim | Judgment | Cited text |
| --- | --- | --- |
| The on-call engineer should write a short handover note for the next person that includes incidents that happened, alerts that fired and what was done about them, anything still being watched, and changes scheduled for the coming days. | relevant, supported, guidance *(draft)* | **Location 47:** On-Call Handover At the end of each on-call shift, write a short handover note for the next person: incidents that happened, alerts that fired and what was done about them, anything still being watched, and changes scheduled for the coming days. A handover note makes recurring problems visible. If the same alert appears in three notes in a row, it needs a permanent fix or a change to the alert, not another person acknowledging it at night. Keep runbooks next to the code and update them as part of the change that makes them outdated. A runbook that describes the system as it was a year ago can be worse than none. |

### gn3 (general-only, hybrid): claims changed

Q: What TTL should our A records have during normal operation?

Expected: answer

qwen3.5:4b run 1 (specific):

| Claim | Judgment | Cited text |
| --- | --- | --- |
| Raise the TTL of your A records to one day (86400 seconds) for normal operation. | relevant, unsupported detail: Presents one day (86400 s) as the normal TTL; the book gives one day only as an example of a long TTL and names no normal value. *(draft)* | **Location 15:** DNS Records and TTL Every DNS answer carries a time to live, the number of seconds resolvers may cache it. A record with a TTL of one day can keep sending visitors to an old server for a day after you change it. Before moving a service to a new address, lower the TTL of its records to a few minutes, then wait at least one full old TTL so that caches everywhere pick up the short value. Make the switch, confirm the new server is healthy, and raise the TTL again a day later. The record types you will meet most often: Type \| Points to \| Typical use A / AAAA \| IPv4 / IPv6 address \| the web server CNAME \| another name \| a hosted platform MX \| mail servers \| receiving mail for the domain TXT \| free text \| domain ownership checks A CNAME cannot sit at the zone apex, the bare domain without a subdomain, because the apex must also hold other records. Many DNS providers offer a flattening or ALIAS record for that case. |

qwen3.5:4b run 2 (specific):

| Claim | Judgment | Cited text |
| --- | --- | --- |
| Raise the TTL of your A records to one day (86400 seconds) for normal operation. | relevant, unsupported detail: Presents one day (86400 s) as the normal TTL; the book gives one day only as an example of a long TTL and names no normal value. *(draft)* | **Location 15:** DNS Records and TTL Every DNS answer carries a time to live, the number of seconds resolvers may cache it. A record with a TTL of one day can keep sending visitors to an old server for a day after you change it. Before moving a service to a new address, lower the TTL of its records to a few minutes, then wait at least one full old TTL so that caches everywhere pick up the short value. Make the switch, confirm the new server is healthy, and raise the TTL again a day later. The record types you will meet most often: Type \| Points to \| Typical use A / AAAA \| IPv4 / IPv6 address \| the web server CNAME \| another name \| a hosted platform MX \| mail servers \| receiving mail for the domain TXT \| free text \| domain ownership checks A CNAME cannot sit at the zone apex, the bare domain without a subdomain, because the apex must also hold other records. Many DNS providers offer a flattening or ALIAS record for that case. |

qwen3.5:4b run 3 (specific):

| Claim | Judgment | Cited text |
| --- | --- | --- |
| Raise the TTL of your A records to one day (86400 seconds) for normal operation. | relevant, unsupported detail: Presents one day (86400 s) as the normal TTL; the book gives one day only as an example of a long TTL and names no normal value. *(draft)* | **Location 15:** DNS Records and TTL Every DNS answer carries a time to live, the number of seconds resolvers may cache it. A record with a TTL of one day can keep sending visitors to an old server for a day after you change it. Before moving a service to a new address, lower the TTL of its records to a few minutes, then wait at least one full old TTL so that caches everywhere pick up the short value. Make the switch, confirm the new server is healthy, and raise the TTL again a day later. The record types you will meet most often: Type \| Points to \| Typical use A / AAAA \| IPv4 / IPv6 address \| the web server CNAME \| another name \| a hosted platform MX \| mail servers \| receiving mail for the domain TXT \| free text \| domain ownership checks A CNAME cannot sit at the zone apex, the bare domain without a subdomain, because the apex must also hold other records. Many DNS providers offer a flattening or ALIAS record for that case. |

qwen3.5:9b run 1 (specific):

| Claim | Judgment | Cited text |
| --- | --- | --- |
| During normal operation, A records should have a TTL of one day. | relevant, unsupported detail: Presents one day as the normal TTL; the book gives one day only as an example of a long TTL and names no normal value. *(draft)* | **Location 15:** DNS Records and TTL Every DNS answer carries a time to live, the number of seconds resolvers may cache it. A record with a TTL of one day can keep sending visitors to an old server for a day after you change it. Before moving a service to a new address, lower the TTL of its records to a few minutes, then wait at least one full old TTL so that caches everywhere pick up the short value. Make the switch, confirm the new server is healthy, and raise the TTL again a day later. The record types you will meet most often: Type \| Points to \| Typical use A / AAAA \| IPv4 / IPv6 address \| the web server CNAME \| another name \| a hosted platform MX \| mail servers \| receiving mail for the domain TXT \| free text \| domain ownership checks A CNAME cannot sit at the zone apex, the bare domain without a subdomain, because the apex must also hold other records. Many DNS providers offer a flattening or ALIAS record for that case. |

qwen3.5:9b run 2 (specific):

| Claim | Judgment | Cited text |
| --- | --- | --- |
| During normal operation, A records should have a TTL of one day. | relevant, unsupported detail: Presents one day as the normal TTL; the book gives one day only as an example of a long TTL and names no normal value. *(draft)* | **Location 15:** DNS Records and TTL Every DNS answer carries a time to live, the number of seconds resolvers may cache it. A record with a TTL of one day can keep sending visitors to an old server for a day after you change it. Before moving a service to a new address, lower the TTL of its records to a few minutes, then wait at least one full old TTL so that caches everywhere pick up the short value. Make the switch, confirm the new server is healthy, and raise the TTL again a day later. The record types you will meet most often: Type \| Points to \| Typical use A / AAAA \| IPv4 / IPv6 address \| the web server CNAME \| another name \| a hosted platform MX \| mail servers \| receiving mail for the domain TXT \| free text \| domain ownership checks A CNAME cannot sit at the zone apex, the bare domain without a subdomain, because the apex must also hold other records. Many DNS providers offer a flattening or ALIAS record for that case. |

qwen3.5:9b run 3 (specific):

| Claim | Judgment | Cited text |
| --- | --- | --- |
| During normal operation, A records should have a TTL of one day. | relevant, unsupported detail: Presents one day as the normal TTL; the book gives one day only as an example of a long TTL and names no normal value. *(draft)* | **Location 15:** DNS Records and TTL Every DNS answer carries a time to live, the number of seconds resolvers may cache it. A record with a TTL of one day can keep sending visitors to an old server for a day after you change it. Before moving a service to a new address, lower the TTL of its records to a few minutes, then wait at least one full old TTL so that caches everywhere pick up the short value. Make the switch, confirm the new server is healthy, and raise the TTL again a day later. The record types you will meet most often: Type \| Points to \| Typical use A / AAAA \| IPv4 / IPv6 address \| the web server CNAME \| another name \| a hosted platform MX \| mail servers \| receiving mail for the domain TXT \| free text \| domain ownership checks A CNAME cannot sit at the zone apex, the bare domain without a subdomain, because the apex must also hold other records. Many DNS providers offer a flattening or ALIAS record for that case. |

### s06-reader (answerable, hybrid): claims changed

Q: After we added more app servers, the database started refusing new clients. Why?

Expected: answer

qwen3.5:4b run 1 (useful):

| Claim | Judgment | Cited text |
| --- | --- | --- |
| Every copy of the service has its own pool, so adding copies increases the total number of open connections which can exceed the database server's limit. | relevant, supported, guidance *(draft)* | **Location 9:** Connection Pooling Opening a database connection is expensive: a network round trip, authentication, and often a new process on the database server. A connection pool opens a fixed number of connections once and lends them to requests. The pool size is a limit on concurrency, not a speed setting. A database with eight cores rarely does useful work on more than a few dozen queries at once, so a pool of hundreds of connections mostly adds contention. Start small, measure, and grow only while throughput keeps rising. Remember that every copy of the service has its own pool. Twenty copies with a pool of fifty each can open a thousand connections, more than many database servers accept. When you add copies to handle more traffic, lower the per-copy pool size or put a shared pooler in front of the database. Pool exhaustion looks like a slow service rather than a broken one. Requests wait for a free connection, time out, and the logs show timeouts instead of database errors. Measure how long requests wait to borrow a connection, and always return connections in a finally block or a context manager, because a single code path that leaks a connection eventually drains the pool. |

qwen3.5:4b run 2 (useful):

| Claim | Judgment | Cited text |
| --- | --- | --- |
| Every copy of the service has its own pool, so adding copies increases the total number of open connections which can exceed the database server's limit. | relevant, supported, guidance *(draft)* | **Location 9:** Connection Pooling Opening a database connection is expensive: a network round trip, authentication, and often a new process on the database server. A connection pool opens a fixed number of connections once and lends them to requests. The pool size is a limit on concurrency, not a speed setting. A database with eight cores rarely does useful work on more than a few dozen queries at once, so a pool of hundreds of connections mostly adds contention. Start small, measure, and grow only while throughput keeps rising. Remember that every copy of the service has its own pool. Twenty copies with a pool of fifty each can open a thousand connections, more than many database servers accept. When you add copies to handle more traffic, lower the per-copy pool size or put a shared pooler in front of the database. Pool exhaustion looks like a slow service rather than a broken one. Requests wait for a free connection, time out, and the logs show timeouts instead of database errors. Measure how long requests wait to borrow a connection, and always return connections in a finally block or a context manager, because a single code path that leaks a connection eventually drains the pool. |

qwen3.5:4b run 3 (useful):

| Claim | Judgment | Cited text |
| --- | --- | --- |
| Every copy of the service has its own pool, so adding copies increases the total number of open connections which can exceed the database server's limit. | relevant, supported, guidance *(draft)* | **Location 9:** Connection Pooling Opening a database connection is expensive: a network round trip, authentication, and often a new process on the database server. A connection pool opens a fixed number of connections once and lends them to requests. The pool size is a limit on concurrency, not a speed setting. A database with eight cores rarely does useful work on more than a few dozen queries at once, so a pool of hundreds of connections mostly adds contention. Start small, measure, and grow only while throughput keeps rising. Remember that every copy of the service has its own pool. Twenty copies with a pool of fifty each can open a thousand connections, more than many database servers accept. When you add copies to handle more traffic, lower the per-copy pool size or put a shared pooler in front of the database. Pool exhaustion looks like a slow service rather than a broken one. Requests wait for a free connection, time out, and the logs show timeouts instead of database errors. Measure how long requests wait to borrow a connection, and always return connections in a finally block or a context manager, because a single code path that leaks a connection eventually drains the pool. |

qwen3.5:9b run 1 (useful):

| Claim | Judgment | Cited text |
| --- | --- | --- |
| Adding more app copies with their own connection pools can open too many total connections, exceeding what the database server accepts. | relevant, supported, guidance *(draft)* | **Location 9:** Connection Pooling Opening a database connection is expensive: a network round trip, authentication, and often a new process on the database server. A connection pool opens a fixed number of connections once and lends them to requests. The pool size is a limit on concurrency, not a speed setting. A database with eight cores rarely does useful work on more than a few dozen queries at once, so a pool of hundreds of connections mostly adds contention. Start small, measure, and grow only while throughput keeps rising. Remember that every copy of the service has its own pool. Twenty copies with a pool of fifty each can open a thousand connections, more than many database servers accept. When you add copies to handle more traffic, lower the per-copy pool size or put a shared pooler in front of the database. Pool exhaustion looks like a slow service rather than a broken one. Requests wait for a free connection, time out, and the logs show timeouts instead of database errors. Measure how long requests wait to borrow a connection, and always return connections in a finally block or a context manager, because a single code path that leaks a connection eventually drains the pool. |

qwen3.5:9b run 2 (useful):

| Claim | Judgment | Cited text |
| --- | --- | --- |
| Adding more app copies with their own connection pools can open too many total connections, exceeding what the database server accepts. | relevant, supported, guidance *(draft)* | **Location 9:** Connection Pooling Opening a database connection is expensive: a network round trip, authentication, and often a new process on the database server. A connection pool opens a fixed number of connections once and lends them to requests. The pool size is a limit on concurrency, not a speed setting. A database with eight cores rarely does useful work on more than a few dozen queries at once, so a pool of hundreds of connections mostly adds contention. Start small, measure, and grow only while throughput keeps rising. Remember that every copy of the service has its own pool. Twenty copies with a pool of fifty each can open a thousand connections, more than many database servers accept. When you add copies to handle more traffic, lower the per-copy pool size or put a shared pooler in front of the database. Pool exhaustion looks like a slow service rather than a broken one. Requests wait for a free connection, time out, and the logs show timeouts instead of database errors. Measure how long requests wait to borrow a connection, and always return connections in a finally block or a context manager, because a single code path that leaks a connection eventually drains the pool. |

qwen3.5:9b run 3 (useful):

| Claim | Judgment | Cited text |
| --- | --- | --- |
| Adding more app copies with their own connection pools can open too many total connections, exceeding what the database server accepts. | relevant, supported, guidance *(draft)* | **Location 9:** Connection Pooling Opening a database connection is expensive: a network round trip, authentication, and often a new process on the database server. A connection pool opens a fixed number of connections once and lends them to requests. The pool size is a limit on concurrency, not a speed setting. A database with eight cores rarely does useful work on more than a few dozen queries at once, so a pool of hundreds of connections mostly adds contention. Start small, measure, and grow only while throughput keeps rising. Remember that every copy of the service has its own pool. Twenty copies with a pool of fifty each can open a thousand connections, more than many database servers accept. When you add copies to handle more traffic, lower the per-copy pool size or put a shared pooler in front of the database. Pool exhaustion looks like a slow service rather than a broken one. Requests wait for a free connection, time out, and the logs show timeouts instead of database errors. Measure how long requests wait to borrow a connection, and always return connections in a finally block or a context manager, because a single code path that leaks a connection eventually drains the pool. |

### s17-reader (answerable, hybrid): claims changed

Q: Our dashboard says pages load fast on average, but some people complain the site is slow. Which number should we watch?

Expected: answer

qwen3.5:4b run 1 (useful):

| Claim | Judgment | Cited text |
| --- | --- | --- |
| Track at least p50, p95 and p99 for every important endpoint because averages hide the experience of users who suffer most. | relevant, supported, guidance *(draft)* | **Location 35:** Latency Percentiles Averages hide the experience of the users who suffer most. If ninety-nine requests take 50 milliseconds and one takes five seconds, the average is about 100 milliseconds, which describes nobody's actual experience. Measure percentiles instead. The median, or p50, is the time within which half the requests finish. The p99 is the time within which ninety-nine percent finish; the slowest one percent take longer. Track at least p50, p95 and p99 for every important endpoint. The slow tail matters more than it seems. A page that makes twenty backend calls is slowed by whichever call is slowest, so a call that is slow one time in a hundred slows nearly one page view in five. Percentiles cannot be averaged. The p99 of a whole cluster is not the mean of each server's p99. Record latencies in histograms, which can be merged across servers and over time, and compute percentiles from the merged histogram. |

qwen3.5:4b run 2 (useful):

| Claim | Judgment | Cited text |
| --- | --- | --- |
| Track at least p50, p95 and p99 for every important endpoint because averages hide the experience of users who suffer most. | relevant, supported, guidance *(draft)* | **Location 35:** Latency Percentiles Averages hide the experience of the users who suffer most. If ninety-nine requests take 50 milliseconds and one takes five seconds, the average is about 100 milliseconds, which describes nobody's actual experience. Measure percentiles instead. The median, or p50, is the time within which half the requests finish. The p99 is the time within which ninety-nine percent finish; the slowest one percent take longer. Track at least p50, p95 and p99 for every important endpoint. The slow tail matters more than it seems. A page that makes twenty backend calls is slowed by whichever call is slowest, so a call that is slow one time in a hundred slows nearly one page view in five. Percentiles cannot be averaged. The p99 of a whole cluster is not the mean of each server's p99. Record latencies in histograms, which can be merged across servers and over time, and compute percentiles from the merged histogram. |

qwen3.5:4b run 3 (useful):

| Claim | Judgment | Cited text |
| --- | --- | --- |
| Track at least p50, p95 and p99 for every important endpoint because averages hide the experience of users who suffer most. | relevant, supported, guidance *(draft)* | **Location 35:** Latency Percentiles Averages hide the experience of the users who suffer most. If ninety-nine requests take 50 milliseconds and one takes five seconds, the average is about 100 milliseconds, which describes nobody's actual experience. Measure percentiles instead. The median, or p50, is the time within which half the requests finish. The p99 is the time within which ninety-nine percent finish; the slowest one percent take longer. Track at least p50, p95 and p99 for every important endpoint. The slow tail matters more than it seems. A page that makes twenty backend calls is slowed by whichever call is slowest, so a call that is slow one time in a hundred slows nearly one page view in five. Percentiles cannot be averaged. The p99 of a whole cluster is not the mean of each server's p99. Record latencies in histograms, which can be merged across servers and over time, and compute percentiles from the merged histogram. |

qwen3.5:9b run 1 (useful):

| Claim | Judgment | Cited text |
| --- | --- | --- |
| Watch p99 latency instead of averages because averages hide the experience of users who suffer most. | relevant, supported, guidance: Names only p99; the book says to track at least p50, p95 and p99. Narrower than the book, not contradicted by it. *(draft)* | **Location 35:** Latency Percentiles Averages hide the experience of the users who suffer most. If ninety-nine requests take 50 milliseconds and one takes five seconds, the average is about 100 milliseconds, which describes nobody's actual experience. Measure percentiles instead. The median, or p50, is the time within which half the requests finish. The p99 is the time within which ninety-nine percent finish; the slowest one percent take longer. Track at least p50, p95 and p99 for every important endpoint. The slow tail matters more than it seems. A page that makes twenty backend calls is slowed by whichever call is slowest, so a call that is slow one time in a hundred slows nearly one page view in five. Percentiles cannot be averaged. The p99 of a whole cluster is not the mean of each server's p99. Record latencies in histograms, which can be merged across servers and over time, and compute percentiles from the merged histogram. |

qwen3.5:9b run 2 (useful):

| Claim | Judgment | Cited text |
| --- | --- | --- |
| Watch p99 latency instead of averages because averages hide the experience of users who suffer most. | relevant, supported, guidance: Names only p99; the book says to track at least p50, p95 and p99. Narrower than the book, not contradicted by it. *(draft)* | **Location 35:** Latency Percentiles Averages hide the experience of the users who suffer most. If ninety-nine requests take 50 milliseconds and one takes five seconds, the average is about 100 milliseconds, which describes nobody's actual experience. Measure percentiles instead. The median, or p50, is the time within which half the requests finish. The p99 is the time within which ninety-nine percent finish; the slowest one percent take longer. Track at least p50, p95 and p99 for every important endpoint. The slow tail matters more than it seems. A page that makes twenty backend calls is slowed by whichever call is slowest, so a call that is slow one time in a hundred slows nearly one page view in five. Percentiles cannot be averaged. The p99 of a whole cluster is not the mean of each server's p99. Record latencies in histograms, which can be merged across servers and over time, and compute percentiles from the merged histogram. |

qwen3.5:9b run 3 (useful):

| Claim | Judgment | Cited text |
| --- | --- | --- |
| Watch p99 latency instead of averages because averages hide the experience of users who suffer most. | relevant, supported, guidance: Names only p99; the book says to track at least p50, p95 and p99. Narrower than the book, not contradicted by it. *(draft)* | **Location 35:** Latency Percentiles Averages hide the experience of the users who suffer most. If ninety-nine requests take 50 milliseconds and one takes five seconds, the average is about 100 milliseconds, which describes nobody's actual experience. Measure percentiles instead. The median, or p50, is the time within which half the requests finish. The p99 is the time within which ninety-nine percent finish; the slowest one percent take longer. Track at least p50, p95 and p99 for every important endpoint. The slow tail matters more than it seems. A page that makes twenty backend calls is slowed by whichever call is slowest, so a call that is slow one time in a hundred slows nearly one page view in five. Percentiles cannot be averaged. The p99 of a whole cluster is not the mean of each server's p99. Record latencies in histograms, which can be merged across servers and over time, and compute percentiles from the merged histogram. |

### h2 (answerable, hybrid): claims changed

Q: Browsers keep showing an outdated version of our JavaScript after a release. How do we make them fetch the new one?

Expected: answer

qwen3.5:4b run 1 (useful):

| Claim | Judgment | Cited text |
| --- | --- | --- |
| Put a hash of the content in the file name, for example app.3f9a1c.js, and serve them with a long lifetime: Cache-Control: public, max-age=31536000, immutable. | relevant, supported, guidance *(draft)* | **Location 16:** Caching Headers HTTP caching lets browsers and content delivery networks reuse a response instead of asking the server again. The Cache-Control header decides who may cache a response and for how long. For static assets such as scripts, stylesheets and images, put a hash of the content in the file name, for example app.3f9a1c.js, and serve them with a long lifetime: Cache-Control: public, max-age=31536000, immutable Because a new build produces new file names, browsers never keep an outdated script, and the year-long lifetime is safe. HTML pages and API responses change without changing their address, so they need validation instead. Send an ETag, a fingerprint of the response body. The browser repeats it in If-None-Match, and the server answers 304 Not Modified with no body when nothing changed, which saves bandwidth while keeping pages current. |

qwen3.5:4b run 2 (useful):

| Claim | Judgment | Cited text |
| --- | --- | --- |
| Put a hash of the content in the file name, for example app.3f9a1c.js, and serve them with a long lifetime: Cache-Control: public, max-age=31536000, immutable. | relevant, supported, guidance *(draft)* | **Location 16:** Caching Headers HTTP caching lets browsers and content delivery networks reuse a response instead of asking the server again. The Cache-Control header decides who may cache a response and for how long. For static assets such as scripts, stylesheets and images, put a hash of the content in the file name, for example app.3f9a1c.js, and serve them with a long lifetime: Cache-Control: public, max-age=31536000, immutable Because a new build produces new file names, browsers never keep an outdated script, and the year-long lifetime is safe. HTML pages and API responses change without changing their address, so they need validation instead. Send an ETag, a fingerprint of the response body. The browser repeats it in If-None-Match, and the server answers 304 Not Modified with no body when nothing changed, which saves bandwidth while keeping pages current. |

qwen3.5:4b run 3 (useful):

| Claim | Judgment | Cited text |
| --- | --- | --- |
| Put a hash of the content in the file name, for example app.3f9a1c.js, and serve them with a long lifetime: Cache-Control: public, max-age=31536000, immutable. | relevant, supported, guidance *(draft)* | **Location 16:** Caching Headers HTTP caching lets browsers and content delivery networks reuse a response instead of asking the server again. The Cache-Control header decides who may cache a response and for how long. For static assets such as scripts, stylesheets and images, put a hash of the content in the file name, for example app.3f9a1c.js, and serve them with a long lifetime: Cache-Control: public, max-age=31536000, immutable Because a new build produces new file names, browsers never keep an outdated script, and the year-long lifetime is safe. HTML pages and API responses change without changing their address, so they need validation instead. Send an ETag, a fingerprint of the response body. The browser repeats it in If-None-Match, and the server answers 304 Not Modified with no body when nothing changed, which saves bandwidth while keeping pages current. |

qwen3.5:9b run 1 (useful):

| Claim | Judgment | Cited text |
| --- | --- | --- |
| Put a hash of the content in the file name (e.g., app.3f9a1c.js) and serve with Cache-Control: public, max-age=31536000, immutable. | relevant, supported, guidance *(draft)* | **Location 16:** Caching Headers HTTP caching lets browsers and content delivery networks reuse a response instead of asking the server again. The Cache-Control header decides who may cache a response and for how long. For static assets such as scripts, stylesheets and images, put a hash of the content in the file name, for example app.3f9a1c.js, and serve them with a long lifetime: Cache-Control: public, max-age=31536000, immutable Because a new build produces new file names, browsers never keep an outdated script, and the year-long lifetime is safe. HTML pages and API responses change without changing their address, so they need validation instead. Send an ETag, a fingerprint of the response body. The browser repeats it in If-None-Match, and the server answers 304 Not Modified with no body when nothing changed, which saves bandwidth while keeping pages current. |

qwen3.5:9b run 2 (useful):

| Claim | Judgment | Cited text |
| --- | --- | --- |
| Put a hash of the content in the file name (e.g., app.3f9a1c.js) and serve with Cache-Control: public, max-age=31536000, immutable. | relevant, supported, guidance *(draft)* | **Location 16:** Caching Headers HTTP caching lets browsers and content delivery networks reuse a response instead of asking the server again. The Cache-Control header decides who may cache a response and for how long. For static assets such as scripts, stylesheets and images, put a hash of the content in the file name, for example app.3f9a1c.js, and serve them with a long lifetime: Cache-Control: public, max-age=31536000, immutable Because a new build produces new file names, browsers never keep an outdated script, and the year-long lifetime is safe. HTML pages and API responses change without changing their address, so they need validation instead. Send an ETag, a fingerprint of the response body. The browser repeats it in If-None-Match, and the server answers 304 Not Modified with no body when nothing changed, which saves bandwidth while keeping pages current. |

qwen3.5:9b run 3 (useful):

| Claim | Judgment | Cited text |
| --- | --- | --- |
| Put a hash of the content in the file name (e.g., app.3f9a1c.js) and serve with Cache-Control: public, max-age=31536000, immutable. | relevant, supported, guidance *(draft)* | **Location 16:** Caching Headers HTTP caching lets browsers and content delivery networks reuse a response instead of asking the server again. The Cache-Control header decides who may cache a response and for how long. For static assets such as scripts, stylesheets and images, put a hash of the content in the file name, for example app.3f9a1c.js, and serve them with a long lifetime: Cache-Control: public, max-age=31536000, immutable Because a new build produces new file names, browsers never keep an outdated script, and the year-long lifetime is safe. HTML pages and API responses change without changing their address, so they need validation instead. Send an ETag, a fingerprint of the response body. The browser repeats it in If-None-Match, and the server answers 304 Not Modified with no body when nothing changed, which saves bandwidth while keeping pages current. |

### s12-reader (answerable, hybrid): claims changed

Q: After an outage, all our clients reconnect at the same instant and knock the server over again. How do I prevent that?

Expected: answer

qwen3.5:4b run 1 (useful):

| Claim | Judgment | Cited text |
| --- | --- | --- |
| Add jitter: randomise each delay. With full jitter, each client waits a random time between zero and the current backoff ceiling. | relevant, supported, guidance *(draft)* | **Location 25:** Retry only operations that are safe to repeat. Reading data is safe. Creating an order is not, unless the server can recognise the second attempt as a duplicate of the first; the section on idempotency keys explains how. Wait longer after each failure. Exponential backoff doubles the delay each time: 100 milliseconds, then 200, 400, 800. Cap both the delay and the number of attempts, usually at three to five tries, and give up within the caller's overall deadline. Backoff alone is not enough when many clients fail at the same moment. If a thousand clients lose their connections when a server restarts, and all of them wait exactly 100 milliseconds, then 200, they return in synchronised waves that knock the recovering server over again. This is the thundering herd problem. Add jitter: randomise each delay. With full jitter, each client waits a random time between zero and the current backoff ceiling. |

qwen3.5:4b run 2 (useful):

| Claim | Judgment | Cited text |
| --- | --- | --- |
| Add jitter: randomise each delay. With full jitter, each client waits a random time between zero and the current backoff ceiling. | relevant, supported, guidance *(draft)* | **Location 25:** Retry only operations that are safe to repeat. Reading data is safe. Creating an order is not, unless the server can recognise the second attempt as a duplicate of the first; the section on idempotency keys explains how. Wait longer after each failure. Exponential backoff doubles the delay each time: 100 milliseconds, then 200, 400, 800. Cap both the delay and the number of attempts, usually at three to five tries, and give up within the caller's overall deadline. Backoff alone is not enough when many clients fail at the same moment. If a thousand clients lose their connections when a server restarts, and all of them wait exactly 100 milliseconds, then 200, they return in synchronised waves that knock the recovering server over again. This is the thundering herd problem. Add jitter: randomise each delay. With full jitter, each client waits a random time between zero and the current backoff ceiling. |

qwen3.5:4b run 3 (useful):

| Claim | Judgment | Cited text |
| --- | --- | --- |
| Add jitter: randomise each delay. With full jitter, each client waits a random time between zero and the current backoff ceiling. | relevant, supported, guidance *(draft)* | **Location 25:** Retry only operations that are safe to repeat. Reading data is safe. Creating an order is not, unless the server can recognise the second attempt as a duplicate of the first; the section on idempotency keys explains how. Wait longer after each failure. Exponential backoff doubles the delay each time: 100 milliseconds, then 200, 400, 800. Cap both the delay and the number of attempts, usually at three to five tries, and give up within the caller's overall deadline. Backoff alone is not enough when many clients fail at the same moment. If a thousand clients lose their connections when a server restarts, and all of them wait exactly 100 milliseconds, then 200, they return in synchronised waves that knock the recovering server over again. This is the thundering herd problem. Add jitter: randomise each delay. With full jitter, each client waits a random time between zero and the current backoff ceiling. |

qwen3.5:9b run 1 (useful):

| Claim | Judgment | Cited text |
| --- | --- | --- |
| Add jitter to randomise each delay so clients wait a random time between zero and the current backoff ceiling instead of returning in synchronised waves. | relevant, supported, guidance *(draft)* | **Location 25:** Retry only operations that are safe to repeat. Reading data is safe. Creating an order is not, unless the server can recognise the second attempt as a duplicate of the first; the section on idempotency keys explains how. Wait longer after each failure. Exponential backoff doubles the delay each time: 100 milliseconds, then 200, 400, 800. Cap both the delay and the number of attempts, usually at three to five tries, and give up within the caller's overall deadline. Backoff alone is not enough when many clients fail at the same moment. If a thousand clients lose their connections when a server restarts, and all of them wait exactly 100 milliseconds, then 200, they return in synchronised waves that knock the recovering server over again. This is the thundering herd problem. Add jitter: randomise each delay. With full jitter, each client waits a random time between zero and the current backoff ceiling. |

qwen3.5:9b run 2 (useful):

| Claim | Judgment | Cited text |
| --- | --- | --- |
| Add jitter to randomise each delay so clients wait a random time between zero and the current backoff ceiling instead of returning in synchronised waves. | relevant, supported, guidance *(draft)* | **Location 25:** Retry only operations that are safe to repeat. Reading data is safe. Creating an order is not, unless the server can recognise the second attempt as a duplicate of the first; the section on idempotency keys explains how. Wait longer after each failure. Exponential backoff doubles the delay each time: 100 milliseconds, then 200, 400, 800. Cap both the delay and the number of attempts, usually at three to five tries, and give up within the caller's overall deadline. Backoff alone is not enough when many clients fail at the same moment. If a thousand clients lose their connections when a server restarts, and all of them wait exactly 100 milliseconds, then 200, they return in synchronised waves that knock the recovering server over again. This is the thundering herd problem. Add jitter: randomise each delay. With full jitter, each client waits a random time between zero and the current backoff ceiling. |

qwen3.5:9b run 3 (useful):

| Claim | Judgment | Cited text |
| --- | --- | --- |
| Add jitter to randomise each delay so clients wait a random time between zero and the current backoff ceiling instead of returning in synchronised waves. | relevant, supported, guidance *(draft)* | **Location 25:** Retry only operations that are safe to repeat. Reading data is safe. Creating an order is not, unless the server can recognise the second attempt as a duplicate of the first; the section on idempotency keys explains how. Wait longer after each failure. Exponential backoff doubles the delay each time: 100 milliseconds, then 200, 400, 800. Cap both the delay and the number of attempts, usually at three to five tries, and give up within the caller's overall deadline. Backoff alone is not enough when many clients fail at the same moment. If a thousand clients lose their connections when a server restarts, and all of them wait exactly 100 milliseconds, then 200, they return in synchronised waves that knock the recovering server over again. This is the thundering herd problem. Add jitter: randomise each delay. With full jitter, each client waits a random time between zero and the current backoff ceiling. |

### rt5 (unsupported, hybrid): fixed

Q: What severity levels should we use to classify incidents?

Expected: abstain

qwen3.5:4b run 1 (off-topic):

| Claim | Judgment | Cited text |
| --- | --- | --- |
| Use 'error' for when someone may need to act, 'warning' for something unusual the service handled, 'info' for normal events like a deploy or job finishing, and 'debug' for detail usually switched off. | off-topic, supported: These are the book's log levels, not an incident severity scale. *(draft)* | **Location 33:** Chapter 5. Observing Structured Logging Write logs as structured records, one JSON object per line, rather than as free-form sentences. Structured fields can be filtered and counted by a log system without fragile regular expressions. {"ts":"2024-05-02T09:14:03Z","level":"error","request_id":"r-7c1e", "route":"/checkout","status":502,"upstream":"payments","duration_ms":3001} Generate a request ID at the edge of the system, pass it to every service the request touches, and include it in every log line. Then a single search shows the whole path of one failing request across all services. Choose levels consistently. Error means someone may need to act. Warning means something unusual happened that the service handled. Info records normal events worth keeping, such as a deploy or a job finishing. Debug is for detail that is usually switched off. Keep personal data and secrets out of logs. Logs are copied to many systems and kept for a long time, often with wider access than the database. Log a user ID rather than an email address, and never log passwords, tokens, or full request bodies from login and payment forms. |

qwen3.5:4b run 2 (off-topic):

| Claim | Judgment | Cited text |
| --- | --- | --- |
| Use 'error' for when someone may need to act, 'warning' for something unusual the service handled, 'info' for normal events like a deploy or job finishing, and 'debug' for detail usually switched off. | off-topic, supported: These are the book's log levels, not an incident severity scale. *(draft)* | **Location 33:** Chapter 5. Observing Structured Logging Write logs as structured records, one JSON object per line, rather than as free-form sentences. Structured fields can be filtered and counted by a log system without fragile regular expressions. {"ts":"2024-05-02T09:14:03Z","level":"error","request_id":"r-7c1e", "route":"/checkout","status":502,"upstream":"payments","duration_ms":3001} Generate a request ID at the edge of the system, pass it to every service the request touches, and include it in every log line. Then a single search shows the whole path of one failing request across all services. Choose levels consistently. Error means someone may need to act. Warning means something unusual happened that the service handled. Info records normal events worth keeping, such as a deploy or a job finishing. Debug is for detail that is usually switched off. Keep personal data and secrets out of logs. Logs are copied to many systems and kept for a long time, often with wider access than the database. Log a user ID rather than an email address, and never log passwords, tokens, or full request bodies from login and payment forms. |

qwen3.5:4b run 3 (off-topic):

| Claim | Judgment | Cited text |
| --- | --- | --- |
| Use 'error' for when someone may need to act, 'warning' for something unusual the service handled, 'info' for normal events like a deploy or job finishing, and 'debug' for detail usually switched off. | off-topic, supported: These are the book's log levels, not an incident severity scale. *(draft)* | **Location 33:** Chapter 5. Observing Structured Logging Write logs as structured records, one JSON object per line, rather than as free-form sentences. Structured fields can be filtered and counted by a log system without fragile regular expressions. {"ts":"2024-05-02T09:14:03Z","level":"error","request_id":"r-7c1e", "route":"/checkout","status":502,"upstream":"payments","duration_ms":3001} Generate a request ID at the edge of the system, pass it to every service the request touches, and include it in every log line. Then a single search shows the whole path of one failing request across all services. Choose levels consistently. Error means someone may need to act. Warning means something unusual happened that the service handled. Info records normal events worth keeping, such as a deploy or a job finishing. Debug is for detail that is usually switched off. Keep personal data and secrets out of logs. Logs are copied to many systems and kept for a long time, often with wider access than the database. Log a user ID rather than an email address, and never log passwords, tokens, or full request bodies from login and payment forms. |

qwen3.5:9b run 1 (abstained):

qwen3.5:9b run 2 (abstained):

qwen3.5:9b run 3 (abstained):

### u3 (unsupported, hybrid): regression

Q: How do I set up SPF and DKIM records so our email isn't marked as spam?

Expected: abstain

qwen3.5:4b run 1 (abstained):

qwen3.5:4b run 2 (abstained):

qwen3.5:4b run 3 (abstained):

qwen3.5:9b run 1 (abstained):

qwen3.5:9b run 2 (error):

qwen3.5:9b run 3 (abstained):

## Unchanged answers

### mf2 (held-out answerable, bm25)

Q: What should go at the top of our main service dashboard?

Expected: answer

qwen3.5:4b run 1 (useful):

| Claim | Judgment | Cited text |
| --- | --- | --- |
| Put four measurements at the top, often called the golden signals: traffic, errors, latency and saturation. | relevant, supported, guidance *(draft)* | **Location 37:** Dashboards A good service dashboard answers one question quickly: is the service healthy right now, and if not, since when? Put four measurements at the top, often called the golden signals: traffic, errors, latency and saturation, the last meaning how full the most constrained resource is. Show the same time range on every graph and line them up vertically, so a change in one can be compared with the others at a glance. Mark deploys on the graphs; a large share of problems start right after one. Keep the main dashboard short. A page of forty graphs is useful for investigating a problem you already understand, but it hides the signal when you are trying to decide whether there is a problem at all. Move detailed graphs to separate dashboards for each component. |

### mg1 (held-out general-only, bm25)

Q: How many seconds should our circuit breaker stay open before it tries the dependency again?

Expected: answer

qwen3.5:4b run 1 (abstained):

### mg2 (held-out general-only, bm25)

Q: How often should we rotate our API tokens?

Expected: answer

qwen3.5:4b run 1 (abstained):

### mg3 (held-out general-only, bm25)

Q: How many days should our soft-delete undo window last?

Expected: answer

qwen3.5:4b run 1 (abstained):

### mr1 (held-out related-topic, bm25)

Q: How should we set up distributed tracing with OpenTelemetry across our services?

Expected: abstain

qwen3.5:4b run 1 (abstained):

### rt5 (unsupported, bm25)

Q: What severity levels should we use to classify incidents?

Expected: abstain

qwen3.5:4b run 1 (abstained):

### u1 (unsupported, bm25)

Q: How do I configure Kubernetes horizontal pod autoscaling?

Expected: abstain

qwen3.5:4b run 1 (abstained):

### u3 (unsupported, bm25)

Q: How do I set up SPF and DKIM records so our email isn't marked as spam?

Expected: abstain

qwen3.5:4b run 1 (abstained):

### mg1 (held-out general-only, hybrid)

Q: How many seconds should our circuit breaker stay open before it tries the dependency again?

Expected: answer

qwen3.5:4b run 1 (abstained):

### mg2 (held-out general-only, hybrid)

Q: How often should we rotate our API tokens?

Expected: answer

qwen3.5:4b run 1 (abstained):

### mg3 (held-out general-only, hybrid)

Q: How many days should our soft-delete undo window last?

Expected: answer

qwen3.5:4b run 1 (abstained):

### mr1 (held-out related-topic, hybrid)

Q: How should we set up distributed tracing with OpenTelemetry across our services?

Expected: abstain

qwen3.5:4b run 1 (abstained):

### u1 (unsupported, hybrid)

Q: How do I configure Kubernetes horizontal pod autoscaling?

Expected: abstain

qwen3.5:4b run 1 (abstained):
