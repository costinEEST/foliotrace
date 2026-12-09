import assert from 'node:assert/strict';
import { test } from 'node:test';
import { blockFromId, highlightAnchor, inReadingOrder, matchSnippet, quoteContext, withHighlight } from '../src/highlights.ts';
import { anchorMatch, normalize, quoteMatch, textSpans } from '../src/text-match.ts';

test('captures a selection across text nodes with its context', () => {
  const texts = ['Chapter one\n', 'A decorator ', 'wraps', ' a function.  Then it returns.'];
  const anchor = quoteContext(texts, { node: 1, offset: 2 }, { node: 3, offset: 11 }, 8);
  assert.deepEqual(anchor, { quote: 'decorator wraps a function', prefix: 'r one A ', suffix: '. Then i' });
});

test('ignores a selection of only whitespace', () => {
  assert.equal(quoteContext(['a   b'], { node: 0, offset: 1 }, { node: 0, offset: 4 }), undefined);
});

test('keeps characters outside the basic plane whole in the context', () => {
  const anchor = quoteContext(['😀😀 x'], { node: 0, offset: 5 }, { node: 0, offset: 6 }, 2);
  assert.equal(anchor?.prefix, '😀 ');
});

test('places a quote that occurs once, however short', () => {
  const text = normalize('Use pip. Then run it.');
  assert.deepEqual(quoteMatch(text, { quote: 'pip' }), [3, 6]);
});

test('tells a repeated quote apart by the text around it', () => {
  const raw = 'The cat sat. A dog sat. The cat ran.';
  const text = normalize(raw);
  const second = { quote: 'The cat', prefix: 'A dog sat. ', suffix: ' ran.' };
  const [start, end] = quoteMatch(text, second)!;
  assert.equal(text.slice(start, end), 'thecat');
  assert.equal(start, text.lastIndexOf('thecat'));
  assert.deepEqual(quoteMatch(text, { quote: 'The cat', prefix: '', suffix: ' sat.' }), [0, 6]);
});

test('gives up on a repeated quote whose context does not decide', () => {
  const text = normalize('Same here. Same here.');
  assert.equal(quoteMatch(text, { quote: 'Same here.' }), undefined);
  assert.equal(quoteMatch(text, { quote: 'Same', prefix: 'Other', suffix: 'Other' }), undefined);
});

test('does not highlight a fragment when the full saved quote is missing', () => {
  const words = 'one two three four five six seven eight nine ten eleven twelve';
  const text = normalize(`${words} thirteen`);
  assert.equal(quoteMatch(text, { quote: `${words} fourteen` }), undefined);
  assert.ok(anchorMatch(text, `${words} fourteen`));
  assert.equal(quoteMatch(text, { quote: 'missing words' }), undefined);
});

test('citations keep their own rules beside saved quotes', () => {
  const text = normalize('Use pip. Then run it.');
  // A citation needs eight characters; a saved quote doesn't.
  assert.equal(anchorMatch(text, 'pip'), undefined);
  assert.ok(anchorMatch(text, { quote: 'pip' }));
});

test('maps a saved quote to text node spans', () => {
  const texts = ['The cat sat. ', 'The cat ran.'];
  const [span] = textSpans(texts, [{ quote: 'The cat', prefix: 'sat. ', suffix: ' ran' }]);
  assert.deepEqual(span, { start: { node: 1, offset: 0 }, end: { node: 1, offset: 7 } });
});

test('keeps highlights in reading order as they are added and edited', () => {
  const list = inReadingOrder([{ id: 3, page: 9 }, { id: 1, page: 2 }, { id: 2, page: 2 }]);
  assert.deepEqual(list.map(entry => entry.id), [1, 2, 3]);
  const added = withHighlight(list, { id: 4, page: 5 });
  assert.deepEqual(added.map(entry => entry.id), [1, 2, 4, 3]);
  const edited = withHighlight(added, { id: 2, page: 2, note: 'x' } as { id: number; page: number });
  assert.deepEqual(edited.map(entry => entry.id), [1, 2, 4, 3]);
});

test('reads the anchor and EPUB block of a saved highlight', () => {
  assert.deepEqual(highlightAnchor({ quote: 'q', prefix: 'p', suffix: 's' }), { quote: 'q', prefix: 'p', suffix: 's' });
  assert.equal(blockFromId('epub-l12-b3'), 3);
  assert.equal(blockFromId('chapter-1'), undefined);
  assert.equal(blockFromId(undefined), undefined);
});

const joined = (parts: { text: string; mark: boolean }[]) =>
  parts.map(part => part.mark ? `[${part.text}]` : part.text).join('');

test('marks the query in a short text, ignoring case, spacing and quote style', () => {
  assert.equal(joined(matchSnippet('Use “Closures”   to keep\nstate.', '"closures" to KEEP')), 'Use [“Closures” to keep] state.');
});

test('shows text around a match deep inside a long note, cut at words', () => {
  const words = Array.from({ length: 80 }, (_, index) => `word${index}`);
  words[50] = 'needle';
  const snippet = joined(matchSnippet(words.join(' '), 'needle', 60));
  assert.match(snippet, /^…word\d+ .*\[needle\].* word\d+…$/);
  assert.ok(snippet.length <= 70, snippet);
});

test('shows the start of a text the query is not in', () => {
  assert.equal(joined(matchSnippet('alpha beta gamma delta', 'zeta', 12)), 'alpha beta…');
  assert.equal(joined(matchSnippet('alpha beta', '   ')), 'alpha beta');
});

test('treats the query as plain text, not a pattern', () => {
  assert.equal(joined(matchSnippet('Call f(x) or f.x*', 'f.x*')), 'Call f(x) or [f.x*]');
});

test('marks matches across soft hyphens', () => {
  assert.equal(joined(matchSnippet('Use a deco\u00adrator.', 'deco\u00adrator')), 'Use a [decorator].');
});
