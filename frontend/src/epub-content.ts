// EPUB locations as the reader receives them. The server already rebuilds
// every location through an allowlist (backend/epub_content.py); this module
// checks the response again, so EpubBlocks.svelte only ever sees these
// shapes. Nothing here produces HTML: the component renders text nodes and
// fixed elements, and every id and URL it uses comes from the helpers below.

export type Mark = 'em' | 'strong' | 'code' | 'sup' | 'sub';
export type LinkTarget = { location: number; block: number };
export type TextRun = { text: string; marks?: Mark[]; link?: LinkTarget; url?: string };
export type Run = TextRun | { break: true } | { image: string; alt: string };
export type Cell = { header: boolean; content: Run[] };
export type Block =
  | { type: 'heading'; level: number; content: Run[] }
  | { type: 'paragraph'; content: Run[] }
  | { type: 'code'; text: string }
  | { type: 'list'; ordered: boolean; start?: number; labels?: string[]; items: Block[][] }
  | { type: 'quote'; blocks: Block[] }
  | { type: 'table'; caption?: Run[]; rows: Cell[][] }
  | { type: 'figure'; blocks: Block[]; caption?: Run[] }
  | { type: 'image'; resource: string; alt: string }
  | { type: 'rule' };
export type ImageSize = { width: number; height: number };
export type EpubLocation = {
  location: number;
  linear: boolean;
  blocks: Block[];
  blockIndices: number[];
  resources: Record<string, ImageSize>;
};

const MARKS = new Set<Mark>(['em', 'strong', 'code', 'sup', 'sub']);
const RESOURCE_ID = /^r[1-9][0-9]{0,6}$/;
const MAX_DEPTH = 64;
const MAX_LABEL = 16;

type Json = Record<string, unknown>;
const isObject = (value: unknown): value is Json =>
  typeof value === 'object' && value !== null && !Array.isArray(value);
const isInt = (value: unknown, low: number, high: number): value is number =>
  Number.isSafeInteger(value) && (value as number) >= low && (value as number) <= high;

/** An http, https or mailto URL as a normalized string, or undefined. */
export function safeUrl(value: unknown): string | undefined {
  if (typeof value !== 'string') return undefined;
  let url: URL;
  try {
    url = new URL(value);
  } catch {
    return undefined;
  }
  if ((url.protocol === 'http:' || url.protocol === 'https:') && url.hostname) return url.href;
  if (url.protocol === 'mailto:' && url.pathname) return url.href;
  return undefined;
}

/**
 * The DOM id of a top-level block. Book ids never reach the page; links
 * and Contents use these, so book content cannot collide with app ids.
 */
export function anchorId(location: number, block: number): string {
  return `epub-l${location}-b${block}`;
}

export function resourceUrl(bookId: string, resource: string): string {
  if (!/^[a-f0-9]{64}$/.test(bookId) || !RESOURCE_ID.test(resource)) {
    throw new Error('Invalid EPUB resource.');
  }
  return `/api/books/${bookId}/epub/resources/${resource}`;
}

class Parser {
  // Plain fields: Node's type stripping, used by the tests, has no
  // parameter properties.
  private readonly locations: number;
  private readonly resources: Record<string, ImageSize>;

  constructor(locations: number, resources: Record<string, ImageSize>) {
    this.locations = locations;
    this.resources = resources;
  }

  resource(value: unknown): string | undefined {
    return typeof value === 'string' && RESOURCE_ID.test(value) && Object.hasOwn(this.resources, value)
      ? value
      : undefined;
  }

  runs(value: unknown): Run[] {
    if (!Array.isArray(value)) return [];
    const runs: Run[] = [];
    for (const raw of value) {
      if (!isObject(raw)) continue;
      if (raw.break === true) {
        runs.push({ break: true });
      } else if ('image' in raw) {
        const image = this.resource(raw.image);
        if (image) runs.push({ image, alt: typeof raw.alt === 'string' ? raw.alt : '' });
      } else if (typeof raw.text === 'string' && raw.text) {
        const run: TextRun = { text: raw.text };
        if (Array.isArray(raw.marks)) {
          const marks = [...new Set(raw.marks)].filter((mark): mark is Mark => MARKS.has(mark as Mark)).sort();
          if (marks.length) run.marks = marks;
        }
        const link = raw.link;
        if (isObject(link) && isInt(link.location, 1, this.locations) && isInt(link.block, 0, 1_000_000)) {
          run.link = { location: link.location, block: link.block };
        } else {
          const url = safeUrl(raw.url);
          if (url) run.url = url;
        }
        runs.push(run);
      }
    }
    return runs;
  }

