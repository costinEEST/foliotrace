// Highlights the reader saves from selected text. Each keeps the quote, the
// physical PDF page or EPUB location, and some text on either side so the
// reader can place it again even when the quote occurs more than once.
import type { QuoteAnchor, TextPoint } from './text-match.ts';

export type SavedHighlight = {
  id: number;
  page: number;
  quote: string;
  prefix: string;
  suffix: string;
  note: string;
  /** The EPUB block the quote starts in; null for PDFs. */
  block: number | null;
  created: string;
};

/** What the server accepts, counted in Unicode characters as it counts them. */
export const MAX_QUOTE = 2000;
export const MAX_NOTE = 5000;
export const CONTEXT_CHARS = 80;

const collapse = (text: string) => text.replace(/\s+/g, ' ');

/**
 * The selected text between two points in a list of text nodes, with up to
 * `chars` characters of context before and after it. Undefined when only
 * whitespace is selected.
 */
export function quoteContext(texts: readonly string[], start: TextPoint, end: TextPoint, chars = CONTEXT_CHARS): QuoteAnchor | undefined {
  const offset = (point: TextPoint) =>
    texts.slice(0, point.node).reduce((sum, text) => sum + text.length, 0) + point.offset;
  const joined = texts.join('');
  const from = offset(start);
  const to = offset(end);
  const quote = collapse(joined.slice(from, to)).trim();
  if (!quote) return;
  const before = Array.from(collapse(joined.slice(0, from)).trimStart());
  const after = Array.from(collapse(joined.slice(to)).trimEnd());
  return {
    quote,
    prefix: before.slice(Math.max(0, before.length - chars)).join(''),
    suffix: after.slice(0, chars).join(''),
  };
}

/** How the readers look for a saved highlight. */
export function highlightAnchor({ quote, prefix, suffix }: Pick<SavedHighlight, 'quote' | 'prefix' | 'suffix'>): QuoteAnchor {
  return { quote, prefix, suffix };
}

/** The list in reading order: by page or location, then oldest first. */
export function inReadingOrder<T extends Pick<SavedHighlight, 'id' | 'page'>>(highlights: readonly T[]): T[] {
  return [...highlights].sort((a, b) => a.page - b.page || a.id - b.id);
}

/** Replace one highlight in the list, or add it, keeping reading order. */
export function withHighlight<T extends Pick<SavedHighlight, 'id' | 'page'>>(highlights: readonly T[], highlight: T): T[] {
  return inReadingOrder([...highlights.filter(entry => entry.id !== highlight.id), highlight]);
}

/** The EPUB block number in an element id written by anchorId(). */
export function blockFromId(id: string | undefined): number | undefined {
  const match = /^epub-l\d+-b(\d+)$/.exec(id ?? '');
  return match ? Number(match[1]) : undefined;
}

/** One result of searching saved highlights and notes across the library. */
export type HighlightHit = Pick<SavedHighlight, 'id' | 'page' | 'block' | 'quote' | 'prefix' | 'suffix' | 'note'> & {
  book_id: string;
  title: string;
  format: 'pdf' | 'epub';
  /** The printed page label of a PDF page, if it has one. */
  label: string | null;
  matched: ('quote' | 'note')[];
};

export type SnippetPart = { text: string; mark: boolean };

/** A pattern for the query as the server matches it: any case, any spacing, straight or curly quotes. */
function queryPattern(query: string): RegExp | undefined {
  const words = query.normalize('NFKC').replaceAll('\u00ad', '').trim().split(/\s+/).filter(Boolean);
  if (!words.length) return;
  const escaped = words.map(word => word.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')
    .replace(/['‘’]/g, '[\'‘’]').replace(/["“”]/g, '["“”]'));
  return new RegExp(escaped.join('\\s+'), 'iu');
}

/**
 * About `chars` characters of `text` around the first match of `query`, cut
 * at word boundaries, with the match marked. Without a match, the start of
 * the text.
 */
export function matchSnippet(text: string, query: string, chars = 160): SnippetPart[] {
  const clean = text.normalize('NFKC').replaceAll('\u00ad', '').replace(/\s+/g, ' ').trim();
  const match = queryPattern(query)?.exec(clean);
  let start = 0;
  let end = Math.min(clean.length, chars);
  if (match) {
    const room = Math.max(0, chars - match[0].length);
    start = Math.max(0, match.index - Math.floor(room / 3));
    end = Math.min(clean.length, Math.max(match.index + match[0].length, start + chars));
  }
  // Cut at spaces, but never inside the match.
  if (start > 0) {
    const space = clean.indexOf(' ', start);
    if (space !== -1 && (!match || space < match.index)) start = space + 1;
  }
  if (end < clean.length) {
    const space = clean.lastIndexOf(' ', end);
    if (space > start && (!match || space >= match.index + match[0].length)) end = space;
  }
  const before = start > 0 ? '…' : '';
  const after = end < clean.length ? '…' : '';
  if (!match) return [{ text: `${clean.slice(start, end)}${after}`, mark: false }];
  const parts = [
    { text: `${before}${clean.slice(start, match.index)}`, mark: false },
    { text: match[0], mark: true },
    { text: `${clean.slice(match.index + match[0].length, end)}${after}`, mark: false },
  ];
  return parts.filter(part => part.text);
}
