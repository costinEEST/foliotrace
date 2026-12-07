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

/** A position in one of several text nodes, as an index into the list. */
export type TextPoint = { node: number; offset: number };
export type TextSpan = { start: TextPoint; end: TextPoint };

/**
 * The spans of text nodes covered by each anchor found exactly once in their
 * joined text. Anchors that are missing or ambiguous are left out, so the
 * caller can fall back to showing the whole location.
 */
export function textSpans(texts: string[], anchors: string[]): TextSpan[] {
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
    const match = uniqueMatch(joined, anchor)
      ?? uniqueMatch(joined, anchor.replace(/^[ \t]*(?:[-•]|\d+[.)])[ \t]+/gm, ''));
    if (match) spans.push({ start: starts[match[0]], end: ends[match[1] - 1] });
  }
  return spans;
}
