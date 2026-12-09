import assert from 'node:assert/strict';
import { test } from 'node:test';
import { EXCERPT_CHARS, historyRelated, relatedPassages, shortExcerpt } from '../src/related-passages.ts';

const passage = (page: number, excerpt = `Passage on page ${page}.`) => ({ page, section: `Section ${page}`, excerpt });

test('keeps the first three passages in ranking order', () => {
  const found = [passage(9), passage(2), passage(30), passage(4)];
  assert.deepEqual(relatedPassages(found).map(hit => hit.page), [9, 2, 30]);
});

test('shows nothing when retrieval found nothing', () => {
  assert.deepEqual(relatedPassages([]), []);
  assert.deepEqual(relatedPassages(undefined), []);
});

test('skips passages without text', () => {
  assert.deepEqual(relatedPassages([passage(1, '  '), passage(2)]).map(hit => hit.page), [2]);
});

test('keeps anchors so links highlight the whole passage', () => {
  const [hit] = relatedPassages([{ ...passage(5), anchors: ['first', 'second'] }]);
  assert.deepEqual(hit?.anchors, ['first', 'second']);
});

test('leaves short excerpts whole and collapses whitespace', () => {
  assert.equal(shortExcerpt('Lower the TTL\n\n  before a move.'), 'Lower the TTL before a move.');
});

test('shortens long excerpts at a word boundary', () => {
  const text = 'word '.repeat(200);
  const short = shortExcerpt(text);
  assert.ok(short.length <= EXCERPT_CHARS);
  assert.match(short, /^(word )*word…$/);
});

test('cuts a single long word when there is no boundary', () => {
  const short = shortExcerpt('x'.repeat(500), 20);
  assert.equal(short, `${'x'.repeat(19)}…`);
});

test('does not split supplementary Unicode characters', () => {
  assert.equal(shortExcerpt('😀😀😀😀a', 3), '😀😀…');
});

test('saves the first three ranked passages whole with an abstention', () => {
  const long = 'word '.repeat(200).trim();
  const found = [{ ...passage(9, long), anchors: ['a', 'b'] }, passage(2), passage(30), passage(4)];
  const { related } = historyRelated([], found);
  assert.deepEqual(related?.map(hit => hit.page), [9, 2, 30]);
  assert.equal(related?.[0]?.excerpt, long);
  assert.deepEqual(related?.[0]?.anchors, ['a', 'b']);
  assert.equal('anchors' in (related?.[1] ?? {}), false);
});

test('saves no passages with an answer that has claims', () => {
  assert.deepEqual(historyRelated([{ text: 'Answer.', pages: [2] }], [passage(2)]), {});
});

test('saves nothing extra when retrieval found nothing', () => {
  assert.deepEqual(historyRelated([], []), {});
  assert.deepEqual(historyRelated([], undefined), {});
});

test('keeps only the passage fields', () => {
  const { related } = historyRelated([], [{ ...passage(3), score: 0.4 } as ReturnType<typeof passage>]);
  assert.deepEqual(related, [passage(3)]);
});

test('an older history entry without saved passages shows none', () => {
  const older: { related?: ReturnType<typeof passage>[] } = {};
  assert.deepEqual(relatedPassages(older.related), []);
});
