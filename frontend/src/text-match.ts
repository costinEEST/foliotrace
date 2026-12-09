// Locating a cited passage in rendered text. Both readers use this: the PDF
// reader against its text layer, the EPUB reader against its text nodes.
// Extracted text and rendered text can differ in spacing, quotes and soft
// hyphens, so both sides are compared without them.

export function normalize(text: string): string {
  return text.normalize('NFKC').toLowerCase()
    .replace(/[‘’]/g, "'")
    .replace(/[“”]/g, '"')
    .replace(/­|\s/g, '');
}

/** The [start, end) of an anchor that occurs exactly once in normalized text. */
export function uniqueMatch(text: string, anchor: string): [number, number] | undefined {
  const clean = anchor.trim().replace(/^…\s*|\s*…$/g, '');
  const words = clean.split(/\s+/);
  const candidates = [clean];
  // Text extractors can disagree across paragraphs. A unique multi-word
  // fragment still locates the passage without guessing from a single keyword.
  for (let start = 0; start + 10 <= words.length; start += 6) {
    candidates.push(words.slice(start, start + 10).join(' '));
  }
  for (const candidate of candidates) {
    const term = normalize(candidate);
    if (term.length < 8) continue;
    const start = text.indexOf(term);
    if (start !== -1 && text.indexOf(term, start + 1) === -1) {
      return [start, start + term.length];
    }
  }
}

/**
 * A saved highlight: the exact text the reader selected, with some of the
 * text before and after it to tell repeated quotes apart.
 */
export type QuoteAnchor = { quote: string; prefix?: string; suffix?: string };
/** A cited passage (a string) or a saved highlight. */
export type Anchor = string | QuoteAnchor;

function sharedEnd(a: string, b: string): number {
  let length = 0;
  while (length < a.length && length < b.length && a[a.length - 1 - length] === b[b.length - 1 - length]) length++;
  return length;
}

function sharedStart(a: string, b: string): number {
  let length = 0;
  while (length < a.length && length < b.length && a[length] === b[length]) length++;
  return length;
}

/**
 * The [start, end) of a saved quote in normalized text: its only occurrence,
 * or else the one whose surrounding text best matches the saved context.
 * Unlike a citation, a short quote counts, since the reader chose it.
 */
export function quoteMatch(text: string, anchor: QuoteAnchor): [number, number] | undefined {
  const term = normalize(anchor.quote);
  if (!term) return;
  const starts: number[] = [];
  for (let start = text.indexOf(term); start !== -1; start = text.indexOf(term, start + 1)) starts.push(start);
  if (starts.length === 1) return [starts[0], starts[0] + term.length];
  if (!starts.length) return;
  const before = normalize(anchor.prefix ?? '');
  const after = normalize(anchor.suffix ?? '');
  const scores = starts.map(start =>
    sharedEnd(text.slice(Math.max(0, start - before.length), start), before)
    + sharedStart(text.slice(start + term.length, start + term.length + after.length), after));
  const best = Math.max(...scores);
  if (best > 0 && scores.indexOf(best) === scores.lastIndexOf(best)) {
    const start = starts[scores.indexOf(best)];
    return [start, start + term.length];
  }
}

/** Where a citation or a saved highlight is in normalized text, if it is placed exactly once. */
export function anchorMatch(text: string, anchor: Anchor): [number, number] | undefined {
  return typeof anchor === 'string' ? uniqueMatch(text, anchor) : quoteMatch(text, anchor);
}

/** A position in one of several text nodes, as an index into the list. */
export type TextPoint = { node: number; offset: number };
export type TextSpan = { start: TextPoint; end: TextPoint };

/**
 * The spans of text nodes covered by each anchor found exactly once in their
 * joined text. Anchors that are missing or ambiguous are left out, so the
 * caller can fall back to showing the whole location.
 */
export function textSpans(texts: string[], anchors: readonly Anchor[]): TextSpan[] {
  let joined = '';
  const starts: TextPoint[] = [];
  const ends: TextPoint[] = [];
  texts.forEach((text, node) => {
    let offset = 0;
    for (const char of text) {
      const part = normalize(char);
      for (let index = 0; index < part.length; index++) {
        starts.push({ node, offset });
        ends.push({ node, offset: offset + char.length });
      }
      joined += part;
      offset += char.length;
    }
  });
  const spans: TextSpan[] = [];
  for (const anchor of anchors) {
    // Search text writes list items as "- item" or "1. item"; a rendered
    // list draws those markers itself, so they aren't in the text nodes.
    const match = typeof anchor !== 'string' ? quoteMatch(joined, anchor) : uniqueMatch(joined, anchor)
      ?? uniqueMatch(joined, anchor.replace(/^[ \t]*(?:[-•]|\d+[.)])[ \t]+/gm, ''));
    if (match) spans.push({ start: starts[match[0]], end: ends[match[1] - 1] });
  }
  return spans;
}
