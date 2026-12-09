import assert from 'node:assert/strict';
import { test } from 'node:test';
import { answerMarkdown, escapeMarkdown, highlightsFileName, highlightsMarkdown, type MarkdownAnswer } from '../src/markdown.ts';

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

const pdfHighlights = {
  book: 'Python *Tricks*',
  pageTitle: (page: number) => labels[page] ? `page ${labels[page]} (PDF page ${page})` : `PDF page ${page}`,
  section: (page: number) => page === 40 ? 'Data [Classes]' : undefined,
  link: (page: number, block?: number) => `http://127.0.0.1:8000/?book=abc&page=${page}${block === undefined ? '' : `&block=${block}`}`,
};

test('exports highlights with full quotes, notes and page links in the given order', () => {
  const markdown = highlightsMarkdown({
    ...pdfHighlights,
    highlights: [
      { page: 14, block: null, quote: 'Use `__slots__` to *save* memory', note: '' },
      { page: 40, block: null, quote: '# Not a heading\n> nor a quote', note: 'Compare with [chapter 2](http://x).\n- not a list\n\n1. Second paragraph <b>' },
    ],
  });
  assert.equal(markdown, [
    '# Highlights from *Python \\*Tricks\\**',
    '',
    '2 highlights, in reading order.',
    '',
    '## [Page 12 (PDF page 14)](<http://127.0.0.1:8000/?book=abc&page=14>)',
    '',
    '> Use \\`\\_\\_slots\\_\\_\\` to \\*save\\* memory',
    '',
    '## [Page 38 (PDF page 40)](<http://127.0.0.1:8000/?book=abc&page=40>) · Data \\[Classes\\]',
    '',
    '> \\# Not a heading \\> nor a quote',
    '',
    '**Note:** Compare with \\[chapter 2\\](http://x).\\',
    '\\- not a list',
    '',
    '1\\. Second paragraph \\<b\\>',
    '',
  ].join('\n'));
});

test('links EPUB highlights to their location and saved block', () => {
  const markdown = highlightsMarkdown({
    book: 'An EPUB',
    pageTitle: page => `location ${page}`,
    link: (page, block) => `http://127.0.0.1:8000/?book=e&page=${page}${block === undefined ? '' : `&block=${block}`}`,
    highlights: [
      { page: 2, block: 3, quote: 'With a block', note: '  ' },
      { page: 5, quote: 'Without one', note: 'Short note' },
    ],
  });
  assert.match(markdown, /^## \[Location 2\]\(<http:\/\/127\.0\.0\.1:8000\/\?book=e&page=2&block=3>\)$/m);
  assert.match(markdown, /^## \[Location 5\]\(<http:\/\/127\.0\.0\.1:8000\/\?book=e&page=5>\)$/m);
  assert.doesNotMatch(markdown.split('## [Location 5]')[0], /Note:/);
  assert.match(markdown, /^\*\*Note:\*\* Short note$/m);
  assert.match(markdown, /^2 highlights, in reading order\.$/m);
});

test('names the download after the book, without characters file systems refuse', () => {
  assert.equal(highlightsFileName('Python: Tricks / The "Book"'), 'Python Tricks The Book highlights.md');
  assert.equal(highlightsFileName(' ... '), 'Book highlights.md');
  assert.equal(highlightsFileName('x'.repeat(200)), `${'x'.repeat(120)} highlights.md`);
  assert.equal(highlightsFileName('📚'.repeat(120)), `${'📚'.repeat(56)} highlights.md`);
});
