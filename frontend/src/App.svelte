<script lang="ts">
  import { onMount, tick } from 'svelte';
  import { answerInChrome, browserAvailability, isGoogleChrome, type BrowserPrompt, type ModelAvailability } from './browser-ai';
  import PdfReader from './PdfReader.svelte';
  import QuestionDictation from './QuestionDictation.svelte';

  type Book = { id: string; title: string; pages: number };
  type OpenBook = Book & { labels: (string | null)[] };
  type Passage = { page: number; section: string; excerpt: string; anchors?: string[] };
  type Claim = {
    text: string;
    pages: number[];
    highlight_terms?: string[];
    page_highlights?: Record<number, string[]>;
  };
  type ModelEngine = 'Chrome AI' | 'Ollama';
  type HistoryEntry = {
    id: number;
    question: string;
    page: number | null;
    engine: ModelEngine | 'PDF';
    claims: Claim[];
  };
  type PendingAnswer = {
    source: string;
    question: string;
    page: number | null;
    query: RequestInit;
    evidence: Passage[];
    prompt?: BrowserPrompt;
  };
  type ImportEvent =
    | { type: 'pages'; processed: number; total: number }
    | { type: 'saving' }
    | { type: 'complete'; book: OpenBook }
    | { type: 'error'; message: string };

  let books = $state<Book[]>([]);
  let book = $state<OpenBook>();
  let page = $state(1);
  let anchors = $state<string[]>([]);
  let numbering = $state(localStorage.getItem('foliotrace-numbering') === 'label' ? 'label' : 'pdf');
  let preferredEngine = $state(localStorage.getItem('foliotrace-answer-engine') === 'ollama' ? 'ollama' : 'auto');
  let ollamaModel = $state<string>();
  let settingsDrawer: HTMLDialogElement;
  let settingsOpen = $state(false);
  let pressedOutside = false;
  let question = $state('');
  let scope = $state<'book' | 'page'>('book');
  let askedPage = $state<number>();
  let passages = $state<Passage[]>();
  let claims = $state<Claim[]>();
  let importing = $state(false);
  let importPercent = $state(0);
  let importStatus = $state('');
  let pagesProcessed = $state('');
  let dragDepth = $state(0);
  let fileInput: HTMLInputElement;
  let searching = $state(false);
  let progressText = $state('');
  let chromeState = $state<ModelAvailability>('unavailable');
  let downloadPercent = $state<number>();
  let pending = $state.raw<PendingAnswer>();
  let answerEngine = $state<HistoryEntry['engine']>();
  let savedAnswers = $state.raw<HistoryEntry[]>([]);
  let historyProblem = $state('');
  let historyStatus = $state('');
  let deletingAnswer = $state<number>();
  let historySummary = $state<HTMLElement>();
  let answerHeading = $state<HTMLHeadingElement>();
  let runningEngine = $state<'Chrome AI' | 'Ollama'>();
  let failedEngine = $state<'Chrome AI' | 'Ollama'>();
  let answerProblem = $state('');
  const setup = new URLSearchParams(location.search);
  const inChrome = isGoogleChrome();
  const chromeDetected = setup.get('chrome') === 'installed';
  let ollamaSetupFailed = $state(setup.get('ollama_setup') === 'unavailable');
  let answerAbort: AbortController | undefined;
  let error = $state('');
  let request = 0;
  let printedLabel = $derived(book?.labels[page - 1]);
  let pdfUrl = $derived(book ? `/api/books/${book.id}/pdf` : '');

  function openSettings() {
    pressedOutside = false;
    settingsDrawer.showModal();
    settingsOpen = true;
  }

  function outsideSettings(event: PointerEvent) {
    const { left, right, top, bottom } = settingsDrawer.getBoundingClientRect();
    return event.clientX < left || event.clientX > right || event.clientY < top || event.clientY > bottom;
  }

  function settingsPointerDown(event: PointerEvent) {
    pressedOutside = !('closedBy' in HTMLDialogElement.prototype) && event.target === settingsDrawer && outsideSettings(event);
  }

  function settingsPointerUp(event: PointerEvent) {
    if (pressedOutside && event.target === settingsDrawer && outsideSettings(event)) settingsDrawer.close();
    pressedOutside = false;
  }

  async function api<T>(url: string, init?: RequestInit): Promise<T> {
    const response = await fetch(url, init);
    if (!response.ok) {
      const problem = await response.json().catch(() => null);
      throw new Error(typeof problem?.detail === 'string' ? problem.detail : 'The request could not be completed.');
    }
    return response.json();
  }

  function report(problem: unknown) {
    error = problem instanceof Error ? problem.message : 'Something went wrong.';
  }

  onMount(() => {
    void api<{ ollama_model: string }>('/api/settings').then(settings => {
      ollamaModel = settings.ollama_model;
    }).catch(() => undefined);
    void (async () => {
      try {
        books = await api('/api/books');
        const id = new URLSearchParams(location.search).get('book') ?? books[0]?.id;
        if (id) await openBook(id, Number(new URLSearchParams(location.search).get('page')));
      } catch (problem) { report(problem); }
    })();
    return () => answerAbort?.abort();
  });

  async function openBook(id: string, initialPage = 1) {
    const current = ++request;
    error = '';
    searching = false;
    answerAbort?.abort();
    pending = undefined;
    answerEngine = undefined;
    runningEngine = undefined;
    failedEngine = undefined;
    answerProblem = '';
    downloadPercent = undefined;
    const [result, entries] = await Promise.all([
      api<OpenBook>(`/api/books/${id}`),
      api<HistoryEntry[]>(`/api/books/${id}/history`).catch(() => undefined),
    ]);
    if (current !== request) return;
    book = result;
    savedAnswers = entries ?? [];
    historyProblem = entries ? '' : 'Past questions could not be loaded.';
    historyStatus = '';
    deletingAnswer = undefined;
    passages = undefined;
    claims = undefined;
    question = '';
    askedPage = undefined;
    goTo(Number.isSafeInteger(initialPage) && initialPage > 0 ? Math.min(initialPage, result.pages) : 1);
  }

  async function saveAnswer(source: string, entry: Omit<HistoryEntry, 'id'>, current: number) {
    try {
      const saved = await api<HistoryEntry>(`${source}/history`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(entry),
      });
      if (current === request) savedAnswers = [saved, ...savedAnswers];
    } catch {
      if (current === request) historyProblem = 'This answer could not be saved to past questions.';
    }
  }

  async function reopenAnswer(entry: HistoryEntry) {
    pending = undefined;
    failedEngine = undefined;
    answerProblem = '';
    question = entry.question;
    askedPage = entry.page ?? undefined;
    claims = entry.claims;
    passages = undefined;
    answerEngine = entry.engine;
    scope = entry.page === null ? 'book' : 'page';
    if (entry.page !== null) goTo(entry.page);
    await tick();
    answerHeading?.focus();
  }

  async function deleteAnswer(entry: HistoryEntry) {
    if (!book || deletingAnswer !== undefined) return;
    const sourceBook = book;
    deletingAnswer = entry.id;
    historyProblem = '';
    historyStatus = '';
    try {
      await api(`/api/books/${sourceBook.id}/history/${entry.id}`, { method: 'DELETE' });
      if (book !== sourceBook) return;
      savedAnswers = savedAnswers.filter(saved => saved.id !== entry.id);
      historyStatus = 'Saved answer deleted.';
      historySummary?.focus();
    } catch {
      if (book === sourceBook) historyProblem = 'The saved answer could not be deleted.';
    } finally {
      if (book === sourceBook) deletingAnswer = undefined;
    }
  }

  function goTo(number: number, highlightTerms: string[] = []) {
    if (!book) return;
    page = Math.min(book.pages, Math.max(1, number));
    anchors = [...highlightTerms];
    history.replaceState(null, '', pageLink(page));
  }

  function pageLink(number: number) {
    return `?book=${book?.id}&page=${number}`;
  }

  function citation(number: number, mode: string) {
    const label = book?.labels[number - 1];
    return mode === 'label' && label ? `PDF label ${label}` : `PDF page ${number}`;
  }

  function isPdf(file: File) {
    return file.type === 'application/pdf' || /\.pdf$/i.test(file.name);
  }

  function chooseFile(event: Event) {
    const input = event.currentTarget as HTMLInputElement;
    const files = Array.from(input.files ?? []);
    input.value = '';
    if (files.length) importFiles(files);
  }

  function importFiles(files: File[]) {
    if (importing) return;
    if (files.length !== 1 || !isPdf(files[0])) {
      error = 'Choose one PDF file at a time.';
      return;
    }
    void importBook(files[0]);
  }

  function dragEnter(event: DragEvent) {
    if (event.dataTransfer?.types.includes('Files')) dragDepth += 1;
  }

  function allowFileDrop(event: DragEvent) {
    if (!event.dataTransfer?.types.includes('Files')) return;
    event.preventDefault();
    event.dataTransfer.dropEffect = importing ? 'none' : 'copy';
  }

  function dropFile(event: DragEvent) {
    if (!event.dataTransfer?.types.includes('Files')) return;
    event.preventDefault();
    dragDepth = 0;
    importFiles(Array.from(event.dataTransfer.files));
  }

  function pasteFile(event: ClipboardEvent) {
    const target = event.target;
    if (target instanceof HTMLElement &&
      (target.isContentEditable || target.closest('input, textarea'))) return;
    const files = Array.from(event.clipboardData?.files ?? []);
    if (!files.some(isPdf)) return;
    event.preventDefault();
    importFiles(files);
  }

  async function importBook(file: File) {
    const data = new FormData();
    data.append('file', file);
    importing = true;
    importPercent = 0;
    importStatus = 'Preparing PDF';
    pagesProcessed = '';
    error = '';
    try {
      const result = await streamImport(data);
      books = await api('/api/books');
      await openBook(result.id);
      importStatus = 'PDF import complete.';
    } catch (problem) {
      importStatus = '';
      report(problem);
    }
    finally { importing = false; }
  }

  async function streamImport(data: FormData): Promise<OpenBook> {
    const response = await fetch('/api/books/import', { method: 'POST', body: data });
    if (!response.ok || !response.body) throw new Error('The PDF import could not start.');

    const stream = response.body.pipeThrough(new TextDecoderStream()).getReader();
    let pending = '';
    try {
      while (true) {
        const { value, done } = await stream.read();
        if (done) break;
        const lines = (pending + value).split('\n');
        pending = lines.pop() ?? '';
        for (const line of lines) {
          if (!line) continue;
          const event: ImportEvent = JSON.parse(line);
          if (event.type === 'error') throw new Error(event.message);
          if (event.type === 'complete') {
            importPercent = 100;
            importStatus = 'Opening imported book';
            return event.book;
          }
          if (event.type === 'pages') {
            importStatus = 'Processing PDF pages';
            importPercent = Math.min(99, Math.floor(100 * event.processed / event.total));
            pagesProcessed = `${event.processed} of ${event.total} pages processed`;
          } else {
            importStatus = 'Saving the book and its search index';
          }
        }
      }
      throw new Error('The PDF import connection ended before completion.');
    } finally {
      await stream.cancel().catch(() => undefined);
      stream.releaseLock();
    }
  }

  function chromeClaims(response: unknown, evidence: Passage[]): Claim[] {
    const invalid = () => new Error('Chrome AI returned an answer with invalid citations.');
    if (!response || typeof response !== 'object' || !('claims' in response)) throw invalid();
    const results = response.claims;
    if (!Array.isArray(results) || results.length > 3) throw invalid();
    return results.map((item: unknown) => {
      if (!item || typeof item !== 'object' || !('text' in item) || !('passage_ids' in item)) throw invalid();
      const { text, passage_ids: ids } = item;
      if (typeof text !== 'string' || !text.trim() || !Array.isArray(ids) || !ids.length || ids.length > 5) throw invalid();
      const page_highlights: Record<number, string[]> = {};
      for (const id of new Set<unknown>(ids)) {
        if (typeof id !== 'number' || !Number.isInteger(id) || id < 1 || id > evidence.length) throw invalid();
        const passage = evidence[id - 1];
        (page_highlights[passage.page] ??= []).push(...(passage.anchors ?? [passage.excerpt]));
      }
      return { text: text.trim(), pages: Object.keys(page_highlights).map(Number), page_highlights };
    });
  }

  async function generate(engine: ModelEngine) {
    const selected = pending;
    if (!selected || (engine === 'Chrome AI' && !selected.prompt)) return;
    const current = request;
    const controller = new AbortController();
    answerAbort = controller;
    searching = true;
    runningEngine = engine;
    failedEngine = undefined;
    answerProblem = '';
    downloadPercent = undefined;
    progressText = engine === 'Chrome AI' && chromeState !== 'available'
      ? 'Preparing Chrome AI…' : `Generating an answer with ${engine}…`;
    try {
      const result = engine === 'Chrome AI' && selected.prompt
        ? chromeClaims(await answerInChrome(selected.prompt, controller.signal, fraction => {
            if (current !== request || controller.signal.aborted) return;
            downloadPercent = Math.floor(fraction * 100);
            progressText = fraction < 1 ? 'Downloading the Chrome AI model…' : 'Generating an answer with Chrome AI…';
          }), selected.evidence)
        : (await api<{ claims: Claim[] }>(`${selected.source}/answer`, { ...selected.query, signal: controller.signal })).claims;
      if (current !== request || controller.signal.aborted) return;
      claims = result;
      answerEngine = engine;
      if (engine === 'Ollama') ollamaSetupFailed = false;
      pending = undefined;
      if (engine === 'Chrome AI') chromeState = 'available';
      await saveAnswer(selected.source, {
        question: selected.question, page: selected.page, engine, claims: result,
      }, current);
    } catch (problem) {
      if (current !== request || controller.signal.aborted) return;
      failedEngine = engine;
      answerProblem = engine === 'Chrome AI'
        ? 'Chrome AI could not answer. You can try Ollama with the same question.'
        : (problem instanceof Error ? problem.message : 'Ollama could not answer. Start Ollama and retry.');
    } finally {
      if (current === request) {
        searching = false;
        runningEngine = undefined;
        downloadPercent = undefined;
      }
    }
  }

  async function ask(event: SubmitEvent) {
    event.preventDefault();
    if (!book || !question.trim() || searching) return;
    const current = ++request;
    const sourcePage = scope === 'page' ? page : null;
    const askedQuestion = question.trim();
    askedPage = sourcePage ?? undefined;
    searching = true;
    pending = undefined;
    passages = undefined;
    claims = undefined;
    answerEngine = undefined;
    failedEngine = undefined;
    answerProblem = '';
    error = '';
    progressText = sourcePage ? `Searching PDF page ${sourcePage}…` : 'Searching the book…';
    const source = `/api/books/${book.id}`;
    const query = {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ text: askedQuestion, page: sourcePage }),
    };
    try {
      const availability = preferredEngine === 'ollama' ? 'unavailable' : await browserAvailability();
      if (current !== request) return;
      chromeState = availability;
      const result = await api<{ passages: Passage[]; claims?: Claim[]; browser_prompt?: BrowserPrompt }>(
        `${source}/ask${availability === 'unavailable' ? '' : '?browser=true'}`, query,
      );
      if (current !== request) return;
      passages = result.passages;
      if (result.claims || !passages.length) {
        claims = result.claims ?? [];
        answerEngine = 'PDF';
        await saveAnswer(source, {
          question: askedQuestion, page: sourcePage, engine: 'PDF', claims,
        }, current);
        return;
      }
      pending = { source, question: askedQuestion, page: sourcePage, query, evidence: result.passages, prompt: result.browser_prompt };
      if (!result.browser_prompt) await generate('Ollama');
      else if (availability === 'available') await generate('Chrome AI');
    } catch (problem) {
      if (current === request) report(problem);
    } finally {
      if (current === request) searching = false;
    }
  }

