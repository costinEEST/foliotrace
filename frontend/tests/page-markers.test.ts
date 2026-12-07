import assert from 'node:assert/strict';
import { test } from 'node:test';
import { findPublisherPage, normalizeLabel, pageChoices, publisherPages, romanValue, type PageMarker } from '../src/page-markers.ts';

// Front matter in Roman numerals, a body that restarts at 1, a gap at 4,
// a label used twice and two pages starting inside location 5.
const markers: PageMarker[] = [
  { label: 'i', location: 1, block: 0 },
  { label: 'ii', location: 1, block: 3 },
  { label: 'xiv', location: 2, block: 0 },
  { label: '1', location: 3, block: 0 },
  { label: '2', location: 3, block: 5 },
  { label: '3', location: 4, block: 2 },
  { label: '5', location: 5, block: 1 },
  { label: '6', location: 5, block: 4 },
  { label: 'Plate 1', location: 6, block: 0 },
  { label: '1', location: 9, block: 2 },
];

test('labels compare without case, spacing or a page prefix', () => {
  assert.equal(normalizeLabel('  XIV '), 'xiv');
  assert.equal(normalizeLabel('p. 12'), '12');
  assert.equal(normalizeLabel('pp.12'), '12');
  assert.equal(normalizeLabel('Page  7'), '7');
  assert.equal(normalizeLabel('preface'), 'preface');
  assert.equal(normalizeLabel('Plate   1'), 'plate 1');
});

test('reads well-formed Roman numerals only', () => {
  assert.deepEqual(['i', 'iv', 'XIV', 'xl', 'mcmxcix'].map(romanValue), [1, 4, 14, 40, 1999]);
  assert.deepEqual(['iiii', 'vx', 'il', '', '12'].map(romanValue), [undefined, undefined, undefined, undefined, undefined]);
});

test('finds a page at its exact block, whatever the case', () => {
  assert.deepEqual(findPublisherPage(markers, 'II'), { kind: 'found', matches: [markers[1]] });
  assert.deepEqual(findPublisherPage(markers, 'p. 6'), { kind: 'found', matches: [markers[7]] });
  assert.deepEqual(findPublisherPage(markers, 'plate 1'), { kind: 'found', matches: [markers[8]] });
});

test('offers every destination of a repeated label', () => {
  assert.deepEqual(findPublisherPage(markers, '1'), { kind: 'found', matches: [markers[3], markers[9]] });
  // The same place listed twice is one destination.
  const twice = [...markers, { label: '2', location: 3, block: 5 }];
  assert.deepEqual(findPublisherPage(twice, '2'), { kind: 'found', matches: [markers[4]] });
});

test('a missing page offers the nearest pages of the same numbering', () => {
  assert.deepEqual(findPublisherPage(markers, '4'), { kind: 'missing', nearby: [markers[5], markers[6]] });
  assert.deepEqual(findPublisherPage(markers, 'v'), { kind: 'missing', nearby: [markers[1], markers[2]] });
  assert.deepEqual(findPublisherPage(markers, '900'), { kind: 'missing', nearby: [markers[7]] });
  assert.deepEqual(findPublisherPage(markers, 'index'), { kind: 'missing', nearby: [] });
});

test('names the publisher pages a location shows', () => {
  assert.deepEqual(publisherPages(markers, 1), { first: 'i', last: 'ii' });
  assert.deepEqual(publisherPages(markers, 3), { first: '1', last: '2' });
  // Location 4 starts on page 2 and page 3 begins inside it.
  assert.deepEqual(publisherPages(markers, 4), { first: '2', last: '3' });
  assert.deepEqual(publisherPages(markers, 7), { first: 'Plate 1', last: 'Plate 1' });
  // Pages 214 to 216 all start at the first block of one location.
  const shared = [213, 214, 215, 216].map((page, index) => ({ label: String(page), location: index ? 195 : 194, block: index ? 0 : 3 }));
  assert.deepEqual(publisherPages(shared, 195), { first: '214', last: '216' });
  assert.equal(publisherPages([{ label: '9', location: 4, block: 2 }], 2), undefined);
  assert.deepEqual(publisherPages([{ label: '9', location: 4, block: 2 }], 4), { first: '9', last: '9' });
});

test('neighbours that start at the same block are one choice', () => {
  // In the C book, page 64 is missing and pages 63 and 65 share a block.
  const shared: PageMarker[] = [
    { label: '62', location: 81, block: 4 },
    { label: '63', location: 82, block: 0 },
    { label: '65', location: 82, block: 0 },
  ];
  assert.deepEqual(pageChoices(findPublisherPage(shared, '64')), [{ marker: shared[1], labels: ['63', '65'] }]);
  assert.deepEqual(pageChoices(findPublisherPage(markers, '1')).map(choice => choice.labels), [['1'], ['1']]);
  assert.deepEqual(pageChoices(findPublisherPage(markers, 'index')), []);
});

test('a missing page offers all destinations of a repeated neighbour', () => {
  const repeated = { label: '3', location: 9, block: 5 };
  assert.deepEqual(findPublisherPage([...markers, repeated], '4'), {
    kind: 'missing', nearby: [markers[5], repeated, markers[6]],
  });
});