  blocks(value: unknown, depth = 0): Block[] {
    if (!Array.isArray(value) || depth > MAX_DEPTH) return [];
    return value.flatMap(raw => {
      const block = this.block(raw, depth);
      return block ? [block] : [];
    });
  }

  block(raw: unknown, depth: number): Block | undefined {
    if (!isObject(raw)) return undefined;
    switch (raw.type) {
      case 'heading':
      case 'paragraph': {
        const content = this.runs(raw.content);
        if (!content.length) return undefined;
        if (raw.type === 'paragraph') return { type: 'paragraph', content };
        return { type: 'heading', level: isInt(raw.level, 1, 6) ? raw.level : 2, content };
      }
      case 'code':
        return typeof raw.text === 'string' && raw.text ? { type: 'code', text: raw.text } : undefined;
      case 'list': {
        if (!Array.isArray(raw.items) || !raw.items.length) return undefined;
        const items = raw.items.map(item => this.blocks(item, depth + 1));
        const ordered = raw.ordered === true;
        const block: Block = { type: 'list', ordered, items };
        if (ordered) block.start = isInt(raw.start, -1_000_000, 1_000_000) ? raw.start : 1;
        const labels = raw.labels;
        if (
          Array.isArray(labels) && labels.length === items.length
          && labels.every(label => typeof label === 'string' && label.length > 0 && label.length <= MAX_LABEL)
        ) {
          block.labels = labels as string[];
        }
        return block;
      }
      case 'quote':
      case 'figure': {
        const blocks = this.blocks(raw.blocks, depth + 1);
        const caption = raw.type === 'figure' ? this.runs(raw.caption) : [];
        if (!blocks.length && !caption.length) return undefined;
        if (raw.type === 'quote') return { type: 'quote', blocks };
        return caption.length ? { type: 'figure', blocks, caption } : { type: 'figure', blocks };
      }
      case 'table': {
        const rows = (Array.isArray(raw.rows) ? raw.rows : [])
          .map(row => (Array.isArray(row) ? row : [])
            .filter(isObject)
            .map(cell => ({ header: cell.header === true, content: this.runs(cell.content) })))
          .filter(row => row.length > 0);
        if (!rows.length) return undefined;
        const caption = this.runs(raw.caption);
        return caption.length ? { type: 'table', caption, rows } : { type: 'table', rows };
      }
      case 'image': {
        const resource = this.resource(raw.resource);
        return resource ? { type: 'image', resource, alt: typeof raw.alt === 'string' ? raw.alt : '' } : undefined;
      }
      case 'rule':
        return { type: 'rule' };
      default:
        return undefined;
    }
  }
}

/**
 * Check a location response from the server. Unknown blocks, fields, marks,
 * links outside the book and unsafe URLs are dropped.
 */
export function parseLocation(value: unknown, locations: number): EpubLocation {
  if (!isObject(value) || !isInt(value.location, 1, locations)) {
    throw new Error('The EPUB location could not be read.');
  }
  const resources: Record<string, ImageSize> = {};
  if (isObject(value.resources)) {
    for (const [id, size] of Object.entries(value.resources)) {
      if (
        RESOURCE_ID.test(id) && isObject(size)
        && isInt(size.width, 1, 12_000) && isInt(size.height, 1, 12_000)
        && size.width * size.height <= 50_000_000
      ) {
        resources[id] = { width: size.width, height: size.height };
      }
    }
  }
  const parser = new Parser(locations, resources);
  const blocks: Block[] = [];
  const blockIndices: number[] = [];
  const rawBlocks = Array.isArray(value.blocks) ? value.blocks : [];
  const indices = value.block_indices ?? rawBlocks.map((_, index) => index);
  if (!Array.isArray(indices) || indices.length !== rawBlocks.length) {
    throw new Error('The EPUB location has invalid block indices.');
  }
  let previous = -1;
  for (const [offset, raw] of rawBlocks.entries()) {
    const index: unknown = indices[offset];
    if (!isInt(index, previous + 1, 1_000_000)) {
      throw new Error('The EPUB location has invalid block indices.');
    }
    previous = index;
    const block = parser.block(raw, 0);
    if (block) {
      blocks.push(block);
      blockIndices.push(index);
    }
  }
  return { location: value.location, linear: value.linear !== false, blocks, blockIndices, resources };
}

/**
 * The heading element for a book heading. The reader's own title is an h2,
 * so book levels start at h3 and stay in order below it; the visual size
 * follows the book's level.
 */
export function headingTag(level: number): 'h3' | 'h4' | 'h5' | 'h6' {
  return (['h3', 'h3', 'h4', 'h5', 'h6', 'h6'] as const)[Math.min(Math.max(level, 1), 6) - 1];
}

export function runText(runs: Run[]): string {
  return runs.map(run => ('text' in run ? run.text : 'break' in run ? '\n' : '')).join('');
}
