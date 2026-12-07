import assert from 'node:assert/strict';
import { test } from 'node:test';
import { textSpans, uniqueMatch, normalize } from '../src/text-match.ts';

test('maps a passage across text nodes to node offsets', () => {
  // As rendered: a heading, then a paragraph split by an <em>.
  const texts = ['Decorators', 'A decorator ', 'wraps', ' a function to add behaviour.'];
  const [span] = textSpans(texts, ['A decorator wraps a function\n\nto add behaviour.']);
  assert.deepEqual(span, { start: { node: 1, offset: 0 }, end: { node: 3, offset: 29 } });
});

test('ignores spacing, curly quotes and soft hyphens between the two texts', () => {
  const texts = ['It’s “fine”, re­ally.'];
  const [span] = textSpans(texts, ["It's \"fine\", really."]);
  assert.deepEqual(span, { start: { node: 0, offset: 0 }, end: { node: 0, offset: texts[0].length } });
});

test('leaves out passages that are missing or occur twice', () => {
  const texts = ['Repeated text here. Repeated text here.'];
  assert.deepEqual(textSpans(texts, ['Repeated text here.', 'Something else entirely']), []);
});

test('falls back to a unique run of ten words', () => {
  // The search text numbers list items; the rendered list draws its numbers.
  const words = 'one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen';
  const text = normalize(words);
  assert.ok(uniqueMatch(text, `1. ${words}`));
});

test('counts characters outside the basic plane by their code units', () => {
  const texts = ['😀 Emoji then words that follow'];
  const [span] = textSpans(texts, ['then words that follow']);
  assert.deepEqual(span, { start: { node: 0, offset: 9 }, end: { node: 0, offset: 31 } });
});

test('matches list items whose markers the reader draws', () => {
  const texts = ['Handling of orphan processes', 'Handling of zombie processes'];
  const spans = textSpans(texts, ['- Handling of orphan processes\n- Handling of zombie processes']);
  assert.deepEqual(spans, [{ start: { node: 0, offset: 0 }, end: { node: 1, offset: 28 } }]);
  const numbered = textSpans(['First step here', 'Second step here'], ['1. First step here\n2. Second step here']);
  assert.equal(numbered.length, 1);
});