</script>

{#snippet chromeRecovery()}
  {#if !inChrome}
    {#if chromeDetected}
      <p>Open Foliotrace in Google Chrome to try Chrome AI.</p>
    {:else}
      <p><a href="https://www.google.com/chrome/" target="_blank" rel="noopener">Download Google Chrome</a> if needed, then open Foliotrace in Chrome to check whether on-device AI is available.</p>
    {/if}
  {/if}
{/snippet}

{#snippet citationLink(number: number, highlightTerms?: string[])}
  <a href={pageLink(number)} onclick={(event) => {
    if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
    event.preventDefault();
    goTo(number, highlightTerms ?? []);
    document.getElementById('reader-title')?.focus();
  }}>{citation(number, numbering)}</a>
{/snippet}

<svelte:window onpaste={pasteFile} />

<a href="#main-content" class="skip-link">Skip to content</a>
<header class="top">
  <div class="top-inner">
    <h1 class="brand"><img src="/logo.svg" alt="" width="36" height="36" />Foliotrace</h1>
    <div class="book-picker">
      <label class="sr-only" for="active-book">Book</label>
      <select id="active-book" name="book" value={book?.id ?? ''} title={book?.title ?? ''}
        disabled={!books.length}
        onchange={(event) => void openBook(event.currentTarget.value).catch(report)}>
        <button type="button"><selectedcontent></selectedcontent></button>
        <option value="" disabled>{books.length ? 'Choose a book' : 'No books imported'}</option>
        {#each books as entry (entry.id)}
          <option value={entry.id}>{entry.title}</option>
        {/each}
      </select>
    </div>
    <input bind:this={fileInput} type="file" accept=".pdf,application/pdf" onchange={chooseFile} hidden />
    <button
      class={['pdf-import choose-pdf', { dragging: dragDepth > 0 && !importing }]}
      type="button" disabled={importing} aria-labelledby="pdf-import-label" aria-describedby="pdf-import-help"
      onclick={() => fileInput.click()}
      ondragenter={dragEnter}
      ondragover={allowFileDrop}
      ondragleave={() => { dragDepth = Math.max(0, dragDepth - 1); }}
      ondrop={dropFile}
    >
      <span id="pdf-import-label">{dragDepth > 0 && !importing ? 'Drop PDF' : 'Import PDF'}</span>
      <span id="pdf-import-help" class="import-help">{dragDepth > 0 && !importing ? 'Release to import' : 'Drop or paste a PDF'}</span>
    </button>
    <button class="settings-toggle" type="button" aria-haspopup="dialog" aria-controls="settings-drawer"
      aria-expanded={settingsOpen} onclick={openSettings}>Settings</button>
  </div>
</header>

<dialog id="settings-drawer" class="settings-drawer" bind:this={settingsDrawer}
  aria-labelledby="settings-title" closedby="any" onclose={() => { settingsOpen = false; }}
  onpointerdown={settingsPointerDown} onpointerup={settingsPointerUp}
  onpointercancel={() => { pressedOutside = false; }}>
  <div class="drawer-header">
    <h2 id="settings-title">Settings</h2>
    <form method="dialog">
      <!-- svelte-ignore a11y_autofocus (Focus is moved only when the user opens the modal.) -->
      <button type="submit" autofocus>Close</button>
    </form>
  </div>
  <div class="drawer-content">
    <div class="setting">
      <label for="page-numbering">Page numbering</label>
      <select id="page-numbering" name="numbering" bind:value={numbering} aria-describedby="numbering-help"
        onchange={(event) => localStorage.setItem('foliotrace-numbering', event.currentTarget.value)}>
        <option value="pdf">PDF pages</option>
        <option value="label">Book pages (PDF labels)</option>
      </select>
      <p id="numbering-help">PDF page numbers count from the first page of the file. Book pages use labels embedded in the PDF when available.</p>
    </div>
    <div class="setting">
      <label for="answer-engine">Answer engine</label>
      <select id="answer-engine" name="engine" bind:value={preferredEngine} aria-describedby="answer-engine-help"
        onchange={(event) => localStorage.setItem('foliotrace-answer-engine', event.currentTarget.value)}>
        <option value="auto">Automatic (Chrome Prompt API)</option>
        <option value="ollama">Ollama{ollamaModel ? ` (${ollamaModel})` : ''}</option>
      </select>
      <p id="answer-engine-help">Automatic uses the <a href="https://developer.chrome.com/docs/ai/prompt-api" target="_blank" rel="noopener">Chrome Prompt API<span class="sr-only"> (opens in a new tab)</span></a> (Gemini Nano) when available. Otherwise, it uses Ollama.</p>
    </div>
  </div>
</dialog>

<main id="main-content" tabindex="-1">
  <span class="sr-only" role="status">{importStatus}</span>
  {#if importing}
    <div class="loading-progress import-progress">
      <label for="import-progress">PDF import</label>
      <progress id="import-progress" max="100" value={importPercent} aria-describedby="import-stage"></progress>
      <span id="import-stage">{importStatus}{pagesProcessed ? ` · ${pagesProcessed}` : ''}</span>
      <span aria-hidden="true">{importPercent}%</span>
    </div>
  {/if}
  {#if error}<p class="error" role="alert">{error}</p>{/if}
  {#if ollamaSetupFailed}
    <div role="status">
      <p>Ollama did not pass the setup check. PDF search is available. See the launcher output for details.</p>
      {@render chromeRecovery()}
    </div>
  {/if}
  {#if book}
    <div class="workspace">
      <section class="questions" aria-labelledby="questions-title">
        <h2 id="questions-title">Ask this book</h2>
        <form aria-labelledby="questions-title" onsubmit={ask}>
          <label for="question">Question about {book.title}</label>
          <textarea id="question" bind:value={question} required maxlength="2000" rows="3"></textarea>
          {#key book.id}
            <QuestionDictation disabled={searching} ontranscript={(transcript) => {
              const combined = [question.trimEnd(), transcript].filter(Boolean).join(' ');
              question = combined.slice(0, 2000);
              return combined.length <= 2000;
            }} />
          {/key}
          <fieldset class="question-scope">
            <legend>Search scope</legend>
            <div class="scope-options">
              <label><input type="radio" name="scope" value="book" bind:group={scope} /> Whole book</label>
              <label><input type="radio" name="scope" value="page" bind:group={scope} /> Current page (PDF page {page})</label>
            </div>
          </fieldset>
          <button type="submit" disabled={searching || !question.trim()}>{scope === 'book' ? 'Ask book' : 'Ask page'}</button>
        </form>
        <p role="status" class={{ 'sr-only': !searching }}>
          {searching ? progressText
            : (claims?.length ? 'Answer ready.' : (claims ? (askedPage ? `Insufficient evidence on PDF page ${askedPage}.` : 'Insufficient evidence in this book.') : ''))}
        </p>
        {#if searching && downloadPercent !== undefined && downloadPercent < 100}
          <div class="loading-progress">
            <label for="chrome-model-progress">Chrome AI model download</label>
            <progress id="chrome-model-progress" max="100" value={downloadPercent}></progress>
            <span aria-hidden="true">{downloadPercent}%</span>
          </div>
        {/if}
        {#if runningEngine === 'Chrome AI'}
          <button type="button" onclick={() => answerAbort?.abort()}>Stop Chrome AI</button>
        {/if}
        {#if pending && !searching}
          {#if answerProblem}<p role="alert">{answerProblem}</p>{/if}
          {#if failedEngine === 'Ollama' && !ollamaSetupFailed}{@render chromeRecovery()}{/if}
          {#if pending.prompt && failedEngine !== 'Chrome AI'}
            {#if chromeState !== 'available'}<p>Chrome AI needs a one-time model download.</p>{/if}
            <button type="button" onclick={() => generate('Chrome AI')}>{chromeState === 'available' ? 'Answer with Chrome AI' : 'Set up Chrome AI and answer'}</button>
          {/if}
          <button type="button" onclick={() => generate('Ollama')}>{failedEngine === 'Ollama' ? 'Retry with Ollama' : 'Answer with Ollama'}</button>
        {/if}
        {#if claims}
          <h3 tabindex="-1" bind:this={answerHeading}>{askedPage ? `Answer about PDF page ${askedPage}` : 'Answer'}</h3>
          {#if answerEngine && claims.length}
            <p>{answerEngine === 'PDF' ? 'Answered from the PDF' : `Answered with ${answerEngine}`}</p>
          {/if}
          {#each claims as claim (claim)}
            <p class="answer-claim">
              {claim.text}
              {#each claim.pages as number (number)}
                {@render citationLink(number, claim.highlight_terms ?? claim.page_highlights?.[number])}
              {/each}
            </p>
          {:else}
            <p>{askedPage ? 'This page has insufficient evidence to answer the question.' : 'I couldn’t find enough evidence in this book to answer that question.'}</p>
          {/each}
        {/if}
        {#if passages?.length}
          <h3>{askedPage ? `Passages from PDF page ${askedPage}` : 'Passages from the book'}</h3>
            <ol>
              {#each passages as passage (passage)}
                <li>
                  {#if passage.section}<strong>{passage.section}</strong>{/if}
                  {@render citationLink(passage.page, [passage.excerpt])}
                  <p>{passage.excerpt}</p>
                </li>
              {/each}
            </ol>
        {/if}
        <details class="question-history">
          <summary bind:this={historySummary}>Past questions ({savedAnswers.length})</summary>
          {#if savedAnswers.length}
            <ul>
              {#each savedAnswers as entry (entry.id)}
                <li>
                  <strong>{entry.question}</strong>
                  <small>{entry.page ? `PDF page ${entry.page}` : 'Whole book'} · {entry.engine}</small>
                  <div class="history-actions">
                    <button type="button" disabled={searching} aria-label={`Open answer to: ${entry.question}`} onclick={() => reopenAnswer(entry)}>Open answer</button>
                    <button type="button" disabled={deletingAnswer !== undefined} aria-label={`Delete saved answer to: ${entry.question}`} onclick={() => deleteAnswer(entry)}>Delete</button>
                  </div>
                </li>
              {/each}
            </ul>
          {:else}
            <p>No saved questions for this book yet.</p>
          {/if}
        </details>
        {#if historyProblem}<p role="alert">{historyProblem}</p>{/if}
        <p class="sr-only" role="status">{historyStatus}</p>
      </section>

      <section class="reader" aria-labelledby="reader-title">
        <h2 id="reader-title" tabindex="-1">PDF reader</h2>
        <div class="toolbar">
          <div class="navigation">
            <button type="button" disabled={page === 1} onclick={() => goTo(page - 1)}>Previous</button>
            <button type="button" disabled={page === book.pages} onclick={() => goTo(page + 1)}>Next</button>
            <form onsubmit={(event) => {
              event.preventDefault();
              const value = Number(new FormData(event.currentTarget).get('page'));
              if (Number.isSafeInteger(value)) goTo(value);
            }}>
              <label>Go to PDF page <input name="page" type="number" min="1" max={book.pages} value={page} required /></label>
              <button type="submit">Go</button>
            </form>
          </div>
          <p aria-live="polite">PDF page {page} of {book.pages}{printedLabel ? ` · PDF label ${printedLabel}` : ''}</p>
          <a href={`${pdfUrl}#page=${page}`} target="_blank" rel="noopener">Open original PDF</a>
        </div>
        {#key pdfUrl}<PdfReader url={pdfUrl} {page} {anchors} />{/key}
      </section>
    </div>
  {:else}
    <p class="empty-library">Import a PDF to search its text and open citations on the original pages.</p>
  {/if}
</main>
