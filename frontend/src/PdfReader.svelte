<script lang="ts">
  import { onMount } from 'svelte';
  import { getDocument, GlobalWorkerOptions, type RenderTask } from 'pdfjs-dist';
  import worker from 'pdfjs-dist/build/pdf.worker.min.mjs?url';

  let { url, page }: { url: string; page: number } = $props();
  let canvas: HTMLCanvasElement;
  let error = $state('');
  let busy = $state(true);
  let loadedPage = $state(false);
  let width = $state(0);
  GlobalWorkerOptions.workerSrc = worker;

  onMount(() => {
    const loading = getDocument({ url });
    documentTask = loading;
    return () => { void loading.destroy().catch(() => undefined); };
  });

  let documentTask = $state.raw<ReturnType<typeof getDocument>>();
  $effect(() => {
    const task = documentTask;
    const number = page;
    const availableWidth = width;
    if (!task || !availableWidth) return;

    let cancelled = false;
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
        await render.promise;
        if (cancelled) return;
        canvas.width = buffer.width;
        canvas.height = buffer.height;
        canvas.getContext('2d')?.drawImage(buffer, 0, 0);
      } catch {
        if (!cancelled) error = 'This PDF page could not be displayed.';
      } finally {
        if (!cancelled) busy = false;
      }
    })();
    return () => {
      cancelled = true;
      render?.cancel();
    };
  });
</script>

<div class="paper" bind:clientWidth={width}>
  {#if busy}
    <div class="loading-progress">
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
  <canvas bind:this={canvas} hidden={busy || !!error}>PDF page {page}</canvas>
</div>

<style>
  .paper { background: white; color: #17233a; }
  p { margin: 0; padding: 1rem; }
  canvas { width: 100%; height: auto; }
</style>
