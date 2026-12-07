import assert from 'node:assert/strict';
import { test } from 'node:test';
import { anchorId, headingTag, parseLocation, resourceUrl, safeUrl } from '../src/epub-content.ts';

const BOOK = 'a'.repeat(64);

test('keeps every allowed block shape intact', () => {
  const blocks = [
    { type: 'heading', level: 1, content: [{ text: 'Title' }] },
    {
      type: 'paragraph',
      content: [
        { text: 'See ' },
        { text: 'two', link: { location: 2, block: 0 } },
        { text: ' and ', marks: ['em', 'strong'] },
        { text: 'the web', url: 'https://example.com/' },
        { break: true },
        { image: 'r1', alt: 'icon' },
      ],
    },
    { type: 'code', text: 'int main()\n{\n    return 0;\n}' },
    { type: 'list', ordered: true, start: 3, labels: ['a.', 'b.'], items: [[{ type: 'paragraph', content: [{ text: 'x' }] }], []] },
    { type: 'quote', blocks: [{ type: 'paragraph', content: [{ text: 'q' }] }] },
    { type: 'table', caption: [{ text: 'Sizes' }], rows: [[{ header: true, content: [{ text: 'Name' }] }]] },
    { type: 'figure', blocks: [{ type: 'image', resource: 'r1', alt: 'Diagram' }], caption: [{ text: 'Figure 1' }] },
    { type: 'rule' },
  ];
  const parsed = parseLocation(
    { location: 1, linear: true, blocks, resources: { r1: { width: 5, height: 7 } } },
    2,
  );
  assert.deepEqual(parsed.blocks, blocks);
  assert.deepEqual(parsed.resources, { r1: { width: 5, height: 7 } });
});

test('drops unknown blocks, fields, marks, links and URLs', () => {
  const parsed = parseLocation({
    location: 1,
    linear: false,
    block_indices: [0, 2, 3, 5, 6, 8],
    resources: { r1: { width: 1, height: 1 }, '../x': { width: 1, height: 1 }, r2: { width: 0, height: 1 } },
    blocks: [
      { type: 'script', text: 'alert(1)' },
      {
        type: 'paragraph',
        onclick: 'steal()',
        class: 'x',
        content: [
          { text: 'a', url: 'javascript:alert(1)' },
          { text: 'b', url: 'data:text/html,<script>' },
          { text: 'c', link: { location: 9, block: 0 } },
          { text: 'd', link: { location: '1', block: 0 } },
          { text: 'e', marks: ['em', 'blink', 'em'] },
          { text: 'f', html: '<b>x</b>' },
          { image: 'r2' },
          { image: '../x' },
          { break: 'yes' },
          'loose',
        ],
      },
      { type: 'image', resource: 'r9', alt: '' },
      { type: 'heading', level: 99, content: [{ text: 'H' }] },
      { type: 'list', ordered: false, start: 4, labels: ['a.'], items: [[], []] },
      { type: 'code', text: 5 },
    ],
  }, 2);
  assert.equal(parsed.linear, false);
  assert.deepEqual(parsed.blockIndices, [2, 5, 6]);
  assert.deepEqual(Object.keys(parsed.resources), ['r1']);
  assert.deepEqual(parsed.blocks, [
    {
      type: 'paragraph',
      content: [{ text: 'a' }, { text: 'b' }, { text: 'c' }, { text: 'd' }, { text: 'e', marks: ['em'] }, { text: 'f' }],
    },
    { type: 'heading', level: 2, content: [{ text: 'H' }] },
    { type: 'list', ordered: false, items: [[], []] },
  ]);
});

test('refuses a response for another location range', () => {
  assert.throws(() => parseLocation({ location: 3, blocks: [] }, 2));
  assert.throws(() => parseLocation(null, 2));
  assert.throws(() => parseLocation(
    { location: 1, blocks: [{ type: 'rule' }, { type: 'rule' }], block_indices: [1, 1] }, 2,
  ));
});

test('accepts only http, https and mailto URLs', () => {
  assert.equal(safeUrl('https://example.com/a b'), 'https://example.com/a%20b');
  assert.equal(safeUrl('mailto:someone@example.com'), 'mailto:someone@example.com');
  for (const url of ['javascript:alert(1)', 'data:text/html,x', 'file:///etc/passwd', '/relative', 'http://', 5]) {
    assert.equal(safeUrl(url), undefined, String(url));
  }
});

test('namespaces anchors and builds resource URLs from checked parts only', () => {
  assert.equal(anchorId(12, 3), 'epub-l12-b3');
  assert.equal(resourceUrl(BOOK, 'r12'), `/api/books/${BOOK}/epub/resources/r12`);
  assert.throws(() => resourceUrl(BOOK, '../r1'));
  assert.throws(() => resourceUrl('not-a-book', 'r1'));
});

test('book headings sit below the reader title', () => {
  assert.deepEqual([1, 2, 3, 4, 5, 6].map(headingTag), ['h3', 'h3', 'h4', 'h5', 'h6', 'h6']);
});
