<script lang="ts">
  import { onMount, tick } from 'svelte';
  import { getDocument, GlobalWorkerOptions, type RenderTask } from 'pdfjs-dist';
  import worker from 'pdfjs-dist/build/pdf.worker.min.mjs?url';
  import { ocrHighlights, passageHighlights, type OcrWord, type PassageHighlight } from './pdf-highlights';

  let { url, page, anchors }: { url: string; page: number; anchors: string[] } = $props();
  let canvas: HTMLCanvasElement;
  let paper: HTMLDivElement;
  let error = $state('');
  let busy = $state(true);
  let loadedPage = $state(false);
  let renderedPage = $state<number>();
  let highlights = $state<PassageHighlight[]>([]);
  let scrolledTerms: string[] | undefined;
  let width = $state(0);
  let textOpen = $state(false);
  let pageText = $state<string>();
  let textError = $state(false);
  GlobalWorkerOptions.workerSrc = worker;

  async function getOcrWords(number: number, signal: AbortSignal): Promise<OcrWord[]> {
    const response = await fetch(`${url}/ocr/${number}`, { signal });
    return response.ok ? response.json() : [];
  }

  onMount(() => {
    const loading = getDocument({ url });
    documentTask = loading;
    return () => { void loading.destroy().catch(() => undefined); };
  });

  let documentTask = $state.raw<ReturnType<typeof getDocument>>();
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
          getOcrWords(number, signal).catch(() => []),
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
    const availableWidth = width;
    if (!task || !availableWidth) return;

    let cancelled = false;
    const abort = new AbortController();
    let render: RenderTask | undefined;
    busy = true;
    loadedPage = false;
    error = '';
    void (async () => {
      try {
        const pdf = await task.promise;
        const sheet = await pdf.getPage(number);
        if (cancelled) return;
        loadedPage = true;
        const base = sheet.getViewport({ scale: 1 });
        const viewport = sheet.getViewport({ scale: availableWidth / base.width });
        const ratio = Math.min(window.devicePixelRatio || 1, 2);
        // Render into a separate canvas so a cancelled task cannot overwrite the next page.
        const buffer = document.createElement('canvas');
        buffer.width = Math.ceil(viewport.width * ratio);
        buffer.height = Math.ceil(viewport.height * ratio);
        render = sheet.render({ canvas: buffer, viewport, transform: [ratio, 0, 0, ratio, 0, 0] });
        const [matches] = await Promise.all([
          terms.length ? (async () => {
            const native = await sheet.getTextContent()
              .then(content => passageHighlights(content, viewport, terms)).catch(() => []);
            if (native.length || abort.signal.aborted) return native;
            try {
              const words = await getOcrWords(number, abort.signal);
              return ocrHighlights(words, terms);
            } catch {
              return [];
            }
          })() : [],
          render.promise,
        ]);
        if (cancelled) return;
        canvas.width = buffer.width;
        canvas.height = buffer.height;
        canvas.getContext('2d')?.drawImage(buffer, 0, 0);
        renderedPage = number;
        highlights = matches;
        if (matches.length && terms !== scrolledTerms) {
          await tick();
          if (!cancelled) {
            scrolledTerms = terms;
            paper.querySelector('.passage-highlight')?.scrollIntoView({ block: 'center', inline: 'nearest' });
          }
        }
      } catch {
        if (!cancelled) error = 'This PDF page could not be displayed.';
      } finally {
        if (!cancelled) busy = false;
      }
    })();
    return () => {
      cancelled = true;
      abort.abort();
      render?.cancel();
    };
  });
</script>

<details class="page-text" ontoggle={(event) => { textOpen = event.currentTarget.open; }}>
  <summary>Read page text</summary>
  {#if textOpen}
    {#if textError}
      <div role="alert">This page’s text could not be loaded.</div>
    {:else if pageText === undefined}
      <div role="status">Loading text for PDF page {page}…</div>
    {:else if pageText}
      <div class="page-transcript"><h3>PDF page {page} text</h3><div>{pageText}</div></div>
    {:else}
      <div role="status">Text is unavailable for PDF page {page}.</div>
    {/if}
  {/if}
</details>

<div class="paper" bind:this={paper} bind:clientWidth={width}>
  {#if busy}
    <div class="loading-progress page-progress" class:over-page={renderedPage !== undefined}>
      <label for="page-load-progress">Loading PDF page {page}</label>
      <progress
        id="page-load-progress"
        max="100"
        value={loadedPage ? 50 : 0}
        aria-valuetext={loadedPage ? '1 of 2 stages complete' : '0 of 2 stages complete'}
        aria-describedby="page-load-stage"
      ></progress>
      <span id="page-load-stage">{loadedPage ? 'Rendering page' : 'Getting page data'}</span>
      <span aria-hidden="true">{loadedPage ? 50 : 0}%</span>
    </div>
  {/if}
  {#if error}<p role="alert">{error}</p>{/if}
  <canvas
    bind:this={canvas}
    width="612"
    height="792"
    class:unavailable={!!error}
    aria-label={`PDF page ${renderedPage ?? page}`}
    aria-hidden={busy || !!error}
  >PDF page {renderedPage ?? page}</canvas>
  {#if !error}
    <div class="passage-highlights" aria-hidden="true">
      {#each highlights as highlight (highlight)}
        <span class="passage-highlight"
          style:left={`${highlight.left}%`}
          style:top={`${highlight.top}%`}
          style:width={`${highlight.width}%`}
          style:height={`${highlight.height}%`}
          style:transform={`rotate(${highlight.angle}rad)`}></span>
      {/each}
    </div>
  {/if}
  <span class="sr-only" role="status">{!busy && !error && highlights.length ? `Source passage highlighted on PDF page ${renderedPage}.` : ''}</span>
</div>


<style>
  .paper { position: relative; background: white; color: #17233a; }
  .page-progress, p {
    position: absolute;
    inset-block-start: 0;
    inset-inline: 0;
    max-inline-size: none;
    margin: 0;
    background: white;
    z-index: 1;
  }
  .over-page {
    opacity: 0;
    animation: show-progress 0s 150ms forwards;
    border-block-end: 1px solid var(--border);
  }
  @keyframes show-progress { to { opacity: 1; } }
  p { padding: 1rem; }
  canvas { display: block; inline-size: 100%; block-size: auto; }
  canvas.unavailable { visibility: hidden; }
  .passage-highlights { position: absolute; inset: 0; pointer-events: none; overflow: clip; }
  .passage-highlight {
    position: absolute;
    box-shadow: 0 0 0 2px white;
    outline: 2px solid black;
    outline-offset: 2px;
    transform-origin: top left;
  }
  .page-text { margin-block-end: 0.75rem; }
  .page-text summary {
    min-block-size: 2.75rem;
    padding: 0.5rem 0.75rem;
    box-sizing: border-box;
    border: 1px solid var(--control-border);
    border-radius: 0.5rem;
    cursor: pointer;
  }
  .page-text > div { padding: 0.75rem; }
  .page-transcript > div { white-space: pre-wrap; overflow-wrap: anywhere; }
  @media (prefers-reduced-motion: reduce) {
    .over-page { animation: none; opacity: 1; }
  }
  @media (forced-colors: active) {
    .passage-highlight {
      outline-color: Highlight;
    }
  }
</style>
