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
