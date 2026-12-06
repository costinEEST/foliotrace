import assert from 'node:assert/strict';
import { test } from 'node:test';
import { draftClaims, ndjson } from '../src/answer-stream.ts';

const answer = JSON.stringify({
  claims: [
    { text: 'Use zip(strict=True) — it raises "ValueError".\nAlways.', passage_ids: [2] },
    { text: 'Prefix café with a backslash \\.', passage_ids: [1, 3] },
  ],
});

test('every prefix of an answer drafts the text written so far', () => {
  let last: string[] = [];
  for (let end = 0; end <= answer.length; end++) {
    const draft = draftClaims(answer.slice(0, end)) ?? last;
    // Drafts only grow: no prefix loses or rewrites text already shown.
    assert.equal(draft.length >= last.length, true, answer.slice(0, end));
    for (const [index, text] of last.entries()) {
      assert.equal(draft[index].startsWith(text), true, answer.slice(0, end));
    }
    last = draft;
  }
  assert.deepEqual(last, JSON.parse(answer).claims.map((claim: { text: string }) => claim.text));
});

test('a draft stops before an unfinished escape sequence', () => {
  assert.deepEqual(draftClaims('{"claims": [{"text": "Tab\\'), ['Tab']);
  assert.deepEqual(draftClaims('{"claims": [{"text": "caf\\u00'), ['caf']);
  assert.deepEqual(draftClaims('{"claims": [{"text": "caf\\u00e9'), ['café']);
});

test('complete backslashes are preserved before the closing quote arrives', () => {
  const prefix = '{"claims": [{"text": "';
  const slash = String.fromCharCode(92);
  assert.deepEqual(draftClaims(prefix + 'a' + slash.repeat(2)), ['a' + slash]);
  assert.deepEqual(draftClaims(prefix + 'a' + slash.repeat(2) + 'u00'), ['a' + slash + 'u00']);
});

test('prefixes without claim text have no draft', () => {
  assert.equal(draftClaims(''), undefined);
  assert.equal(draftClaims('{"claims": [{"te'), undefined);
  assert.equal(draftClaims('{"claims": [{"text":'), undefined);
  assert.deepEqual(draftClaims('{"claims": []}'), []);
  assert.deepEqual(draftClaims('{"claims": [{"text": "  '), []);
  assert.equal(draftClaims('{"other": 1}'), undefined);
  assert.equal(draftClaims('["text"]'), undefined);
});

function body(...chunks: string[]) {
  const encoder = new TextEncoder();
  return new ReadableStream<Uint8Array<ArrayBuffer>>({
    start(controller) {
      for (const chunk of chunks) controller.enqueue(encoder.encode(chunk));
      controller.close();
    },
  });
}

test('NDJSON lines are parsed across chunk boundaries', async () => {
  const events = [];
  for await (const event of ndjson(body('{"a":', '1}\n\n{"b"', ':"é"}\n{"c":3}'))) events.push(event);
  assert.deepEqual(events, [{ a: 1 }, { b: 'é' }, { c: 3 }]);
});

test('stopping early cancels the response body', async () => {
  let cancelled = false;
  const stream = new ReadableStream<Uint8Array<ArrayBuffer>>({
    start(controller) { controller.enqueue(new TextEncoder().encode('{"a":1}\n')); },
    cancel() { cancelled = true; },
  });
  for await (const event of ndjson(stream)) {
    assert.deepEqual(event, { a: 1 });
    break;
  }
  assert.equal(cancelled, true);
});
