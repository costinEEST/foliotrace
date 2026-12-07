<script lang="ts">
  import { tick, untrack } from 'svelte';
  import EpubBlocks from './EpubBlocks.svelte';
  import { anchorId, parseLocation, type EpubLocation, type LinkTarget } from './epub-content';
  import { textSpans } from './text-match';

  let { bookId, location, locations, anchors, marks = [], target, linkHref, onnavigate }: {
    bookId: string;
    location: number;
    /** How many locations the book has. */
    locations: number;
    /** Passages to highlight, such as a citation's source text. */
    anchors: string[];
    /** Word starts to mark in the text, such as find matches. */
    marks?: string[];
    /** A block to scroll to. A new object scrolls again, even in the same location. */
    target?: { block: number };
    linkHref: (target: LinkTarget) => string;
    onnavigate: (target: LinkTarget) => void;
  } = $props();

  const TEXT_SIZES = [87.5, 100, 112.5, 125, 150, 175, 200];
  const MEASURES = { narrow: '32em', medium: '38em', wide: '48em' } as const;
  type Measure = keyof typeof MEASURES;

  const savedSize = Number(localStorage.getItem('foliotrace-epub-text-size'));
  const savedMeasure = localStorage.getItem('foliotrace-epub-measure');
  let textSize = $state(TEXT_SIZES.includes(savedSize) ? savedSize : 100);
  let measure = $state<Measure>(savedMeasure && Object.hasOwn(MEASURES, savedMeasure) ? savedMeasure as Measure : 'medium');
  let content = $state.raw<EpubLocation>();
  let error = $state('');
  let busy = $state(true);
  let viewport: HTMLDivElement;
  let article = $state<HTMLDivElement>();
  /** 'found' when a passage is highlighted, 'missing' when it couldn't be placed. */
  let passage = $state<'found' | 'missing'>();

  function setTextSize(step: number) {
    const index = TEXT_SIZES.indexOf(textSize) + step;
    textSize = TEXT_SIZES[Math.min(Math.max(index, 0), TEXT_SIZES.length - 1)];
    localStorage.setItem('foliotrace-epub-text-size', String(textSize));
  }

  function setMeasure(value: Measure) {
    measure = value;
    localStorage.setItem('foliotrace-epub-measure', value);
  }

  $effect(() => {
    const id = bookId;
    const number = location;
    const count = locations;
    const controller = new AbortController();
    busy = true;
    error = '';
    void (async () => {
      try {
        const response = await fetch(`/api/books/${id}/epub/locations/${number}`, { signal: controller.signal });
        if (!response.ok) throw new Error();
        const parsed = parseLocation(await response.json(), count);
        if (parsed.location !== number) throw new Error();
        if (!controller.signal.aborted) content = parsed;
      } catch {
        if (controller.signal.aborted) return;
        content = undefined;
        error = `Location ${number} could not be displayed.`;
      } finally {
        if (!controller.signal.aborted) busy = false;
      }
    })();
    return () => controller.abort();
  });

  function textNodes(root: Node): Text[] {
    const nodes: Text[] = [];
    const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
    for (let node = walker.nextNode(); node; node = walker.nextNode()) nodes.push(node as Text);
    return nodes;
  }

  function topLevelBlock(node: Node): HTMLElement | null | undefined {
    const element = node instanceof Element ? node : node.parentElement;
    return element?.closest<HTMLElement>('.epub-content > [id]');
  }

  // Highlight the cited passage and scroll to it, else to the requested
  // block, else to the top. Runs once each time new content or a new
  // navigation arrives, not when the text size changes.
  $effect(() => {
    const shown = content;
    const root = article;
    const terms = anchors;
    const jump = target;
    if (!shown || !root || shown.location !== location) return;
    let cancelled = false;
    const cited: HTMLElement[] = [];
    void tick().then(() => {
      if (cancelled) return;
      const nodes = textNodes(root);
      const ranges = terms.length
        ? textSpans(nodes.map(node => node.data), terms).map(span => {
            const range = new Range();
            range.setStart(nodes[span.start.node], span.start.offset);
            range.setEnd(nodes[span.end.node], span.end.offset);
            return range;
          })
        : [];
      passage = terms.length ? (ranges.length ? 'found' : 'missing') : undefined;
      if (ranges.length && 'highlights' in CSS) {
        CSS.highlights.set('epub-passage', new Highlight(...ranges));
      } else {
        // Without the Custom Highlight API, outline the blocks that hold it.
        for (const range of ranges) {
          const block = topLevelBlock(range.startContainer);
          if (block && !cited.includes(block)) cited.push(block);
        }
        for (const block of cited) block.dataset.cited = '';
      }
      const destination = ranges[0]?.startContainer.parentElement
        ?? (jump ? document.getElementById(anchorId(shown.location, jump.block)) : null);
      if (destination) destination.scrollIntoView({ block: ranges.length ? 'center' : 'start', inline: 'nearest' });
      else viewport.scrollTo({ top: 0 });
    });
    return () => {
      cancelled = true;
      if ('highlights' in CSS) CSS.highlights.delete('epub-passage');
      for (const block of cited) delete block.dataset.cited;
    };
  });

  // Find matches: each mark starts a word and runs to its end.
  $effect(() => {
    const shown = content;
    const root = article;
    const words = [...new Set(marks.flatMap(mark => mark.split(/\s+/)).filter(Boolean))];
    if (!shown || !root || shown.location !== location || !('highlights' in CSS) || !words.length) return;
    let cancelled = false;
    void tick().then(() => {
      if (cancelled) return;
      const escaped = words.map(word => word.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'));
      const pattern = new RegExp(`(?<![\\p{L}\\p{N}])(?:${escaped.join('|')})[\\p{L}\\p{N}]*`, 'giu');
      const ranges: Range[] = [];
      for (const node of textNodes(root)) {
        for (const match of node.data.matchAll(pattern)) {
          const range = new Range();
          range.setStart(node, match.index);
          range.setEnd(node, match.index + match[0].length);
          ranges.push(range);
        }
      }
      CSS.highlights.set('find-match', new Highlight(...ranges));
      // The passage highlight, when there is one, already chose the scroll.
      if (ranges.length && untrack(() => passage) !== 'found') {
        ranges[0].startContainer.parentElement?.scrollIntoView({ block: 'center', inline: 'nearest' });
      }
    });
    return () => {
      cancelled = true;
      CSS.highlights.delete('find-match');
    };
  });
</script>

<div class="reader-tools" role="group" aria-label="Text">
  <button type="button" class="icon-button" aria-label="Smaller text" disabled={textSize <= TEXT_SIZES[0]} onclick={() => setTextSize(-1)}>
    <svg class="icon" aria-hidden="true" viewBox="0 0 24 24"><path d="M5 12h14" /></svg>
  </button>
  <output class="zoom-level" aria-live="polite" aria-label="Text size">{textSize}%</output>
  <button type="button" class="icon-button" aria-label="Larger text" disabled={textSize >= TEXT_SIZES.at(-1)!} onclick={() => setTextSize(1)}>
    <svg class="icon" aria-hidden="true" viewBox="0 0 24 24"><path d="M5 12h14M12 5v14" /></svg>
  </button>
  <div class="measure" role="group" aria-label="Column width">
    {#each Object.keys(MEASURES) as Measure[] as option (option)}
      <button type="button" aria-pressed={measure === option} onclick={() => setMeasure(option)}>
        {option === 'narrow' ? 'Narrow' : option === 'medium' ? 'Medium' : 'Wide'}
      </button>
    {/each}
  </div>
</div>

<div class="viewport epub-viewport" bind:this={viewport} tabindex="-1">
  {#if busy}
    <p class="page-status" role="status">Loading location {location}…</p>
  {/if}
  {#if error}<p class="page-status" role="alert">{error}</p>{/if}
  {#if content}
    <div class="epub-sheet" class:loading={busy || content.location !== location}
      inert={busy || content.location !== location}
      style:--epub-text-size={`${textSize / 100 * 1.0625}rem`} style:--epub-measure={MEASURES[measure]}>
      {#if passage === 'missing'}
        <p class="epub-note" role="status">The exact source passage couldn’t be marked. It is in this location.</p>
      {/if}
      {#if !content.linear}
        <p class="epub-note">This location is outside the main reading order, such as notes or an appendix.</p>
      {/if}
      <div bind:this={article} role="document" aria-label={`Text of location ${content.location}`}>
        <EpubBlocks {bookId} {content} {linkHref} {onnavigate} />
      </div>
    </div>
  {/if}
  <span class="sr-only" role="status">{passage === 'found' && !busy ? `Source passage highlighted in location ${location}.` : ''}</span>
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
  .measure { display: flex; gap: 0.35rem; margin-inline-start: auto; }
  .measure [aria-pressed="true"] {
    border-color: var(--accent);
    background: var(--accent-soft);
    color: var(--accent-ink);
    box-shadow: inset 0 -3px 0 var(--accent);
  }
  .viewport {
    position: relative;
    flex: 1;
    min-block-size: 0;
    overflow: auto;
    background: var(--surface);
    overscroll-behavior: contain;
  }
  .viewport:focus-visible { outline-offset: -0.2rem; }
  .epub-sheet { transition: opacity 120ms; }
  .epub-sheet.loading { opacity: 0.55; }
  .epub-note {
    max-inline-size: var(--epub-measure);
    margin: 1rem auto 0;
    padding: 0.5rem 0.75rem;
    border-radius: var(--radius);
    background: var(--canvas-bg);
    color: var(--muted);
    font-size: 0.9rem;
  }
  .page-status {
    margin: 1rem;
    padding: 0.75rem 1rem;
    border-radius: var(--radius);
    background: var(--surface);
    color: var(--muted);
    box-shadow: var(--shadow);
  }
  /* Every column width is wider than a phone screen, so the choice does nothing there. */
  @media (max-width: 40rem) {
    .measure { display: none; }
  }
  @media (forced-colors: active) {
    .measure [aria-pressed="true"] { outline: 2px solid Highlight; }
  }
  @media (prefers-reduced-motion: reduce) {
    .epub-sheet { transition: none; }
  }
</style>
