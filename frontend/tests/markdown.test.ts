import assert from 'node:assert/strict';
import { test } from 'node:test';
import { answerMarkdown, escapeMarkdown, type MarkdownAnswer } from '../src/markdown.ts';

const labels: Record<number, string> = { 14: '12', 40: '38' };
const base: MarkdownAnswer = {
  book: 'Python Tricks: The Book',
  question: 'How do dataclasses differ from namedtuples?',
  claims: [
    { text: 'Dataclasses generate __init__ for you.', pages: [40, 14] },
    { text: 'Namedtuples are immutable.', pages: [14] },
  ],
  pageTitle: page => labels[page] ? `page ${labels[page]} (PDF page ${page})` : `PDF page ${page}`,
  section: page => page === 40 ? 'Data Classes' : undefined,
  link: page => `http://127.0.0.1:8000/?book=abc&page=${page}`,
  engine: 'Answered with Ollama (qwen3.5:4b)',
};

test('formats the question, claims, numbered sources and page links', () => {
  assert.equal(answerMarkdown(base), [
    '## How do dataclasses differ from namedtuples?',
    '',
    'From *Python Tricks: The Book*.',
    '',
    'Dataclasses generate \\_\\_init\\_\\_ for you. [1], [2]',
    '',
    'Namedtuples are immutable. [2]',
    '',
    '### Sources',
    '',
    '1. [Page 38 (PDF page 40)](<http://127.0.0.1:8000/?book=abc&page=40>) · Data Classes',
    '2. [Page 12 (PDF page 14)](<http://127.0.0.1:8000/?book=abc&page=14>)',
    '',
    '*Answered with Ollama (qwen3.5:4b)*',
    '',
    '[1]: <http://127.0.0.1:8000/?book=abc&page=40> "Page 38 (PDF page 40)"',
    '[2]: <http://127.0.0.1:8000/?book=abc&page=14> "Page 12 (PDF page 14)"',
    '',
  ].join('\n'));
});

test('names the page a scoped question was asked about', () => {
  const markdown = answerMarkdown({ ...base, page: 7, claims: [{ text: 'Short.', pages: [7] }] });
  assert.match(markdown, /^From \*Python Tricks: The Book\*, about PDF page 7\.$/m);
  assert.match(markdown, /^1\. \[PDF page 7\]\(<[^>]+page=7>\)$/m);
});

test('leaves out the engine line when it is unknown', () => {
  assert.doesNotMatch(answerMarkdown({ ...base, engine: undefined }), /Answered/);
});

test('escapes text so Markdown shows it literally', () => {
  assert.equal(escapeMarkdown('Use *args and [x] <b> | `y`'), 'Use \\*args and \\[x\\] \\<b\\> \\| \\`y\\`');
  assert.equal(escapeMarkdown('# Not a heading'), '\\# Not a heading');
  assert.equal(escapeMarkdown('- not a list'), '\\- not a list');
  assert.equal(escapeMarkdown('1. not a list'), '1\\. not a list');
  assert.equal(escapeMarkdown('  two\n\nlines  '), 'two lines');
  assert.equal(escapeMarkdown('e.g. a C:\\path'), 'e.g. a C:\\\\path');
});

test('a question cannot add headings or links of its own', () => {
  const markdown = answerMarkdown({ ...base, question: 'Why?\n# Injected\n[click](http://evil.example)' });
  assert.equal(markdown.split('\n')[0], '## Why? \\# Injected \\[click\\](http://evil.example)');
  assert.equal(markdown.match(/^#/gm)?.length, 2);
});

test('repeated page citations stay distinct and page labels cannot break reference definitions', () => {
  const markdown = answerMarkdown({
    ...base,
    question: 'Does the label end with #',
    claims: [{ text: 'See both pages.', pages: [40, 40, 14] }],
    pageTitle: page => page === 40 ? 'page "A\\B"\npage 40' : 'PDF page 14',
  });
  assert.equal(markdown.split('\n')[0], '## Does the label end with \\#');
  assert.match(markdown, /^See both pages\. \[1\], \[2\]$/m);
  assert.ok(markdown.includes('"Page \\"A\\\\B\\" page 40"'));
});

test('EPUB answers cite locations whose links open the same location', () => {
  const markdown = answerMarkdown({
    book: 'C Programming',
    question: 'Why are zombie processes dangerous?',
    claims: [{ text: 'They hold process table entries.', pages: [312, 313] }],
    page: 312,
    pageTitle: page => `location ${page}`,
    section: () => 'Zombie Process',
    link: page => `http://127.0.0.1:8000/?book=${'a'.repeat(64)}&page=${page}`,
  });
  assert.match(markdown, /^From \*C Programming\*, about location 312\.$/m);
  assert.match(markdown, /^1\. \[Location 312\]\(<http:\/\/127\.0\.0\.1:8000\/\?book=a{64}&page=312>\) · Zombie Process$/m);
  // Each reference link carries the location back to the app.
  const links = [...markdown.matchAll(/^\[(\d)\]: <([^>]+)> "([^"]+)"$/gm)];
  assert.deepEqual(
    links.map(([, number, url, title]) => [number, new URL(url).searchParams.get('page'), title]),
    [['1', '312', 'Location 312'], ['2', '313', 'Location 313']],
  );
});
