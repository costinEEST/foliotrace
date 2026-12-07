// Publisher page markers of an EPUB: labels the book gives its print pages or
// its own page boundaries. Foliotrace positions and citations stay in stable
// locations; these labels are only a second way to find a place.

/** A labelled page start: the location and the top-level block it begins at. */
export type PageMarker = { label: string; location: number; block: number };

export type PageLookup =
  | { kind: 'found'; matches: PageMarker[] }
  /** The nearest labels of the same kind (Arabic or Roman), when there are any. */
  | { kind: 'missing'; nearby: PageMarker[] };

/** A label as typed or as printed, compared without case or spacing. */
export function normalizeLabel(text: string): string {
  return text.normalize('NFKC').trim().toLowerCase()
    // "p. 12", "pp.12" or "page 12", but not the "p" of "preface".
    .replace(/^(?:pp?\.\s*|(?:pages?|pp?)\s+)(?=\S)/, '')
    .replace(/\s+/g, ' ');
}

const ROMAN = /^m{0,3}(cm|cd|d?c{0,3})(xc|xl|l?x{0,3})(ix|iv|v?i{0,3})$/;
const ROMAN_VALUES: Record<string, number> = { i: 1, v: 5, x: 10, l: 50, c: 100, d: 500, m: 1000 };

/** The value of a well-formed Roman numeral, such as front matter pages. */
export function romanValue(label: string): number | undefined {
  const text = normalizeLabel(label);
  if (!text || !ROMAN.test(text)) return undefined;
  let total = 0;
  for (let index = 0; index < text.length; index++) {
    const value = ROMAN_VALUES[text[index]];
    const next = ROMAN_VALUES[text[index + 1]] ?? 0;
    total += value < next ? -value : value;
  }
  return total;
}

function numbered(label: string): { kind: 'arabic' | 'roman'; value: number } | undefined {
  const text = normalizeLabel(label);
  if (/^\d{1,6}$/.test(text)) return { kind: 'arabic', value: Number(text) };
  const roman = romanValue(text);
  return roman === undefined ? undefined : { kind: 'roman', value: roman };
}

/**
 * Every marker with the typed label, or the nearest labels around a missing
 * one. A label can repeat, for example when front matter and the body both
 * start at 1, so callers let the reader choose between several matches.
 */
export function findPublisherPage(markers: PageMarker[], query: string): PageLookup {
  const wanted = normalizeLabel(query);
  const matches: PageMarker[] = [];
  for (const marker of markers) {
    if (normalizeLabel(marker.label) !== wanted) continue;
    if (!matches.some(match => match.location === marker.location && match.block === marker.block)) {
      matches.push(marker);
    }
  }
  if (matches.length) return { kind: 'found', matches };
  const target = numbered(wanted);
  if (!target) return { kind: 'missing', nearby: [] };
  let below = -Infinity;
  let above = Infinity;
  const before: PageMarker[] = [];
  const after: PageMarker[] = [];
  for (const marker of markers) {
    const value = numbered(marker.label);
    if (value?.kind !== target.kind) continue;
    if (value.value < target.value && value.value >= below) {
      if (value.value > below) before.length = 0;
      below = value.value;
      before.push(marker);
    }
    if (value.value > target.value && value.value <= above) {
      if (value.value < above) after.length = 0;
      above = value.value;
      after.push(marker);
    }
  }
  return { kind: 'missing', nearby: [...before, ...after] };
}

/**
 * The publisher pages a location shows: the page in effect where it starts,
 * through the last page that begins inside it. Markers are in reading order.
 */
export function publisherPages(markers: PageMarker[], location: number): { first: string; last: string } | undefined {
  let current: PageMarker | undefined;
  let startsHere = false;
  let last: PageMarker | undefined;
  for (const marker of markers) {
    if (marker.location > location) break;
    if (marker.location < location) current = marker;
    else {
      // Several pages can start at one block, such as a long code listing
      // or blank pages; the first of them is the page the location opens on.
      if (marker.block === 0 && !startsHere) [current, startsHere] = [marker, true];
      last = marker;
    }
  }
  const first = current ?? last;
  if (!first) return undefined;
  return { first: first.label, last: (last ?? first).label };
}

/** One destination to offer, with every label that leads there. */
export type PageChoice = { marker: PageMarker; labels: string[] };

/**
 * The destinations a lookup offers, one per place. A missing page's nearest
 * neighbours can start at the same block, and then they are one choice.
 */
export function pageChoices(result: PageLookup): PageChoice[] {
  const markers = result.kind === 'found'
    ? result.matches
    : result.nearby;
  const choices: PageChoice[] = [];
  for (const marker of markers) {
    const same = choices.find(choice => choice.marker.location === marker.location && choice.marker.block === marker.block);
    if (!same) choices.push({ marker, labels: [marker.label] });
    else if (!same.labels.includes(marker.label)) same.labels.push(marker.label);
  }
  return choices;
}
