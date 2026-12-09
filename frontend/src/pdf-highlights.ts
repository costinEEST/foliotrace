import { Util, type PDFPageProxy, type PageViewport } from 'pdfjs-dist';
import type { PassageHighlight } from './ocr-highlights';
import { anchorMatch, normalize, type Anchor } from './text-match';

export { ocrHighlights, type OcrWord, type PassageHighlight } from './ocr-highlights';

type TextContent = Awaited<ReturnType<PDFPageProxy['getTextContent']>>;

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
