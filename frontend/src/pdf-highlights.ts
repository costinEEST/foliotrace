import { Util, type PDFPageProxy, type PageViewport } from 'pdfjs-dist';

type TextContent = Awaited<ReturnType<PDFPageProxy['getTextContent']>>;

export type PassageHighlight = {
  left: number;
  top: number;
  width: number;
  height: number;
  angle: number;
};

export type OcrWord = [text: string, left: number, top: number, width: number, height: number];

export function ocrHighlights(words: OcrWord[], anchors: string[]): PassageHighlight[] {
  const tokens = (text: string) => text.normalize('NFKC').toLowerCase().match(/[\p{L}\p{M}\p{N}]+/gu) ?? [];
  const positions = words.flatMap((word) => tokens(word[0]).map(token => ({ token, word })));
  const selected = new Set<OcrWord>();
  for (const anchor of anchors) {
    const query = tokens(anchor);
    if (!query.length) continue;
    let start = -1;
    for (let index = 0; index <= positions.length - query.length; index++) {
      if (!query.every((token, offset) => token === positions[index + offset].token)) continue;
      if (start !== -1) {
        start = -1;
        break;
      }
      start = index;
    }
    if (start === -1) continue;
    for (const { word } of positions.slice(start, start + query.length)) selected.add(word);
  }
  return [...selected].map(([, left, top, width, height]) => ({
    left: left * 100, top: top * 100, width: width * 100, height: height * 100, angle: 0,
  }));
}

function normalize(text: string): string {
  return text.normalize('NFKC').toLowerCase()
    .replace(/[‘’]/g, "'")
    .replace(/[“”]/g, '"')
    .replace(/\u00ad|\s/g, '');
}

function uniqueMatch(text: string, anchor: string): [number, number] | undefined {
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

export function passageHighlights(
  content: TextContent, viewport: PageViewport, anchors: string[],
): PassageHighlight[] {
  let text = '';
  const spans = content.items.flatMap((item) => {
    if (!('str' in item)) return [];
    const start = text.length;
    text += normalize(item.str);
    return start === text.length ? [] : [{ start, end: text.length, item }];
  });
  const matches = anchors.map(anchor => uniqueMatch(text, anchor)).filter(match => match !== undefined);
  return spans.flatMap(({ start, end, item }) => {
    if (!matches.some(([from, to]) => from < end && to > start)) return [];
    const style = content.styles[item.fontName];
    if (style?.vertical || item.width <= 0) return [];
    const [a, b, c, d, x, y] = Util.transform(viewport.transform, item.transform);
    const angle = Math.atan2(b, a);
    const height = Math.hypot(c, d);
    const ascent = height * (style?.ascent ?? (style?.descent === undefined ? 0.8 : 1 + style.descent));
    return [{
      left: 100 * (x + ascent * Math.sin(angle)) / viewport.width,
      top: 100 * (y - ascent * Math.cos(angle)) / viewport.height,
      width: 100 * item.width * viewport.scale / viewport.width,
      height: 100 * height / viewport.height,
      angle,
    }];
  });
}
