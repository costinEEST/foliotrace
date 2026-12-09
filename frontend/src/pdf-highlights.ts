import { Util, type PDFPageProxy, type PageViewport } from 'pdfjs-dist';
import { anchorMatch, normalize, type Anchor } from './text-match';

type TextContent = Awaited<ReturnType<PDFPageProxy['getTextContent']>>;

export type PassageHighlight = {
  left: number;
  top: number;
  width: number;
  height: number;
  angle: number;
};

export type OcrWord = [text: string, left: number, top: number, width: number, height: number];

export function ocrHighlights(words: OcrWord[], anchors: readonly Anchor[]): PassageHighlight[] {
  const tokens = (text: string) => text.normalize('NFKC').toLowerCase().match(/[\p{L}\p{M}\p{N}]+/gu) ?? [];
  const positions = words.flatMap((word) => tokens(word[0]).map(token => ({ token, word })));
  /** Where the only run of these tokens starts, or -1. */
  const uniqueRun = (query: string[]) => {
    let start = -1;
    for (let index = 0; index <= positions.length - query.length; index++) {
      if (!query.every((token, offset) => token === positions[index + offset].token)) continue;
      if (start !== -1) return -1;
      start = index;
    }
    return start;
  };
  const selected = new Set<OcrWord>();
  for (const anchor of anchors) {
    const query = tokens(typeof anchor === 'string' ? anchor : anchor.quote);
    if (!query.length) continue;
    let start = uniqueRun(query);
    if (start === -1 && typeof anchor !== 'string') {
      // A repeated quote: place it by up to three words on each side.
      const before = tokens(anchor.prefix ?? '').slice(-3);
      const after = tokens(anchor.suffix ?? '').slice(0, 3);
      if (before.length || after.length) {
        const run = uniqueRun([...before, ...query, ...after]);
        if (run !== -1) start = run + before.length;
      }
    }
    if (start === -1) continue;
    for (const { word } of positions.slice(start, start + query.length)) selected.add(word);
  }
  return [...selected].map(([, left, top, width, height]) => ({
    left: left * 100, top: top * 100, width: width * 100, height: height * 100, angle: 0,
  }));
}

export function passageHighlights(
  content: TextContent, viewport: PageViewport, anchors: readonly Anchor[],
): PassageHighlight[] {
  let text = '';
  const spans = content.items.flatMap((item) => {
    if (!('str' in item)) return [];
    const start = text.length;
    text += normalize(item.str);
    return start === text.length ? [] : [{ start, end: text.length, item }];
  });
  const matches = anchors.map(anchor => anchorMatch(text, anchor)).filter(match => match !== undefined);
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
