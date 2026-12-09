export type MarkdownAnswer = {
  /** Book title. */
  book: string;
  question: string;
  claims: { text: string; pages: number[] }[];
  /** The page the question was limited to, or undefined for the whole book. */
  page?: number;
  /** Names a page for readers, such as "page 12 (PDF page 14)" or "PDF page 14". */
  pageTitle: (page: number) => string;
  /** The book section a page belongs to, if the PDF has an outline. */
  section?: (page: number) => string | undefined;
  /** An address that opens the book at a PDF page. */
  link: (page: number) => string;
  /** How the answer was produced, such as "Answered with Ollama (qwen3.5:4b)". */
  engine?: string;
};

/** Escape text so Markdown shows it literally, keeping it readable as plain text. */
export function escapeMarkdown(text: string): string {
  return text
    .replace(/\s+/g, ' ')
    .trim()
    .replace(/[\\`*_[\]<>|~#&]/g, '\\$&')
    // Characters that start a heading, quote, list or rule at the start of a line.
    .replace(/^([+=-])/, '\\$1')
    .replace(/^(\d+)([.)])/, '$1\\$2');
}

function capitalize(text: string) {
  return text.charAt(0).toUpperCase() + text.slice(1);
}

/**
 * Format an answer with numbered citations. Each number links to its PDF page
 * through a reference definition, and a Sources list names every page.
 */
export function answerMarkdown(answer: MarkdownAnswer): string {
  const sources: number[] = [];
  for (const claim of answer.claims) {
    for (const page of claim.pages) if (!sources.includes(page)) sources.push(page);
  }
  const number = (page: number) => sources.indexOf(page) + 1;
  const scope = answer.page === undefined ? '' : `, about ${answer.pageTitle(answer.page)}`;

  const lines = [
    `## ${escapeMarkdown(answer.question)}`,
    '',
    `From *${escapeMarkdown(answer.book)}*${escapeMarkdown(scope)}.`,
    '',
  ];
  for (const claim of answer.claims) {
    // Adjacent brackets are a single full reference link in Markdown.
    const citations = [...new Set(claim.pages)].map(page => `[${number(page)}]`).join(', ');
    lines.push(`${escapeMarkdown(claim.text)}${citations ? ` ${citations}` : ''}`, '');
  }
  if (sources.length) {
    lines.push('### Sources', '');
    for (const [index, page] of sources.entries()) {
      const section = answer.section?.(page);
      lines.push(`${index + 1}. [${escapeMarkdown(capitalize(answer.pageTitle(page)))}](<${answer.link(page)}>)`
        + (section ? ` · ${escapeMarkdown(section)}` : ''));
    }
    lines.push('');
  }
  if (answer.engine) lines.push(`*${escapeMarkdown(answer.engine)}*`, '');
  // Reference definitions make each [n] in the text a link to its page.
  for (const [index, page] of sources.entries()) {
    const title = capitalize(answer.pageTitle(page)).replace(/\s+/g, ' ').replace(/[\\"&]/g, '\\$&');
    lines.push(`[${index + 1}]: <${answer.link(page)}> "${title}"`);
  }
  return `${lines.join('\n').trimEnd()}\n`;
}

export type MarkdownHighlights = {
  /** Book title. */
  book: string;
  /** Saved highlights, already in reading order. */
  highlights: { page: number; block?: number | null; quote: string; note: string }[];
  /** Names a page or location for readers, such as "page 12 (PDF page 14)" or "location 3". */
  pageTitle: (page: number) => string;
  /** The book section a page or location belongs to, if known. */
  section?: (page: number, block?: number) => string | undefined;
  /** An address that opens the book at a page or location, and an EPUB block. */
  link: (page: number, block?: number) => string;
};

/**
 * Escape a note that may span lines. Paragraphs stay paragraphs, and single
 * line breaks become hard breaks, so the note reads as the reader wrote it.
 */
function escapeNote(note: string): string[] {
  return note.trim().split(/\n[ \t]*\n\s*/)
    .map(paragraph => paragraph.split('\n').map(escapeMarkdown).filter(Boolean).join('\\\n'))
    .filter(Boolean);
}

/**
 * Format a book's highlights: each full quote as a block quote under a
 * heading that links to its page or location, then its note, if any.
 */
export function highlightsMarkdown(book: MarkdownHighlights): string {
  const count = book.highlights.length;
  const lines = [
    `# Highlights from *${escapeMarkdown(book.book)}*`,
    '',
    `${count} ${count === 1 ? 'highlight' : 'highlights'}, in reading order.`,
    '',
  ];
  for (const { page, block, quote, note } of book.highlights) {
    const target = block ?? undefined;
    const section = book.section?.(page, target);
    lines.push(
      `## [${escapeMarkdown(capitalize(book.pageTitle(page)))}](<${book.link(page, target)}>)`
        + (section ? ` · ${escapeMarkdown(section)}` : ''),
      '',
      `> ${escapeMarkdown(quote)}`,
      '',
    );
    const [first, ...rest] = escapeNote(note);
    if (first) lines.push(`**Note:** ${first}`, '', ...rest.flatMap(paragraph => [paragraph, '']));
  }
  return `${lines.join('\n').trimEnd()}\n`;
}

/** A download name that fits common filesystem limits, including for Unicode titles. */
export function highlightsFileName(title: string): string {
  const stem = title.replace(/[\p{Cc}/\\:*?"<>|]+/gu, ' ').replace(/\s+/g, ' ').trim()
    .replace(/^[ .]+|[ .]+$/g, '');
  const suffix = ' highlights.md';
  const encoder = new TextEncoder();
  let name = '';
  let bytes = suffix.length;
  for (const character of Array.from(stem).slice(0, 120)) {
    bytes += encoder.encode(character).length;
    if (bytes > 240) break;
    name += character;
  }
  return `${name.trimEnd() || 'Book'}${suffix}`;
}
