<script lang="ts">
  import type { Snippet } from 'svelte';

  let { open = $bindable(false), label, children }: {
    open: boolean;
    label: string;
    children: Snippet;
  } = $props();

  let dialog: HTMLDialogElement;
  let scroller: HTMLDivElement;
  let sheet: HTMLDivElement;
  // True while the sheet is fully on screen; the observer is the source of truth.
  let shown = false;

  async function show() {
    if (dialog.open) return;
    dialog.showModal();
    if (!CSS.supports('scroll-initial-target', 'nearest')) {
      // Start at the closed snap stop so the sheet slides in.
      scroller.scrollTo({ left: scroller.offsetWidth, behavior: 'instant' });
      await new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)));
    }
    if (open && dialog.open) scroller.scrollTo({ left: 0, behavior: 'auto' });
  }

  function hide() {
    if (!dialog.open) return;
    // A close can arrive before the opening transition makes the sheet visible.
    // In that case there may be no new intersection to observe.
    if (sheet.getBoundingClientRect().right <= dialog.getBoundingClientRect().left) {
      dialog.close();
      return;
    }
    // The observer closes the dialog once the sheet has left the screen,
    // so the slide-out stays visible.
    scroller.scrollTo({ left: scroller.offsetWidth, behavior: 'auto' });
  }

  $effect(() => {
    if (open) void show();
    else hide();
  });

  $effect(() => {
    const threshold = 1 / innerWidth;
    const observer = new IntersectionObserver((entries) => {
      const entry = entries.at(-1);
      if (!entry || !dialog.open) return;
      if (entry.intersectionRatio >= 0.99) shown = true;
      if (entry.intersectionRatio < threshold && (shown || !open)) {
        shown = false;
        dialog.close();
        open = false;
      }
    }, { root: dialog, threshold: [threshold, 0.99] });
    observer.observe(sheet);

    let fade: (() => void) | undefined;
    if (!CSS.supports('animation-timeline: scroll()')) {
      fade = () => {
        const ratio = 1 - scroller.scrollLeft / Math.max(1, sheet.offsetWidth);
        dialog.style.setProperty('--drawer-backdrop', String(Math.max(0, Math.min(1, ratio))));
      };
      scroller.addEventListener('scroll', fade);
    }
    return () => {
      observer.disconnect();
      if (fade) scroller.removeEventListener('scroll', fade);
    };
  });
</script>

<!-- svelte-ignore a11y_click_events_have_key_events, a11y_no_noninteractive_element_interactions (Escape and the Close button cover keyboard dismissal.) -->
<dialog id="library-drawer" class="drawer" aria-label={label} bind:this={dialog}
  onclick={(event) => { if (!sheet.contains(event.target as Node)) open = false; }}
  oncancel={(event) => {
    if (event.cancelable) {
      event.preventDefault();
      open = false;
    }
  }}
  onclose={() => { shown = false; open = false; }}>
  <div class="drawer-scroller" bind:this={scroller}>
    <div class="drawer-sheet" bind:this={sheet}>
      <div class="drawer-top">
        <!-- svelte-ignore a11y_autofocus (Focus moves only when the reader opens the drawer.) -->
        <button type="button" class="icon-button" aria-label="Close library" autofocus onclick={() => { open = false; }}>
          <svg class="icon" aria-hidden="true" viewBox="0 0 24 24"><path d="M6 6l12 12M18 6 6 18" /></svg>
        </button>
      </div>
      {@render children()}
    </div>
  </div>
</dialog>

<style>
  .drawer {
    --drawer-width: min(22rem, 85dvw, 100dvw - 24px);
    --drawer-backdrop: 0;
    inset: 0;
    width: auto;
    height: auto;
    max-width: none;
    max-height: none;
    margin: 0;
    padding: 0;
    background: transparent;
    border: 0;
    overflow: visible;
  }
  .drawer::backdrop {
    background: #000;
    opacity: calc(var(--drawer-backdrop) / 2);
  }
  .drawer-scroller {
    position: relative;
    display: grid;
    grid-template-columns: var(--drawer-width) 100%;
    overflow-x: scroll;
    overscroll-behavior: none;
    scrollbar-width: none;
    scroll-snap-type: x mandatory;
  }
  @media (prefers-reduced-motion: no-preference) {
    .drawer-scroller { scroll-behavior: smooth; }
  }
  .drawer-scroller::after {
    content: '';
    scroll-snap-align: end;
    scroll-initial-target: nearest;
  }
  .drawer-sheet {
    height: 100svh;
    overflow-y: auto;
    scroll-snap-align: start;
    background: var(--surface);
    color: var(--ink);
    border-inline-end: 1px solid var(--border);
    box-sizing: border-box;
    padding-block-end: env(safe-area-inset-bottom);
  }
  .drawer-top {
    display: flex;
    justify-content: flex-end;
    padding: max(0.5rem, env(safe-area-inset-top)) 0.5rem 0;
  }
  @supports (animation-timeline: scroll()) {
    .drawer {
      timeline-scope: --drawer-fade;
      animation: fade-drawer-backdrop linear both;
      animation-timeline: --drawer-fade;
    }
    .drawer-scroller { scroll-timeline: --drawer-fade x; }
    @keyframes fade-drawer-backdrop {
      0% { --drawer-backdrop: 1; }
      100% { --drawer-backdrop: 0; }
    }
  }
  @media (forced-colors: active) {
    .drawer-sheet { border-inline-end: 1px solid CanvasText; }
  }
</style>
