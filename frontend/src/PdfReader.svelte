<script lang="ts" module>
  // `block` is set for EPUB Contents entries: the block to scroll to.
  export type OutlineItem = { title: string; page: number; depth: number; block?: number };
</script>

<script lang="ts">
  import { onMount, tick, untrack } from 'svelte';
  import { getDocument, GlobalWorkerOptions, TextLayer, type PageViewport, type PDFDocumentProxy, type PDFPageProxy, type RenderTask } from 'pdfjs-dist';
  import worker from 'pdfjs-dist/build/pdf.worker.min.mjs?url';
  import { ocrHighlights, passageHighlights, type OcrWord, type PassageHighlight } from './pdf-highlights';
  import type { Anchor } from './text-match';

  let { url, page, anchors, saved = [], missingNote, marks = [], onoutline }: {
    url: string;
    page: number;
    /** Passages to highlight and scroll to, such as a citation's source text. */
    anchors: Anchor[];
    /** Saved highlights on this page, marked without scrolling. */
    saved?: Anchor[];
    /** Shown when `anchors` can't be placed on the page. */
    missingNote?: string;
    /** Word starts to mark in the page text, such as find matches. */
    marks?: string[];
    onoutline?: (items: OutlineItem[]) => void;
  } = $props();

  const ZOOM_STEPS = [50, 67, 80, 90, 100, 110, 125, 150, 175, 200, 250, 300];
  const CSS_UNITS = 96 / 72;
  const savedFit = localStorage.getItem('foliotrace-fit');
  let fit = $state<'width' | 'page' | 'custom'>(savedFit === 'page' ? 'page' : 'width');
  let zoom = $state(100);
  let viewport: HTMLDivElement;
  let canvas: HTMLCanvasElement;
  let textLayerHost: HTMLDivElement;
  let error = $state('');
  let busy = $state(true);
  let renderedPage = $state<number>();
  let pageSize = $state<{ width: number; height: number }>();
  let highlights = $state<PassageHighlight[]>([]);
  // The page's text and viewport, for placing saved highlights.
  let rendered = $state.raw<{ page: number; text: Awaited<ReturnType<PDFPageProxy['getTextContent']>>; view: PageViewport }>();
  let savedBoxes = $state.raw<PassageHighlight[]>([]);
  // Saved OCR word positions by page. Only words stored at import are read;
  // nothing here runs OCR.
  const ocrWords = new Map<number, Promise<OcrWord[]>>();
  const ocrRequests = new AbortController();
  let scrolledTerms: Anchor[] | undefined;
  let scrolledMarks: string[] | undefined;
  // Bumped after each text layer render so marks are applied to the new text.
  let textVersion = $state(0);
  let textLayerPage = $state<number>();
  let width = $state(0);
  let height = $state(0);
  let textOpen = $state(false);
  let pageText = $state<string>();
  let textError = $state(false);
  let documentTask = $state.raw<ReturnType<typeof getDocument>>();
  GlobalWorkerOptions.workerSrc = worker;

  /** A page's saved OCR words, fetched once. A failed request is tried again next time. */
  function savedOcrWords(number: number): Promise<OcrWord[]> {
    let words = ocrWords.get(number);
    if (!words) {
      words = fetch(`${url}/ocr/${number}`, { signal: ocrRequests.signal })
        .then(async response => {
          if (!response.ok) throw new Error(`Could not load OCR words (${response.status})`);
          return await response.json() as OcrWord[];
        })
        .catch(() => {
          ocrWords.delete(number);
          return [];
        });
      ocrWords.set(number, words);
    }
    return words;
  }

  // Saved highlights are placed in the PDF text first. Those it can't place,
  // as on a scanned page, use the page's saved OCR words when it has them.
  $effect(() => {
    const shown = rendered;
    const quotes = saved;
    if (!shown || shown.page !== page || !quotes.length) {
      savedBoxes = [];
      return;
    }
    const native = quotes.map(quote => passageHighlights(shown.text, shown.view, [quote]));
    const placed = native.flat();
    savedBoxes = placed;
    const unplaced = quotes.filter((_, index) => !native[index].length);
    if (!unplaced.length) return;
    let cancelled = false;
    void savedOcrWords(shown.page).then(words => {
      if (!cancelled && words.length) savedBoxes = [...placed, ...ocrHighlights(words, unplaced)];
    });
    return () => { cancelled = true; };
  });

  async function readOutline(pdf: PDFDocumentProxy): Promise<OutlineItem[]> {
    const items: OutlineItem[] = [];
    const walk = async (entries: Awaited<ReturnType<PDFDocumentProxy['getOutline']>>, depth: number) => {
      for (const entry of entries ?? []) {
        if (items.length >= 400) return;
        try {
          const destination = typeof entry.dest === 'string' ? await pdf.getDestination(entry.dest) : entry.dest;
          const target = destination?.[0];
          const index = typeof target === 'number' ? target
            : target && typeof target === 'object' ? await pdf.getPageIndex(target as Parameters<PDFDocumentProxy['getPageIndex']>[0])
            : undefined;
          if (index !== undefined && entry.title.trim()) {
            items.push({ title: entry.title.trim(), page: index + 1, depth });
          }
        } catch { /* Skip outline entries with broken destinations. */ }
        if (depth < 2) await walk(entry.items, depth + 1);
      }
    };
    await walk(await pdf.getOutline(), 0);
    return items;
  }

  onMount(() => {
    const loading = getDocument({ url });
    documentTask = loading;
    void loading.promise.then(readOutline).then(items => onoutline?.(items)).catch(() => onoutline?.([]));
    return () => {
      ocrRequests.abort();
      void loading.destroy().catch(() => undefined);
    };
  });

  function setFit(mode: 'width' | 'page') {
    fit = mode;
    localStorage.setItem('foliotrace-fit', mode);
  }

  function zoomBy(direction: 1 | -1) {
    const current = effectiveZoom;
    const next = direction > 0
      ? ZOOM_STEPS.find(step => step > current + 1) ?? ZOOM_STEPS.at(-1)!
      : ZOOM_STEPS.findLast(step => step < current - 1) ?? ZOOM_STEPS[0];
    zoom = next;
    fit = 'custom';
  }

  let baseSize = $state<{ width: number; height: number }>();

  function scaleFor(mode: typeof fit, base: { width: number; height: number }, percent: number) {
    if (mode === 'custom' || !width) return percent / 100 * CSS_UNITS;
    // 32px is the viewport's inline and block padding.
    const scaleWidth = Math.max(0.1, (width - 32) / base.width);
    return mode === 'width' ? scaleWidth : Math.min(scaleWidth, Math.max(0.1, (height - 32) / base.height));
  }

  let effectiveZoom = $derived(baseSize ? Math.round(100 * scaleFor(fit, baseSize, zoom) / CSS_UNITS) : zoom);

  $effect(() => {
    const task = documentTask;
    const number = page;
    if (!textOpen || !task) return;
    const controller = new AbortController();
    const { signal } = controller;
    pageText = undefined;
    textError = false;
    void (async () => {
      try {
        const pdf = await task.promise;
        const sheet = await pdf.getPage(number);
        const [content, words] = await Promise.all([
          sheet.getTextContent(),
          signal.aborted ? [] : savedOcrWords(number),
        ]);
        if (signal.aborted) return;
        pageText = words.length
          ? words.map(([word], index) => {
              const next = words[index + 1];
              return word + (next && Math.abs(next[2] - words[index][2]) > words[index][4] ? '\n' : ' ');
            }).join('').trim()
          : content.items.map(item => 'str' in item ? item.str + (item.hasEOL ? '\n' : ' ') : '').join('').trim();
      } catch {
        if (!signal.aborted) textError = true;
      }
    })();
    return () => controller.abort();
  });

  $effect(() => {
    const task = documentTask;
    const number = page;
    const terms = anchors;
    const mode = fit;
    const percent = zoom;
    // Read the size here so the effect reruns when the panel resizes.
    if (!task || !width || !height) return;

    let cancelled = false;
    let render: RenderTask | undefined;
    let textLayer: TextLayer | undefined;
    busy = true;
    error = '';
    void (async () => {
      try {
        const pdf = await task.promise;
        const sheet = await pdf.getPage(number);
        if (cancelled) return;
        const base = sheet.getViewport({ scale: 1 });
        const scale = scaleFor(mode, base, percent);
        const view = sheet.getViewport({ scale });
        const ratio = Math.min(window.devicePixelRatio || 1, 2);
        // Render into a separate canvas so a cancelled task cannot overwrite the next page.
        const buffer = document.createElement('canvas');
        buffer.width = Math.ceil(view.width * ratio);
        buffer.height = Math.ceil(view.height * ratio);
        render = sheet.render({ canvas: buffer, viewport: view, transform: [ratio, 0, 0, ratio, 0, 0] });
        const content = sheet.getTextContent();
        const [matches] = await Promise.all([
          terms.length ? (async () => {
            const native = await content.then(text => passageHighlights(text, view, terms)).catch(() => []);
            if (native.length || cancelled) return native;
            return ocrHighlights(await savedOcrWords(number), terms);
          })() : [],
          render.promise,
        ]);
        if (cancelled) return;
        canvas.width = buffer.width;
        canvas.height = buffer.height;
        canvas.getContext('2d')?.drawImage(buffer, 0, 0);
        pageSize = { width: view.width, height: view.height };
        baseSize = { width: base.width, height: base.height };
        renderedPage = number;
        highlights = matches;
        textLayerPage = undefined;
        rendered = undefined;
        textLayerHost.replaceChildren();
        textLayerHost.style.setProperty('--total-scale-factor', String(scale));
        const text = await content;
        if (cancelled) return;
        rendered = { page: number, text, view };
        textLayer = new TextLayer({ textContentSource: text, container: textLayerHost, viewport: view });
        await textLayer.render().catch(() => undefined);
        if (matches.length && terms !== scrolledTerms) {
          await tick();
          if (!cancelled) {
            scrolledTerms = terms;
            viewport.querySelector('.passage-highlight')?.scrollIntoView({ block: 'center', inline: 'nearest' });
          }
        } else if (!matches.length && !cancelled) {
          viewport.scrollTo({ top: 0 });
        }
        if (!cancelled) {
          textLayerPage = number;
          textVersion++;
        }
      } catch {
        if (!cancelled) error = 'This PDF page could not be displayed.';
      } finally {
        if (!cancelled) busy = false;
      }
    })();
    return () => {
      cancelled = true;
      render?.cancel();
      textLayer?.cancel();
    };
  });

  // The Custom Highlight API marks text without changing the text layer's
  // DOM. Without it, the passage highlight still shows where the match is.
  $effect(() => {
    void textVersion;
    if (textLayerPage !== page) return;
    const words = [...new Set(marks.flatMap(mark => mark.split(/\s+/)).filter(Boolean))];
    if (!('highlights' in CSS) || !words.length) return;
    const escaped = words.map(word => word.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'));
    // Each mark starts a word and runs to its end, so `decorat` marks `decorators`.
    const pattern = new RegExp(`(?<![\\p{L}\\p{N}])(?:${escaped.join('|')})[\\p{L}\\p{N}]*`, 'giu');
    const ranges: Range[] = [];
    const walker = document.createTreeWalker(textLayerHost, NodeFilter.SHOW_TEXT);
    for (let node = walker.nextNode(); node; node = walker.nextNode()) {
      for (const match of (node.textContent ?? '').matchAll(pattern)) {
        const range = new Range();
        range.setStart(node, match.index);
        range.setEnd(node, match.index + match[0].length);
        ranges.push(range);
      }
    }
    CSS.highlights.set('find-match', new Highlight(...ranges));
    if (ranges.length && marks !== scrolledMarks && !untrack(() => highlights.length)) {
      scrolledMarks = marks;
      ranges[0].startContainer.parentElement?.scrollIntoView({ block: 'center', inline: 'nearest' });
    }
    return () => CSS.highlights.delete('find-match');
  });
</script>

<div class="reader-tools" role="toolbar" aria-label="Zoom">
  <button type="button" class="icon-button" aria-label="Zoom out" disabled={effectiveZoom <= ZOOM_STEPS[0]} onclick={() => zoomBy(-1)}>
    <svg class="icon" aria-hidden="true" viewBox="0 0 24 24"><path d="M5 12h14" /></svg>
  </button>
  <output class="zoom-level" aria-live="polite" aria-label="Zoom level">{effectiveZoom}%</output>
  <button type="button" class="icon-button" aria-label="Zoom in" disabled={effectiveZoom >= ZOOM_STEPS.at(-1)!} onclick={() => zoomBy(1)}>
    <svg class="icon" aria-hidden="true" viewBox="0 0 24 24"><path d="M5 12h14M12 5v14" /></svg>
  </button>
  <button type="button" aria-pressed={fit === 'width'} onclick={() => setFit('width')}>Fit width</button>
  <button type="button" aria-pressed={fit === 'page'} onclick={() => setFit('page')}>Fit page</button>
  <details class="page-text" ontoggle={(event) => { textOpen = event.currentTarget.open; }}>
    <summary>Page text</summary>
    <div class="page-text-body">
      {#if textOpen}
        {#if textError}
          <p role="alert">This page’s text couldn’t be loaded.</p>
        {:else if pageText === undefined}
          <p role="status">Loading text for PDF page {page}…</p>
        {:else if pageText}
          <h3>PDF page {page} text</h3>
          <div class="page-transcript" data-page={page}>{pageText}</div>
        {:else}
          <p role="status">This page has no text.</p>
        {/if}
      {/if}
    </div>
  </details>
</div>

<div class="viewport" bind:this={viewport} bind:clientWidth={width} bind:clientHeight={height} tabindex="-1">
  {#if busy}
    <p class="page-status" class:over-page={renderedPage !== undefined} role="status">Loading PDF page {page}…</p>
  {/if}
  {#if error}<p class="page-status" role="alert">{error}</p>{/if}
  {#if missingNote && anchors.length && !busy && !error && renderedPage === page && !highlights.length}
    <p class="missing-note" role="status">{missingNote}</p>
  {/if}
  <div class="sheet" class:unavailable={!!error}
    style:inline-size={pageSize ? `${pageSize.width}px` : undefined}
    style:block-size={pageSize ? `${pageSize.height}px` : undefined}>
    <canvas bind:this={canvas} width="612" height="792" aria-hidden="true"></canvas>
    <div class="passage-highlights" aria-hidden="true">
      {#each savedBoxes as highlight (highlight)}
        <span class="saved-highlight"
          style:left={`${highlight.left}%`}
          style:top={`${highlight.top}%`}
          style:width={`${highlight.width}%`}
          style:height={`${highlight.height}%`}
          style:transform={`rotate(${highlight.angle}rad)`}></span>
      {/each}
      {#each highlights as highlight (highlight)}
        <span class="passage-highlight"
          style:left={`${highlight.left}%`}
          style:top={`${highlight.top}%`}
          style:width={`${highlight.width}%`}
          style:height={`${highlight.height}%`}
          style:transform={`rotate(${highlight.angle}rad)`}></span>
      {/each}
    </div>
    <div class="text-layer" bind:this={textLayerHost} data-page={textLayerPage} aria-label={`Text of PDF page ${renderedPage ?? page}`} role="document"></div>
  </div>
  <span class="sr-only" role="status">{!busy && !error && highlights.length ? `Source passage highlighted on PDF page ${renderedPage}.` : ''}</span>
</div>

<style>
  .reader-tools {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 0.35rem;
    padding: 0.5rem 0.75rem;
    border-block-end: 1px solid var(--border);
    background: var(--surface);
  }
  .zoom-level { min-inline-size: 4ch; text-align: center; font-variant-numeric: tabular-nums; }
  .reader-tools [aria-pressed="true"] {
    border-color: var(--accent);
    background: var(--accent-soft);
    color: var(--accent-ink);
    box-shadow: inset 0 -3px 0 var(--accent);
  }
  .page-text { margin-inline-start: auto; position: relative; }
  .page-text summary {
    display: flex;
    align-items: center;
    min-block-size: var(--touch);
    padding-inline: 0.75rem;
    border: 1px solid var(--control-border);
    border-radius: var(--radius);
    cursor: pointer;
  }
  .page-text-body {
    position: absolute;
    inset-inline-end: 0;
    z-index: 3;
    inline-size: min(36rem, calc(100vw - 2rem));
    max-block-size: 60dvh;
    margin-block-start: 0.35rem;
    padding: 0.75rem 1rem;
    overflow: auto;
    border: 1px solid var(--border);
    border-radius: var(--radius);
    background: var(--surface);
    box-shadow: var(--shadow);
  }
  .page-text-body h3 { font-size: 1rem; }
  .page-transcript { white-space: pre-wrap; overflow-wrap: anywhere; }
  .viewport {
    position: relative;
    flex: 1;
    min-block-size: 0;
    overflow: auto;
    padding: 1rem;
    background: var(--canvas-bg);
    overscroll-behavior: contain;
  }
  .viewport:focus-visible { outline-offset: -0.2rem; }
  .sheet {
    position: relative;
    margin-inline: auto;
    background: white;
    box-shadow: var(--shadow);
  }
  .sheet.unavailable { visibility: hidden; }
  canvas { display: block; inline-size: 100%; block-size: 100%; }
  .page-status {
    position: absolute;
    inset-block-start: 1rem;
    inset-inline: 1rem;
    z-index: 2;
    margin: 0;
    padding: 0.75rem 1rem;
    border-radius: var(--radius);
    background: var(--surface);
    color: var(--muted);
    box-shadow: var(--shadow);
  }
  .over-page { opacity: 0; animation: show-status 0s 250ms forwards; }
  @keyframes show-status { to { opacity: 1; } }
  .passage-highlights { position: absolute; inset: 0; pointer-events: none; overflow: clip; }
  .saved-highlight {
    position: absolute;
    margin: -1px -2px;
    padding: 1px 2px;
    border-block-end: 2px solid rgb(0 140 90);
    background: rgb(80 220 150 / 30%);
    mix-blend-mode: multiply;
    transform-origin: top left;
  }
  .missing-note {
    max-inline-size: 40rem;
    margin: 0 auto 1rem;
    padding: 0.5rem 0.75rem;
    border-radius: var(--radius);
    background: var(--surface);
    color: var(--muted);
    font-size: 0.9rem;
  }
  .passage-highlight {
    position: absolute;
    margin: -1px -2px;
    padding: 1px 2px;
    border-radius: 2px;
    background: rgb(255 214 0 / 42%);
    mix-blend-mode: multiply;
    transform-origin: top left;
    scroll-margin: 4rem;
  }
  /* Minimal pdf.js text layer so text can be selected, copied and found. */
  .text-layer {
    position: absolute;
    inset: 0;
    overflow: clip;
    line-height: 1;
    text-size-adjust: none;
    forced-color-adjust: none;
    transform-origin: 0 0;
    z-index: 1;
    --scale-round-x: 1px;
    --scale-round-y: 1px;
    --min-font-size: 1;
    --text-scale-factor: calc(var(--total-scale-factor) * var(--min-font-size));
    --min-font-size-inv: calc(1 / var(--min-font-size));
  }
  .text-layer :global(:is(span, br)) {
    position: absolute;
    color: transparent;
    white-space: pre;
    cursor: text;
    transform-origin: 0% 0%;
  }
  .text-layer :global(> :not(.markedContent)),
  .text-layer :global(.markedContent span:not(.markedContent)) {
    --font-height: 0;
    --scale-x: 1;
    --rotate: 0deg;
    font-size: calc(var(--text-scale-factor) * var(--font-height));
    transform: rotate(var(--rotate)) scaleX(var(--scale-x)) scale(var(--min-font-size-inv));
  }
  .text-layer :global(.markedContent) { display: contents; }
  .text-layer :global(::selection) { background: rgb(0 90 255 / 25%); color: transparent; }
  .text-layer :global(.endOfContent) { display: block; position: absolute; inset: 100% 0 0; cursor: default; user-select: none; }
  @media (prefers-reduced-motion: reduce) {
    .over-page { animation: none; opacity: 1; }
  }
  @media (forced-colors: active) {
    .passage-highlight { background: transparent; outline: 2px solid Highlight; mix-blend-mode: normal; }
    .saved-highlight { background: transparent; border-block-end-color: CanvasText; mix-blend-mode: normal; }
    .reader-tools [aria-pressed="true"] { outline: 2px solid Highlight; }
  }
</style>
