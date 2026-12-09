<script lang="ts">
  import { onMount, tick } from 'svelte';
  import { MediaQuery } from 'svelte/reactivity';
  import { answerInChrome, browserAvailability, isGoogleChrome, type BrowserPrompt, type ModelAvailability } from './browser-ai';
  import LibraryDrawer from './LibraryDrawer.svelte';
  import { draftClaims, ndjson } from './answer-stream';
  import { answerMarkdown, highlightsFileName, highlightsMarkdown } from './markdown';
  import { historyRelated, relatedPassages, shortExcerpt } from './related-passages';
  import { blockFromId, highlightAnchor, inReadingOrder, matchSnippet, MAX_NOTE, MAX_QUOTE, quoteContext, withHighlight, type HighlightHit, type SavedHighlight } from './highlights';
  import { normalize, type Anchor, type QuoteAnchor } from './text-match';
  import { findPublisherPage, pageChoices, publisherPages, type PageLookup, type PageMarker } from './page-markers';
  import EpubReader from './EpubReader.svelte';
  import type { LinkTarget } from './epub-content';
  // Type only: the PDF reader and PDF.js load when the first PDF opens.
  import type { OutlineItem } from './PdfReader.svelte';
  import QuestionDictation from './QuestionDictation.svelte';

  type BookFormat = 'pdf' | 'epub';
  // For an EPUB, `pages` counts its locations and `last_page` is a location.
  type Book = { id: string; title: string; pages: number; format: BookFormat; last_page: number | null };
  type ContentsEntry = { title: string; depth: number; location: number; block: number };
  type OpenBook = Book & {
    labels: (string | null)[];
    contents?: ContentsEntry[];
    creators?: string[];
    /** EPUB publisher page labels, in reading order. */
    page_markers?: PageMarker[];
  };
  type Passage = { page: number; section: string; excerpt: string; anchors?: string[] };
  // `snippet` marks matched words with U+0002 and U+0003.
  type FindResult = { page: number; section: string; passage: string; snippet: string };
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
    /** 'PDF' and 'EPUB' mark answers read directly from the book. */
    engine: ModelEngine | 'PDF' | 'EPUB';
    claims: Claim[];
    /** Passages kept with an abstention; absent on answers and older entries. */
    related?: Passage[];
  };
  type PendingAnswer = {
    source: string;
    question: string;
    page: number | null;
    query: RequestInit;
    evidence: Passage[];
    prompt?: BrowserPrompt;
  };
  type Retrieval = { method: 'hybrid' | 'bm25'; fallback: string | null; message: string | null };
  type ImportEvent =
    | { type: 'pages'; processed: number; total: number }
    | { type: 'progress'; unit: string; processed: number; total: number }
    | { type: 'saving' }
    | { type: 'complete'; book: OpenBook }
    | { type: 'error'; message: string };

  type SemanticJob = {
    status: 'queued' | 'running' | 'paused' | 'failed' | 'complete';
    indexed: number;
    total: number;
    model: string;
    error: string | null;
    /** The worker is still handling this book's job. */
    working: boolean;
  };
  type SemanticState = { enabled: boolean; hybrid: boolean; model: string; batch_size: number; books: Record<string, SemanticJob> };

  type AnswerEvent =
    | { type: 'delta'; text: string }
    | { type: 'answer'; claims: Claim[] }
    | { type: 'error'; message: string };

  // Three columns from 75rem, reader + answers from 48rem, tabs below that.
  const wide = new MediaQuery('min-width: 75rem', true);
  const narrow = new MediaQuery('max-width: 47.99rem', false);

  let books = $state<Book[]>([]);
  let book = $state<OpenBook>();
  let page = $state(1);
  let returnPage = $state<number>();
  // Reading positions the server already has, and the one waiting to be sent.
  const savedPositions = new Map<string, number>();
  const positionWrites = new Map<string, Promise<void>>();
  let pendingPosition: { id: string; page: number } | undefined;
  let positionTimer: ReturnType<typeof setTimeout> | undefined;
  let anchors = $state<Anchor[]>([]);
  /** What the reader says when `anchors` can't be placed, for saved highlights. */
  let missingNote = $state<string>();
  /** The EPUB block to scroll to; a new object scrolls again. */
  let epubTarget = $state<{ block: number }>();
  /** A publisher page that needs a choice: a repeated label or a missing one. */
  let publisherLookup = $state<{ query: string; result: PageLookup }>();
  let publisherMessage = $state<HTMLElement>();
  let findQuery = $state('');
  let findResults = $state<FindResult[]>();
  let findStatus = $state('');
  let findMarks = $state<string[]>([]);
  let activeFind = $state<FindResult>();
  let foundQuery = '';
  let finding = 0;
  let outline = $state<OutlineItem[]>([]);
  let numbering = $state(localStorage.getItem('foliotrace-numbering') === 'pdf' ? 'pdf' : 'label');
  let preferredEngine = $state(localStorage.getItem('foliotrace-answer-engine') === 'ollama' ? 'ollama' : 'auto');
  let ollamaModel = $state<string>();
  let maxUploadMb = $state<number>();
  let settingsDrawer: HTMLDialogElement;
  let settingsOpen = $state(false);
  let libraryOpen = $state(false);
  let semantic = $state<SemanticState>();
  let semanticProblem = $state('');
  let semanticSettingProblem = $state('');
  let semanticBusy = $state(false);
  let semanticRevision = 0;
  let semanticRefreshing = false;
  let pressedOutside = false;
  let question = $state('');
  let scope = $state<'book' | 'page'>('book');
  let askedPage = $state<number>();
  let passages = $state<Passage[]>();
  let claims = $state<Claim[]>();
  /** Related passages of a reopened abstention; it is not searched again. */
  let savedRelated = $state<Passage[]>();
  let relatedDisclosure: HTMLDetailsElement | undefined = $state();
  /** Claim texts the model has written so far, before citations are checked. */
  let draft = $state<string[]>();
  // The question the shown answer belongs to; the text box may hold a new one.
  let answeredQuestion = $state('');
  let copyStatus = $state<'copied' | 'failed'>();
  let copyMessage = $state('');
  let copyTimer: ReturnType<typeof setTimeout> | undefined;
  let copyAttempt = 0;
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
  let stopped = $state(false);
  let answerEngine = $state<HistoryEntry['engine']>();
  let answerModel = $state<string>();
  let savedAnswers = $state.raw<HistoryEntry[]>([]);
  let renaming = $state(false);
  let renameTitle = $state('');
  let renameProblem = $state('');
  let savingTitle = $state(false);
  let deleting = $state(false);
  let libraryStatus = $state('');
  let deleteDialog: HTMLDialogElement;
  let deleteTarget = $state<{ id: string; title: string; format: BookFormat; answerCount: number; highlightCount: number }>();
  let highlights = $state.raw<SavedHighlight[]>([]);
  /** Selected text waiting for Save highlight, with an optional note. */
  let draftHighlight = $state<QuoteAnchor & { page: number; block?: number }>();
  let draftNote = $state('');
  let draftProblem = $state('');
  let savingHighlight = $state(false);
  /** Why the Highlight button did nothing, such as no selected text. */
  let highlightHint = $state('');
  let pressedSelection: ReturnType<typeof readerSelection> | undefined;
  let editingHighlight = $state<number>();
  let editNote = $state('');
  let savingNote = $state(false);
  let deletingHighlight = $state<number>();
  let highlightsProblem = $state('');
  let highlightsStatus = $state('');
  // Search across every book's saved quotes and notes. The results stay while
  // the reader opens them, switching books as needed.
  let highlightQuery = $state('');
  let submittedHighlightQuery = '';
  let searchedHighlightQuery = $state('');
  let highlightHits = $state.raw<HighlightHit[]>();
  let highlightSearchStatus = $state('');
  let activeHighlightHit = $state<number>();
  let highlightSearchRequest = 0;
  let historyProblem = $state('');
  let historyStatus = $state('');
  let deletingAnswer = $state<number>();
  let answerHeading = $state<HTMLHeadingElement>();
  let historyHeading = $state<HTMLHeadingElement>();
  let runningEngine = $state<ModelEngine>();
  let failedEngine = $state<ModelEngine>();
  let answerProblem = $state('');
  /** Why a hybrid search fell back to keyword search, if it did. */
  let retrievalNote = $state('');
  let tab = $state<'ask' | 'read'>('ask');
  let askTab = $state<HTMLButtonElement>();
  let readTab = $state<HTMLButtonElement>();
  const setup = new URLSearchParams(location.search);
  const inChrome = isGoogleChrome();
  const chromeDetected = setup.get('chrome') === 'installed';
  let ollamaSetupFailed = $state(setup.get('ollama_setup') === 'unavailable');
  let answerAbort: AbortController | undefined;
  let error = $state('');
  let request = 0;
  let isEpub = $derived(book?.format === 'epub');
  let pdfUrl = $derived(book && !isEpub ? `/api/books/${book.id}/pdf` : '');
  // The PDF reader and PDF.js are a separate chunk, loaded the first time a
  // PDF is opened, so a session with only EPUBs never downloads them.
  type PdfReaderComponent = typeof import('./PdfReader.svelte').default;
  let PdfReader = $state.raw<PdfReaderComponent>();
  let pdfReaderLoad: Promise<void> | undefined;
  let pdfReaderFailed = $state(false);

  function loadPdfReader() {
    pdfReaderFailed = false;
    pdfReaderLoad ??= import('./PdfReader.svelte').then(module => { PdfReader = module.default; }, () => {
      // Release the in-flight promise so a transient failure can be retried.
      pdfReaderLoad = undefined;
      pdfReaderFailed = true;
    });
    return pdfReaderLoad;
  }

  function retryPdfReader() {
    // The failed-state buttons disappear while the next attempt is pending.
    document.getElementById('reader-title')?.focus();
    void loadPdfReader();
  }

  // Whichever book is open when the chunk arrives is the one it shows.
  $effect(() => {
    if (pdfUrl && !PdfReader) void loadPdfReader();
  });
  /** "page" or "location", for sentences about the current book. */
  let unit = $derived(isEpub ? 'location' : 'page');
  let related = $derived(
    claims?.length === 0 && !searching && !stopped && !answerProblem
      ? relatedPassages(passages ?? savedRelated)
      : [],
  );
  let currentSection = $derived(sectionOf(page, epubTarget?.block));
  /** Saved highlights the reader marks on the shown page or location. */
  let pageHighlights = $derived(highlights.filter(entry => entry.page === page).map(highlightAnchor));
  let sources = $derived.by(() => {
    const list: { page: number; terms: string[] }[] = [];
    for (const claim of claims ?? []) {
      for (const number of claim.pages) {
        if (!list.some(source => source.page === number)) {
          list.push({ page: number, terms: claim.highlight_terms ?? claim.page_highlights?.[number] ?? [] });
        }
      }
    }
    return list;
  });

  $effect(() => {
    // Keep the current section visible in the contents list as pages turn.
    void currentSection;
    void tick().then(() => {
      // Leave the find results in view while the reader steps through them.
      if (document.activeElement?.closest('.find')) return;
      document.querySelector('.contents [aria-current="location"]')
        ?.scrollIntoView({ block: 'nearest', container: 'nearest' } as ScrollIntoViewOptions);
    });
  });

  function sectionOf(number: number, block?: number) {
    return outline.findLast(item => item.page < number
      || (item.page === number && (block === undefined || (item.block ?? 0) <= block)));
  }

  function label(number: number) {
    return book?.labels[number - 1] ?? undefined;
  }

  /** Short visible page name, following the numbering setting. */
  function pageName(number: number, mode = numbering) {
    if (isEpub) return `Location ${number}`;
    const printed = label(number);
    return mode === 'label' && printed ? `p. ${printed}` : `PDF p. ${number}`;
  }

  /** Unambiguous page name for screen readers and titles. */
  function pageTitle(number: number, mode = numbering) {
    if (isEpub) return `location ${number}`;
    const printed = label(number);
    return mode === 'label' && printed ? `page ${printed} (PDF page ${number})` : `PDF page ${number}`;
  }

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

  function tooLargeMessage() {
    return maxUploadMb
      ? `The file is larger than the ${maxUploadMb} MB import limit.`
      : 'The file is larger than the import limit.';
  }

  /** Contents entries as the outline the reader and answers use. */
  function epubOutline(entries: ContentsEntry[] = []): OutlineItem[] {
    return entries.map(entry => ({ title: entry.title, page: entry.location, depth: entry.depth, block: entry.block }));
  }

  /** Where the reader is in a library entry, or how long the book is. */
  function progressHint(entry: Book) {
    const epub = entry.format === 'epub';
    if (entry.last_page && entry.last_page > 1) {
      return `${epub ? 'Location' : 'PDF page'} ${entry.last_page} of ${entry.pages}`;
    }
    const noun = epub ? 'location' : 'page';
    return `${entry.pages} ${entry.pages === 1 ? noun : `${noun}s`}`;
  }

  async function failure(response: Response, fallback: string) {
    const problem = await response.json().catch(() => null);
    return new Error(typeof problem?.detail === 'string' ? problem.detail : fallback);
  }

  async function api<T>(url: string, init?: RequestInit): Promise<T> {
    const response = await fetch(url, init);
    if (!response.ok) throw await failure(response, 'The request couldn’t be completed.');
    return response.json();
  }

  function report(problem: unknown) {
    error = problem instanceof Error ? problem.message : 'Something went wrong.';
  }

  function pageFromUrl() {
    const number = Number(new URLSearchParams(location.search).get('page'));
    return Number.isSafeInteger(number) && number > 0 ? number : undefined;
  }

  function blockFromUrl() {
    const value = new URLSearchParams(location.search).get('block');
    const number = value === null ? -1 : Number(value);
    return value !== '' && Number.isSafeInteger(number) && number >= 0 && number <= 1_000_000
      ? number : undefined;
  }

  onMount(() => {
    void api<{ ollama_model: string; max_upload_mb: number }>('/api/settings').then(settings => {
      ollamaModel = settings.ollama_model;
      maxUploadMb = settings.max_upload_mb;
    }).catch(() => undefined);
    void refreshSemantic();
    void (async () => {
      try {
        books = await api('/api/books');
        const id = new URLSearchParams(location.search).get('book') ?? books[0]?.id;
        if (id) await openBook(id, pageFromUrl(), 'replace', blockFromUrl());
      } catch (problem) { report(problem); }
    })();
    const popState = () => {
      const id = new URLSearchParams(location.search).get('book');
      const number = pageFromUrl();
      returnPage = undefined;
      publisherLookup = undefined;
      if (id && id !== book?.id) {
        void openBook(id, number, 'restore', blockFromUrl()).catch(report);
      } else if (book) {
        page = Math.min(book.pages, number ?? savedPositions.get(book.id) ?? book.last_page ?? 1);
        anchors = [];
        const block = book.format === 'epub' && number === page ? blockFromUrl() : undefined;
        epubTarget = block === undefined ? undefined : { block };
        findMarks = [];
        activeFind = undefined;
      }
    };
    addEventListener('popstate', popState);
    // Phones may discard a hidden tab without firing pagehide.
    const leave = () => { if (document.visibilityState === 'hidden') flushPosition(); };
    const hide = () => flushPosition();
    document.addEventListener('visibilitychange', leave);
    addEventListener('pagehide', hide);
    return () => {
      answerAbort?.abort();
      resetCopyFeedback();
      flushPosition();
      removeEventListener('popstate', popState);
      document.removeEventListener('visibilitychange', leave);
      removeEventListener('pagehide', hide);
    };
  });

  // Remember the page a few moments after the reader stops on it.
  $effect(() => {
    if (!book) return;
    const position = { id: book.id, page };
    if (savedPositions.get(position.id) === position.page) {
      if (pendingPosition?.id === position.id) {
        clearTimeout(positionTimer);
        pendingPosition = undefined;
      }
      return;
    }
    clearTimeout(positionTimer);
    pendingPosition = position;
    positionTimer = setTimeout(() => flushPosition(), 800);
  });

  function flushPosition() {
    clearTimeout(positionTimer);
    const position = pendingPosition;
    pendingPosition = undefined;
    if (!position) return;
    savedPositions.set(position.id, position.page);
    books = books.map(entry => entry.id === position.id ? { ...entry, last_page: position.page } : entry);
    const previous = positionWrites.get(position.id) ?? Promise.resolve();
    const write = previous.then(async () => {
      try {
        await api(`/api/books/${position.id}/position`, {
          method: 'PUT',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ page: position.page }),
          keepalive: true,
        });
      } catch {
        if (positionWrites.get(position.id) === write) savedPositions.delete(position.id);
      } finally {
        if (positionWrites.get(position.id) === write) positionWrites.delete(position.id);
      }
    });
    positionWrites.set(position.id, write);
  }

  // A page from the URL (a link, a reload, Back or Forward) wins over the
  // saved reading position, which is used only when no page is given.
  async function openBook(id: string, initialPage?: number, navigation: 'replace' | 'push' | 'restore' = 'replace', initialBlock?: number) {
    flushPosition();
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
    stopped = false;
    const pendingWrite = positionWrites.get(id);
    if (initialPage === undefined) await pendingWrite;
    const [result, entries, saved] = await Promise.all([
      api<OpenBook>(`/api/books/${id}`),
      api<HistoryEntry[]>(`/api/books/${id}/history`).catch(() => undefined),
      api<SavedHighlight[]>(`/api/books/${id}/highlights`).catch(() => undefined),
    ]);
    if (current !== request) return;
    if (navigation === 'restore' && new URLSearchParams(location.search).get('book') !== id) return;
    flushPosition();
    if (book?.id !== result.id) {
      outline = [];
      findQuery = '';
      clearFind();
      renaming = false;
      renameProblem = '';
      publisherLookup = undefined;
      draftHighlight = undefined;
      editingHighlight = undefined;
      highlightHint = '';
    }
    book = result;
    highlights = inReadingOrder(saved ?? []);
    highlightsProblem = saved ? '' : 'Highlights couldn’t be loaded.';
    highlightsStatus = '';
    deletingHighlight = undefined;
    if (result.format === 'epub') outline = epubOutline(result.contents);
    savedAnswers = entries ?? [];
    retrievalNote = '';
    historyProblem = entries ? '' : 'Past questions couldn’t be loaded.';
    historyStatus = '';
    deletingAnswer = undefined;
    passages = undefined;
    savedRelated = undefined;
    claims = undefined;
    question = '';
    answeredQuestion = '';
    resetCopyFeedback();
    askedPage = undefined;
    returnPage = undefined;
    if ((initialPage === undefined || !pendingWrite) && !positionWrites.has(id)) {
      savedPositions.set(id, result.last_page ?? 1);
    }
    const requested = initialPage ?? savedPositions.get(id) ?? result.last_page ?? 1;
    page = Math.min(requested, result.pages);
    anchors = [];
    missingNote = undefined;
    const block = result.format === 'epub' && initialPage === page ? initialBlock : undefined;
    epubTarget = block === undefined ? undefined : { block };
    if (navigation === 'push') history.pushState(null, '', pageLink(page, block));
    else if (navigation === 'replace') history.replaceState(null, '', pageLink(page, block));
  }

  const passageCount = new Intl.NumberFormat('en');

  function semanticText(job: SemanticJob) {
    const progress = `${passageCount.format(job.indexed)} / ${passageCount.format(job.total)} passages`;
    switch (job.status) {
      case 'complete': return semantic && job.model !== semantic.model
        ? `Built with ${job.model} · Check to rebuild with ${semantic.model}`
        : `Ready · ${passageCount.format(job.total)} passages`;
      case 'running': return `Indexing · ${progress}`;
      case 'queued': return semantic?.enabled
        ? `Waiting for another book · ${progress}`
        : `Waiting until semantic indexing is turned on · ${progress}`;
      case 'paused': return job.working ? `Pausing after this batch · ${progress}` : `Paused · ${progress}`;
      case 'failed': return `Stopped · ${progress}`;
    }
  }

  function semanticActive(state: SemanticState | undefined) {
    return Object.values(state?.books ?? {}).some(job =>
      job.working || (state?.enabled && (job.status === 'queued' || job.status === 'running')));
  }

  async function refreshSemantic() {
    if (semanticBusy || semanticRefreshing) return;
    semanticRefreshing = true;
    const revision = semanticRevision;
    try {
      const previous = semantic?.books;
      const next = await api<SemanticState>('/api/semantic-index');
      if (revision !== semanticRevision) return;
      // Announce when a book's build ends while the page is open.
      for (const [id, job] of Object.entries(next.books)) {
        const before = previous?.[id];
        if (!before || before.status === job.status) continue;
        const title = books.find(entry => entry.id === id)?.title ?? 'this book';
        if (job.status === 'complete') libraryStatus = `Semantic index ready for “${title}”.`;
        else if (job.status === 'failed') libraryStatus = `Semantic indexing stopped for “${title}”.`;
      }
      semantic = next;
    } catch {
      // Keep the last known state; the next poll or action tries again.
    } finally {
      semanticRefreshing = false;
    }
  }

  // Poll while a build is queued, running or finishing its last batch.
  $effect(() => {
    if (semantic && !semanticActive(semantic)) return;
    const timer = setInterval(() => void refreshSemantic(), 2000);
    return () => clearInterval(timer);
  });

  async function setSemanticIndexing(input: HTMLInputElement, setting: 'enabled' | 'hybrid' = 'enabled') {
    if (semanticBusy) {
      input.checked = semantic?.[setting] ?? false;
      return;
    }
    semanticBusy = true;
    semanticRevision++;
    semanticSettingProblem = '';
    try {
      semantic = await api<SemanticState>('/api/semantic-index', {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ [setting]: input.checked }),
      });
    } catch (problem) {
      input.checked = semantic?.[setting] ?? false;
      semanticSettingProblem = problem instanceof Error ? problem.message : 'The setting couldn’t be saved.';
    } finally {
      semanticBusy = false;
    }
  }

  async function semanticAction(entry: Book, action: 'build' | 'pause') {
    if (semanticBusy) return;
    semanticBusy = true;
    semanticRevision++;
    semanticProblem = '';
    try {
      const job = await api<SemanticJob>(
        `/api/books/${entry.id}/semantic-index${action === 'pause' ? '/pause' : ''}`, { method: 'POST' });
      if (semantic) semantic = { ...semantic, books: { ...semantic.books, [entry.id]: job } };
      libraryStatus = action === 'pause'
        ? `Semantic indexing paused for “${entry.title}”.`
        : `Semantic indexing queued for “${entry.title}”.`;
    } catch (problem) {
      semanticProblem = problem instanceof Error ? problem.message : 'Semantic indexing couldn’t be changed.';
    } finally {
      semanticBusy = false;
      await refreshSemantic();
    }
  }

  async function startRename() {
    if (!book) return;
    renameTitle = book.title;
    renameProblem = '';
    renaming = true;
    await tick();
    const input = document.getElementById('book-title-input') as HTMLInputElement | null;
    input?.focus();
    input?.select();
  }

  async function finishRename() {
    renaming = false;
    renameProblem = '';
    await tick();
    document.getElementById('rename-book')?.focus();
  }

  async function saveTitle(event: SubmitEvent) {
    event.preventDefault();
    if (!book || savingTitle) return;
    const title = renameTitle.trim();
    if (!title) {
      renameProblem = 'Enter a title for this book.';
      return;
    }
    if (title === book.title) return finishRename();
    const id = book.id;
    savingTitle = true;
    renameProblem = '';
    try {
      const updated = await api<OpenBook>(`/api/books/${id}`, {
        method: 'PATCH',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ title }),
      });
      // Keep the server's order: titles sorted by their code points.
      books = books.map(entry => entry.id === id ? { ...entry, title: updated.title } : entry)
        .sort((a, b) => a.title < b.title ? -1 : a.title > b.title ? 1 : 0);
      libraryStatus = `Renamed to “${updated.title}”.`;
      refreshHighlightSearch();
      if (book?.id === id) {
        book = { ...book, title: updated.title };
        await finishRename();
      }
    } catch (problem) {
      if (book?.id === id) {
        renameProblem = problem instanceof Error ? problem.message : 'The title couldn’t be saved.';
      }
    } finally {
      savingTitle = false;
    }
  }

  function removalList(count: number, highlightCount: number, format: BookFormat) {
    const parts = [`the ${format.toUpperCase()}`, 'its search indexes', 'your reading position'];
    if (count) parts.push(`${count} saved ${count === 1 ? 'answer' : 'answers'}`);
    if (highlightCount) parts.push(`${highlightCount} ${highlightCount === 1 ? 'highlight' : 'highlights'}`);
    return new Intl.ListFormat('en', { type: 'conjunction' }).format(parts);
  }

  async function confirmDelete() {
    if (!book || deleting) return;
    deleteTarget = { id: book.id, title: book.title, format: book.format, answerCount: savedAnswers.length, highlightCount: highlights.length };
    await tick();
    deleteDialog.showModal();
  }

  function deleteConfirmedBook() {
    const target = deleteTarget;
    if (!target) return;
    deleteDialog.close();
    void deleteBook(target);
  }

  async function deleteBook(removed: { id: string; title: string }) {
    if (deleting) return;
    deleting = true;
    error = '';
    try {
      await api(`/api/books/${removed.id}`, { method: 'DELETE' });
    } catch (problem) {
      report(problem);
      return;
    } finally {
      deleting = false;
    }
    if (pendingPosition?.id === removed.id) {
      clearTimeout(positionTimer);
      pendingPosition = undefined;
    }
    savedPositions.delete(removed.id);
    books = books.filter(entry => entry.id !== removed.id);
    libraryStatus = `Deleted “${removed.title}”.`;
    refreshHighlightSearch();
    if (book?.id === removed.id) {
      const next = books[0];
      closeBook();
      if (next) await openBook(next.id).catch(report);
    }
    await tick();
    // The Delete button that had focus is gone.
    (document.querySelector<HTMLElement>('.book-entry[aria-current="true"]')
      ?? document.querySelector<HTMLElement>('.import-button'))?.focus();
  }

  function closeBook() {
    ++request;
    answerAbort?.abort();
    book = undefined;
    pending = undefined;
    claims = undefined;
    passages = undefined;
    savedRelated = undefined;
    savedAnswers = [];
    highlights = [];
    draftHighlight = undefined;
    editingHighlight = undefined;
    highlightHint = '';
    outline = [];
    findQuery = '';
    clearFind();
    question = '';
    answeredQuestion = '';
    returnPage = undefined;
    history.replaceState(null, '', location.pathname);
  }

  async function chooseBook(id: string) {
    libraryOpen = false;
    if (id === book?.id) return;
    try { await openBook(id, undefined, 'push'); } catch (problem) { report(problem); }
  }

  async function saveAnswer(source: string, entry: Omit<HistoryEntry, 'id'>, current: number) {
    // An abstention is kept only with related passages to reopen; otherwise
    // it would fill the history with entries that have nothing to show.
    if (!entry.claims.length && !entry.related?.length) return;
    try {
      const saved = await api<HistoryEntry>(`${source}/history`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(entry),
      });
      if (current === request) savedAnswers = [saved, ...savedAnswers];
    } catch {
      if (current === request) historyProblem = 'This answer couldn’t be saved to past questions.';
    }
  }

  async function reopenAnswer(entry: HistoryEntry) {
    if (relatedDisclosure) relatedDisclosure.open = false;
    pending = undefined;
    failedEngine = undefined;
    answerProblem = '';
    stopped = false;
    question = entry.question;
    answeredQuestion = entry.question;
    resetCopyFeedback();
    askedPage = entry.page ?? undefined;
    claims = entry.claims;
    passages = undefined;
    savedRelated = entry.related;
    answerEngine = entry.engine;
    answerModel = undefined;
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
      historyHeading?.focus();
    } catch {
      if (book === sourceBook) historyProblem = 'The saved answer couldn’t be deleted.';
    } finally {
      if (book === sourceBook) deletingAnswer = undefined;
    }
  }

  const SELECTABLE = '.text-layer[data-page], .page-transcript[data-page], [role="document"][data-page]';

  /** The text selected in the reader, with its page and context, or why there is none. */
  function readerSelection(): (QuoteAnchor & { page: number; block?: number }) | string {
    const selection = getSelection();
    const none = `Select text in this ${unit} first, then choose Highlight.`;
    if (!selection || selection.isCollapsed || !selection.rangeCount) return none;
    const range = selection.getRangeAt(0);
    const startNode = range.startContainer;
    const root = (startNode instanceof Element ? startNode : startNode.parentElement)?.closest<HTMLElement>(SELECTABLE);
    if (!root?.closest('.reader')) return none;
    if (!root.contains(range.endContainer)) return `Select text within one ${unit} to highlight it.`;
    const page = Number(root.dataset.page);
    if (!Number.isSafeInteger(page) || page < 1) return none;
    const nodes: Text[] = [];
    const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
    for (let node = walker.nextNode(); node; node = walker.nextNode()) nodes.push(node as Text);
    const inside = nodes.filter(node => range.intersectsNode(node));
    const first = inside[0];
    const last = inside.at(-1);
    if (!first || !last) return none;
    const anchor = quoteContext(
      nodes.map(node => node.data),
      { node: nodes.indexOf(first), offset: first === range.startContainer ? range.startOffset : 0 },
      { node: nodes.indexOf(last), offset: last === range.endContainer ? range.endOffset : last.length },
    );
    if (!anchor) return none;
    // The selection's own text keeps the line breaks the page shows; use it
    // when it is the same text.
    const shown = selection.toString().replace(/\s+/g, ' ').trim();
    if (normalize(shown) === normalize(anchor.quote)) anchor.quote = shown;
    if (Array.from(anchor.quote).length > MAX_QUOTE) {
      return `Select at most ${MAX_QUOTE.toLocaleString('en')} characters to highlight.`;
    }
    const startElement = first.parentElement?.closest<HTMLElement>('.epub-content > [id]');
    return { ...anchor, page, block: isEpub ? blockFromId(startElement?.id) : undefined };
  }

  async function startHighlight(event: MouseEvent) {
    if (savingHighlight) return;
    // A pointer press can clear the selection before the click arrives.
    const result = (event.detail > 0 ? pressedSelection : undefined) ?? readerSelection();
    pressedSelection = undefined;
    if (typeof result === 'string') {
      highlightHint = result;
      return;
    }
    highlightHint = '';
    editingHighlight = undefined;
    draftHighlight = result;
    draftNote = '';
    draftProblem = '';
    await tick();
    document.getElementById('highlight-note')?.focus();
  }

  async function cancelHighlight() {
    if (savingHighlight) return;
    draftHighlight = undefined;
    await tick();
    document.getElementById('highlight-button')?.focus();
  }

  async function saveHighlight(event: SubmitEvent) {
    event.preventDefault();
    const draft = draftHighlight;
    if (!book || !draft || savingHighlight) return;
    const sourceBook = book;
    savingHighlight = true;
    draftProblem = '';
    try {
      const saved = await api<SavedHighlight>(`/api/books/${sourceBook.id}/highlights`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ ...draft, note: draftNote }),
      });
      refreshHighlightSearch();
      if (book !== sourceBook) return;
      highlights = withHighlight(highlights, saved);
      draftHighlight = undefined;
      getSelection()?.removeAllRanges();
      highlightsStatus = `Highlight saved on ${pageName(saved.page)}.`;
      await tick();
      document.getElementById('highlight-button')?.focus();
    } catch (problem) {
      if (book === sourceBook) draftProblem = problem instanceof Error ? `The highlight couldn’t be saved. ${problem.message}` : 'The highlight couldn’t be saved.';
    } finally {
      savingHighlight = false;
    }
  }

  /** Search saved quotes and notes in every book; `quiet` refreshes without a new announcement. */
  async function runHighlightSearch(query: string, quiet = false) {
    const current = ++highlightSearchRequest;
    if (!quiet) highlightSearchStatus = 'Searching highlights and notes…';
    try {
      const found = await api<{ results: HighlightHit[]; total: number }>(`/api/highlights?q=${encodeURIComponent(query)}`);
      if (current !== highlightSearchRequest) return;
      highlightHits = found.results;
      searchedHighlightQuery = query;
      if (!found.results.some(hit => hit.id === activeHighlightHit)) activeHighlightHit = undefined;
      const count = (total: number) => `${total} ${total === 1 ? 'highlight' : 'highlights'}`;
      highlightSearchStatus = !found.total ? `No highlights or notes contain “${query}”.`
        : found.total > found.results.length ? `Showing the first ${found.results.length} of ${count(found.total)} that contain “${query}”.`
        : `${count(found.total)} ${found.total === 1 ? 'contains' : 'contain'} “${query}”.`;
    } catch {
      if (current === highlightSearchRequest) highlightSearchStatus = 'Highlights and notes couldn’t be searched.';
    }
  }

  function searchHighlights(event: SubmitEvent) {
    event.preventDefault();
    const query = highlightQuery.trim();
    if (!query) clearHighlightSearch();
    else {
      submittedHighlightQuery = query;
      void runHighlightSearch(query);
    }
  }

  function clearHighlightSearch() {
    ++highlightSearchRequest;
    submittedHighlightQuery = '';
    highlightHits = undefined;
    searchedHighlightQuery = '';
    highlightSearchStatus = '';
    activeHighlightHit = undefined;
  }

  /** Keep shown results current after a highlight, note or book changes. */
  function refreshHighlightSearch() {
    if (submittedHighlightQuery) void runHighlightSearch(submittedHighlightQuery, true);
  }

  /** "p. 12", "PDF p. 14" or "Location 3" for a result from any book. */
  function hitPlace(hit: HighlightHit) {
    if (hit.format === 'epub') return `Location ${hit.page}`;
    return numbering === 'label' && hit.label ? `p. ${hit.label}` : `PDF p. ${hit.page}`;
  }

  function hitLink(hit: HighlightHit) {
    return `?book=${hit.book_id}&page=${hit.page}${hit.block === null ? '' : `&block=${hit.block}`}`;
  }

  async function openHighlightHit(event: MouseEvent, hit: HighlightHit) {
    if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey || event.button !== 0) return;
    event.preventDefault();
    activeHighlightHit = hit.id;
    const block = hit.block ?? undefined;
    const options = {
      block,
      missing: `The exact highlight couldn’t be restored. It was saved ${hit.format === 'epub' ? 'in this location' : 'on this page'}.`,
    };
    if (book?.id !== hit.book_id) {
      try {
        await openBook(hit.book_id, hit.page, 'push', block);
      } catch (problem) {
        report(problem);
        return;
      }
      if (book?.id !== hit.book_id) return;
      goTo(hit.page, [highlightAnchor(hit)], options);
    } else {
      goTo(hit.page, [highlightAnchor(hit)], { ...options, remember: true });
    }
    // Beside the reader, focus stays on the result so the next one is a Tab away.
    void showReader(!wide.current);
  }

  function openHighlight(event: MouseEvent, entry: SavedHighlight) {
    if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey || event.button !== 0) return;
    event.preventDefault();
    goTo(entry.page, [highlightAnchor(entry)], {
      remember: true,
      block: entry.block ?? undefined,
      missing: `The exact highlight couldn’t be restored. It was saved ${isEpub ? 'in this location' : 'on this page'}.`,
    });
    void showReader();
  }

  async function startEditNote(entry: SavedHighlight) {
    editingHighlight = entry.id;
    editNote = entry.note;
    highlightsProblem = '';
    await tick();
    document.getElementById('highlight-note-edit')?.focus();
  }

  async function finishEditNote(id: number) {
    editingHighlight = undefined;
    await tick();
    document.getElementById(`highlight-edit-${id}`)?.focus();
  }

  async function saveNote(event: SubmitEvent, entry: SavedHighlight) {
    event.preventDefault();
    if (!book || savingNote) return;
    const sourceBook = book;
    savingNote = true;
    highlightsProblem = '';
    try {
      const saved = await api<SavedHighlight>(`/api/books/${sourceBook.id}/highlights/${entry.id}`, {
        method: 'PATCH',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ note: editNote }),
      });
      refreshHighlightSearch();
      if (book !== sourceBook) return;
      highlights = withHighlight(highlights, saved);
      highlightsStatus = saved.note ? 'Note saved.' : 'Note removed.';
      await finishEditNote(entry.id);
    } catch {
      if (book === sourceBook) highlightsProblem = 'The note couldn’t be saved.';
    } finally {
      savingNote = false;
    }
  }

  /** Download the open book's highlights and notes as a Markdown file. */
  function exportHighlights() {
    if (!book || !highlights.length) return;
    const text = highlightsMarkdown({
      book: book.title,
      highlights,
      pageTitle: number => pageTitle(number, 'label'),
      section: (number, block) => sectionOf(number, block)?.title,
      link: (number, block) => new URL(pageLink(number, block), location.href).href,
    });
    const url = URL.createObjectURL(new Blob([text], { type: 'text/markdown;charset=utf-8' }));
    const fileName = highlightsFileName(book.title);
    const link = Object.assign(document.createElement('a'), { href: url, download: fileName });
    document.body.append(link);
    link.click();
    link.remove();
    // Revoked after the click has started the download.
    setTimeout(() => URL.revokeObjectURL(url), 0);
    highlightsStatus = `Download requested for ${fileName}.`;
  }

  async function deleteHighlight(entry: SavedHighlight) {
    if (!book || deletingHighlight !== undefined) return;
    const sourceBook = book;
    deletingHighlight = entry.id;
    highlightsProblem = '';
    highlightsStatus = '';
    try {
      await api(`/api/books/${sourceBook.id}/highlights/${entry.id}`, { method: 'DELETE' });
      refreshHighlightSearch();
      if (book !== sourceBook) return;
      highlights = highlights.filter(saved => saved.id !== entry.id);
      if (editingHighlight === entry.id) editingHighlight = undefined;
      highlightsStatus = 'Highlight deleted.';
      document.getElementById('highlights-title')?.focus();
    } catch {
      if (book === sourceBook) highlightsProblem = 'The highlight couldn’t be deleted.';
    } finally {
      if (book === sourceBook) deletingHighlight = undefined;
    }
  }

  function goTo(number: number, highlightTerms: Anchor[] = [], { remember = false, block, missing }: { remember?: boolean; block?: number; missing?: string } = {}) {
    if (!book) return;
    const target = Math.min(book.pages, Math.max(1, number));
    if (remember && (target !== page || block !== epubTarget?.block)) {
      // Citation jumps get a history entry so Back returns to the reading position.
      returnPage = page;
      history.pushState(null, '', pageLink(target, block));
    } else {
      history.replaceState(null, '', pageLink(target, block));
    }
    page = target;
    anchors = [...highlightTerms];
    missingNote = missing;
    highlightHint = '';
    epubTarget = block === undefined ? undefined : { block };
    findMarks = [];
    activeFind = undefined;
    publisherLookup = undefined;
  }

  /** Jump to a publisher page label, or ask which one when it isn't unique. */
  async function jumpToPublisherPage(event: SubmitEvent) {
    event.preventDefault();
    const query = String(new FormData(event.currentTarget as HTMLFormElement).get('publisher-page') ?? '').trim();
    if (!query || !book?.page_markers?.length) {
      publisherLookup = undefined;
      return;
    }
    const result = findPublisherPage(book.page_markers, query);
    if (result.kind === 'found' && result.matches.length === 1) {
      const [marker] = result.matches;
      openPublisherPage(marker);
      return;
    }
    publisherLookup = { query, result };
    await tick();
    publisherMessage?.focus();
  }

  function openPublisherPage(marker: PageMarker) {
    goTo(marker.location, [], { remember: true, block: marker.block });
    void tick().then(() => document.getElementById('reader-title')?.focus());
  }

  /** "Publisher page 12" or "Publisher pages 12–13" for the current location. */
  function publisherRange(number: number) {
    const pages = book?.page_markers?.length ? publisherPages(book.page_markers, number) : undefined;
    if (!pages) return undefined;
    return pages.first === pages.last ? `Publisher page ${pages.first}` : `Publisher pages ${pages.first}–${pages.last}`;
  }

  /** An internal EPUB link or Contents entry: its location and block. */
  function followEpubLink(target: LinkTarget) {
    goTo(target.location, [], { remember: true, block: target.block });
  }

  function pageLink(number: number, block?: number) {
    const fragment = block === undefined ? '' : `&block=${block}`;
    return `?book=${book?.id}&page=${number}${fragment}`;
  }

  async function showReader(focus = true) {
    if (narrow.current) tab = 'read';
    // The open drawer is modal, so the reader can take focus only once the
    // drawer has slid away and closed.
    const drawer = document.getElementById('library-drawer') as HTMLDialogElement | null;
    const closed = drawer?.open
      ? new Promise(resolve => drawer.addEventListener('close', resolve, { once: true }))
      : undefined;
    libraryOpen = false;
    await tick();
    await closed;
    // Leave focus alone if the reader has opened the drawer again meanwhile.
    if (focus && !drawer?.open) document.getElementById('reader-title')?.focus();
  }

  function followCitation(event: MouseEvent, number: number, terms: string[], block?: number) {
    if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey || event.button !== 0) return;
    event.preventDefault();
    goTo(number, terms, { remember: true, block });
    void showReader();
  }

  async function findInBook(event: SubmitEvent) {
    event.preventDefault();
    if (!book) return;
    const text = findQuery.trim();
    if (!text) return clearFind();
    clearFind();
    const current = finding;
    const id = book.id;
    findStatus = 'Searching…';
    try {
      const found = await api<{ total: number; results: FindResult[] }>(
        `/api/books/${id}/find?${new URLSearchParams({ q: text })}`);
      if (current !== finding || book?.id !== id) return;
      findResults = found.results;
      foundQuery = text;
      activeFind = undefined;
      const passages = (count: number) => `${count} passage${count === 1 ? '' : 's'}`;
      findStatus = !found.total
        ? `No passages contain “${text}”.`
        : found.total > found.results.length
          ? `${passages(found.total)} found. Showing the first ${found.results.length}.`
          : `${passages(found.total)} found.`;
    } catch (problem) {
      if (current !== finding) return;
      findResults = undefined;
      findStatus = problem instanceof Error ? problem.message : 'The search couldn’t be completed.';
    }
  }

  function clearFind() {
    finding++;
    findResults = undefined;
    findStatus = '';
    findMarks = [];
    if (activeFind) anchors = [];
    activeFind = undefined;
  }

  function snippetParts(snippet: string) {
    return snippet.split('\u0002').flatMap((chunk, index) => {
      if (index === 0) return chunk ? [{ text: chunk, mark: false }] : [];
      const [marked, rest = ''] = chunk.split('\u0003');
      return [{ text: marked, mark: true }, ...(rest ? [{ text: rest, mark: false }] : [])];
    });
  }

  function openFindResult(event: MouseEvent, hit: FindResult) {
    if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey || event.button !== 0) return;
    event.preventDefault();
    // Matched words cover other word forms. The typed words cover PDFs whose
    // extracted text runs words together while the page text layer doesn't.
    const typed = foundQuery.split(/[^\p{L}\p{N}]+/u).filter(word => word.length >= 3);
    const matched = snippetParts(hit.snippet).filter(part => part.mark).map(part => part.text);
    goTo(hit.page, [hit.passage], { remember: true });
    activeFind = hit;
    findMarks = [...new Set([...matched, ...typed])];
    // Beside the reader, focus stays on the result so the next one is a Tab away.
    void showReader(!wide.current);
  }

  function engineNote() {
    if (!answerEngine) return undefined;
    if (answerEngine === 'PDF' || answerEngine === 'EPUB') return `Answered from the ${answerEngine}`;
    return `Answered with ${answerEngine}${answerEngine === 'Ollama' && answerModel ? ` (${answerModel})` : ''}`;
  }

  function resetCopyFeedback() {
    copyAttempt++;
    clearTimeout(copyTimer);
    copyStatus = undefined;
    copyMessage = '';
  }

  async function copyAnswer() {
    if (!book || !claims?.length) return;
    const attempt = ++copyAttempt;
    const text = answerMarkdown({
      book: book.title,
      question: answeredQuestion,
      claims,
      page: askedPage,
      pageTitle: number => pageTitle(number, 'label'),
      section: number => sectionOf(number)?.title,
      link: number => new URL(pageLink(number), location.href).href,
      engine: engineNote(),
    });
    let copied: boolean;
    try {
      await navigator.clipboard.writeText(text);
      copied = true;
    } catch {
      if (attempt !== copyAttempt) return;
      // Embedded views and some browsers refuse the Clipboard API.
      copied = legacyCopy(text);
    }
    if (attempt !== copyAttempt) return;
    clearTimeout(copyTimer);
    copyStatus = copied ? 'copied' : 'failed';
    let message = copied
      ? 'Answer copied as Markdown.'
      : 'Copy failed. Select the answer text to copy it instead.';
    // VoiceOver skips a message identical to the last one; a no-break space differs.
    if (message === lastCopyMessage) message += '\u00A0';
    lastCopyMessage = message;
    copyMessage = message;
    copyTimer = setTimeout(() => {
      copyStatus = undefined;
      copyMessage = '';
    }, copied ? 4000 : 8000);
  }

  let lastCopyMessage = '';

  function legacyCopy(text: string) {
    const previousFocus = document.activeElement as HTMLElement | null;
    const field = Object.assign(document.createElement('textarea'), { value: text });
    field.setAttribute('readonly', '');
    field.style.cssText = 'position:fixed;inset-block-start:0;opacity:0';
    document.body.append(field);
    field.select();
    try {
      return document.execCommand('copy');
    } catch {
      return false;
    } finally {
      field.remove();
      previousFocus?.focus({ preventScroll: true });
    }
  }

  // The server decides the format from the file's bytes; this only screens
  // out files that are clearly neither.
  function isBookFile(file: File) {
    return ['application/pdf', 'application/epub+zip'].includes(file.type) || /\.(?:pdf|epub)$/i.test(file.name);
  }

  function chooseFile(event: Event) {
    const input = event.currentTarget as HTMLInputElement;
    const files = Array.from(input.files ?? []);
    input.value = '';
    if (files.length) importFiles(files);
  }

  function importFiles(files: File[]) {
    if (importing) return;
    if (files.length !== 1 || !isBookFile(files[0])) {
      error = 'Choose one PDF or EPUB file at a time.';
      return;
    }
    libraryOpen = false;
    void importBook(files[0]);
  }

  function hasFiles(event: DragEvent) {
    return event.dataTransfer?.types.includes('Files') ?? false;
  }

  function dragEnter(event: DragEvent) {
    if (hasFiles(event)) dragDepth += 1;
  }

  function dragLeave(event: DragEvent) {
    if (hasFiles(event)) dragDepth = Math.max(0, dragDepth - 1);
  }

  function allowFileDrop(event: DragEvent) {
    if (!hasFiles(event)) return;
    event.preventDefault();
    event.dataTransfer!.dropEffect = importing ? 'none' : 'copy';
  }

  function dropFile(event: DragEvent) {
    if (!hasFiles(event)) return;
    event.preventDefault();
    dragDepth = 0;
    importFiles(Array.from(event.dataTransfer!.files));
  }

  function pasteFile(event: ClipboardEvent) {
    const target = event.target;
    if (target instanceof HTMLElement &&
      (target.isContentEditable || target.closest('input, textarea'))) return;
    const files = Array.from(event.clipboardData?.files ?? []);
    if (!files.some(isBookFile)) return;
    event.preventDefault();
    importFiles(files);
  }

  function pageKeys(event: KeyboardEvent) {
    if (!book || event.defaultPrevented || event.altKey || event.ctrlKey || event.metaKey || event.shiftKey) return;
    const target = event.target;
    if (target instanceof HTMLElement && (target.isContentEditable ||
      target.closest('input, textarea, select, [role="tablist"], dialog, details[open] .page-text-body, .epub-content :is(pre, .epub-table)'))) return;
    if (event.key === 'ArrowRight' && page < book.pages) goTo(page + 1);
    else if (event.key === 'ArrowLeft' && page > 1) goTo(page - 1);
    else return;
    event.preventDefault();
  }

  async function importBook(file: File) {
    if (maxUploadMb && file.size > maxUploadMb * 1024 * 1024) {
      error = tooLargeMessage();
      return;
    }
    const data = new FormData();
    data.append('file', file);
    importing = true;
    importPercent = 0;
    importStatus = 'Preparing the book';
    pagesProcessed = '';
    error = '';
    try {
      const result = await streamImport(data);
      books = await api('/api/books');
      await openBook(result.id);
      void refreshSemantic();
      importStatus = 'Book import complete.';
    } catch (problem) {
      importStatus = '';
      report(problem);
    }
    finally { importing = false; }
  }

  async function streamImport(data: FormData): Promise<OpenBook> {
    const response = await fetch('/api/books/import', { method: 'POST', body: data });
    if (response.status === 413) throw new Error(tooLargeMessage());
    if (!response.ok) throw await failure(response, 'The import couldn’t start.');
    if (!response.body) throw new Error('The import couldn’t start.');

    for await (const event of ndjson<ImportEvent>(response.body)) {
      if (event.type === 'error') throw new Error(event.message);
      if (event.type === 'complete') {
        importPercent = 100;
        importStatus = 'Opening imported book';
        return event.book;
      }
      if (event.type === 'pages') {
        importStatus = 'Processing PDF pages';
        importPercent = Math.min(99, Math.floor(100 * event.processed / event.total));
        pagesProcessed = `${event.processed} of ${event.total} pages`;
      } else if (event.type === 'progress') {
        importStatus = event.unit === 'sections' ? 'Reading EPUB sections' : 'Processing the book';
        importPercent = Math.min(99, Math.floor(100 * event.processed / Math.max(event.total, 1)));
        pagesProcessed = `${event.processed} of ${event.total} ${event.unit === 'sections' ? 'sections' : 'parts'}`;
      } else {
        importStatus = 'Saving the book and its search index';
      }
    }
    throw new Error('The import connection ended before completion.');
  }

  async function answerWithOllama(url: string, init: RequestInit, written: (text: string) => void): Promise<Claim[]> {
    const response = await fetch(url, init);
    if (!response.ok) throw await failure(response, 'Ollama couldn’t answer. Start Ollama and retry.');
    if (!response.body) throw new Error('Ollama couldn’t answer. Start Ollama and retry.');
    let text = '';
    for await (const event of ndjson<AnswerEvent>(response.body)) {
      if (event.type === 'error') throw new Error(event.message);
      if (event.type === 'answer') return event.claims;
      text += event.text;
      written(text);
    }
    throw new Error('The answer connection ended before the answer was complete.');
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

  function stopAnswer() {
    stopped = true;
    answerAbort?.abort();
  }

  async function generate(engine: ModelEngine) {
    const selected = pending;
    if (!selected || (engine === 'Chrome AI' && !selected.prompt)) return;
    const current = request;
    const controller = new AbortController();
    answerAbort = controller;
    searching = true;
    stopped = false;
    runningEngine = engine;
    failedEngine = undefined;
    answerProblem = '';
    downloadPercent = undefined;
    draft = undefined;
    progressText = engine === 'Chrome AI' && chromeState !== 'available'
      ? 'Preparing Chrome AI…' : `Reading the evidence with ${engine}…`;
    const written = (text: string) => {
      if (current !== request || controller.signal.aborted) return;
      progressText = `Writing an answer with ${engine}…`;
      draft = draftClaims(text) ?? draft;
    };
    try {
      const result = engine === 'Chrome AI' && selected.prompt
        ? chromeClaims(await answerInChrome(selected.prompt, controller.signal, fraction => {
            if (current !== request || controller.signal.aborted) return;
            downloadPercent = Math.floor(fraction * 100);
            progressText = fraction < 1 ? 'Downloading the Chrome AI model…' : 'Reading the evidence with Chrome AI…';
          }, written), selected.evidence)
        : await answerWithOllama(`${selected.source}/answer`, { ...selected.query, signal: controller.signal }, written);
      if (current !== request || controller.signal.aborted) return;
      draft = undefined;
      runningEngine = undefined;
      claims = result;
      answerEngine = engine;
      answerModel = engine === 'Ollama' ? ollamaModel : undefined;
      if (engine === 'Ollama') ollamaSetupFailed = false;
      pending = undefined;
      if (engine === 'Chrome AI') chromeState = 'available';
      await saveAnswer(selected.source, {
        question: selected.question, page: selected.page, engine, claims: result,
        ...historyRelated(result, selected.evidence),
      }, current);
    } catch (problem) {
      if (current !== request || controller.signal.aborted) return;
      failedEngine = engine;
      answerProblem = engine === 'Chrome AI'
        ? 'Chrome AI couldn’t answer. Try Ollama with the same question.'
        : (problem instanceof Error ? problem.message : 'Ollama couldn’t answer. Start Ollama and retry.');
    } finally {
      if (current === request) {
        searching = false;
        runningEngine = undefined;
        downloadPercent = undefined;
        draft = undefined;
      }
    }
  }

  async function ask(event: SubmitEvent) {
    event.preventDefault();
    if (!book || !question.trim() || searching) return;
    const current = ++request;
    const sourcePage = scope === 'page' ? page : null;
    const askedQuestion = question.trim();
    answeredQuestion = askedQuestion;
    resetCopyFeedback();
    askedPage = sourcePage ?? undefined;
    searching = true;
    stopped = false;
    pending = undefined;
    passages = undefined;
    savedRelated = undefined;
    claims = undefined;
    draft = undefined;
    answerEngine = undefined;
    failedEngine = undefined;
    answerProblem = '';
    retrievalNote = '';
    error = '';
    progressText = sourcePage ? `Searching ${pageTitle(sourcePage)}…` : 'Searching the book…';
    const source = `/api/books/${book.id}`;
    const headers = { 'Content-Type': 'application/json' };
    const controller = new AbortController();
    answerAbort = controller;
    try {
      const availability = preferredEngine === 'ollama' ? 'unavailable' : await browserAvailability();
      if (current !== request) return;
      chromeState = availability;
      const result = await api<{
        passages: Passage[];
        claims?: Claim[];
        browser_prompt?: BrowserPrompt;
        retrieval?: Retrieval;
        evidence_token?: string;
      }>(`${source}/ask${availability === 'unavailable' ? '' : '?browser=true'}`, {
        method: 'POST', headers, signal: controller.signal,
        body: JSON.stringify({ text: askedQuestion, page: sourcePage }),
      });
      if (current !== request) return;
      passages = result.passages;
      if (result.retrieval?.fallback && result.retrieval.message) {
        retrievalNote = `Used keyword search. ${result.retrieval.message}`;
      }
      // Ollama answers from the same passages, with the same IDs, as Chrome AI.
      const query: RequestInit = {
        method: 'POST', headers,
        body: JSON.stringify({
          text: askedQuestion,
          page: sourcePage,
          ...(result.evidence_token ? { evidence: { passages: result.passages, token: result.evidence_token } } : {}),
        }),
      };
      if (result.claims || !passages.length) {
        claims = result.claims ?? [];
        const engine = book?.format === 'epub' ? 'EPUB' : 'PDF';
        answerEngine = engine;
        await saveAnswer(source, {
          question: askedQuestion, page: sourcePage, engine, claims,
          ...historyRelated(claims, result.passages),
        }, current);
        return;
      }
      pending = { source, question: askedQuestion, page: sourcePage, query, evidence: result.passages, prompt: result.browser_prompt };
      // Use Chrome AI when its model is ready; otherwise answer with Ollama
      // right away instead of asking the reader to pick an engine.
      await generate(availability === 'available' && result.browser_prompt ? 'Chrome AI' : 'Ollama');
    } catch (problem) {
      if (current !== request) return;
      if (controller.signal.aborted) stopped = true;
      else report(problem);
    } finally {
      if (current === request) searching = false;
    }
  }

  function tabKeys(event: KeyboardEvent) {
    if (!['ArrowLeft', 'ArrowRight', 'Home', 'End'].includes(event.key)) return;
    event.preventDefault();
    tab = event.key === 'Home' ? 'ask' : event.key === 'End' ? 'read' : tab === 'ask' ? 'read' : 'ask';
    (tab === 'ask' ? askTab : readTab)?.focus();
  }
</script>

{#snippet chromeRecovery()}
  {#if !inChrome}
    {#if chromeDetected}
      <p>Open Foliotrace in Google Chrome to try Chrome AI.</p>
    {:else}
      <p><a href="https://www.google.com/chrome/" target="_blank" rel="noopener">Get Google Chrome<span class="sr-only"> (opens in a new tab)</span></a>, then open Foliotrace in Chrome to check whether on-device AI is available.</p>
    {/if}
  {/if}
{/snippet}

{#snippet icon(name: 'library' | 'settings' | 'back' | 'prev' | 'next' | 'external' | 'download' | 'trash' | 'upload' | 'stop' | 'copy' | 'check' | 'close' | 'highlight')}
  <svg class="icon" aria-hidden="true" viewBox="0 0 24 24">
    {#if name === 'library'}<path d="M4 5h4v14H4zM10 5h4v14h-4zM16.5 5.5l3.5 1-3.5 13-3.4-1z" />
    {:else if name === 'settings'}<circle cx="12" cy="12" r="3" /><path d="M12 2v3M12 19v3M2 12h3M19 12h3M4.9 4.9l2.1 2.1M17 17l2.1 2.1M4.9 19.1 7 17M17 7l2.1-2.1" />
    {:else if name === 'back'}<path d="M9 14 4 9l5-5" /><path d="M4 9h10a6 6 0 0 1 0 12h-3" />
    {:else if name === 'prev'}<path d="m15 18-6-6 6-6" />
    {:else if name === 'next'}<path d="m9 18 6-6-6-6" />
    {:else if name === 'external'}<path d="M14 4h6v6M20 4l-9 9M18 14v5a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V7a1 1 0 0 1 1-1h5" />
    {:else if name === 'trash'}<path d="M4 7h16M10 11v6M14 11v6M6 7l1 13h10l1-13M9 7V4h6v3" />
    {:else if name === 'upload'}<path d="M12 16V4M7 9l5-5 5 5M5 20h14" />
    {:else if name === 'download'}<path d="M12 4v12M7 11l5 5 5-5M5 20h14" />
    {:else if name === 'stop'}<rect x="7" y="7" width="10" height="10" rx="1" />
    {:else if name === 'copy'}<rect x="8" y="8" width="12" height="12" rx="2" /><path d="M16 8V5a1 1 0 0 0-1-1H5a1 1 0 0 0-1 1v10a1 1 0 0 0 1 1h3" />
    {:else if name === 'check'}<path d="m5 12 5 5 9-10" />
    {:else if name === 'highlight'}<path d="m14 5 5 5-8 8H6v-5zM4 21h16" />
    {:else}<path d="M6 6l12 12M18 6 6 18" />{/if}
  </svg>
{/snippet}

{#snippet citation(number: number, terms: string[], text: string, className = '', name?: string)}
  <a class={className} href={pageLink(number)} title={pageTitle(number)} aria-label={name}
    onclick={(event) => followCitation(event, number, terms)}>{text}</a>
{/snippet}

{#snippet library()}
  <div class="library-content">
    <h2 id="library-title">Library</h2>
    <button type="button" class="primary import-button" disabled={importing} onclick={() => fileInput.click()}
      aria-describedby="import-help">
      {@render icon('upload')}<span>{importing ? 'Importing…' : 'Import book'}</span>
    </button>
    <p id="import-help" class="hint">PDF or EPUB. You can also drop or paste a book anywhere.</p>
    {#if books.length}
      <ul class="book-list" aria-labelledby="library-title">
        {#each books as entry (entry.id)}
          <li>
            {#if renaming && entry.id === book?.id}
              <form class="rename-form" onsubmit={saveTitle}>
                <label for="book-title-input">Book title</label>
                <input id="book-title-input" name="title" type="text" bind:value={renameTitle} maxlength="200"
                  autocomplete="off" aria-invalid={renameProblem ? 'true' : undefined}
                  onkeydown={(event) => {
                    // Escape cancels the edit; inside the library drawer it would otherwise close the drawer.
                    if (event.key === 'Escape') { event.preventDefault(); void finishRename(); }
                  }}
                  aria-describedby={renameProblem ? 'rename-problem' : undefined} />
                {#if renameProblem}<p id="rename-problem" class="field-error" role="alert">{renameProblem}</p>{/if}
                <div class="button-row">
                  <button type="submit" class="primary" disabled={savingTitle}>{savingTitle ? 'Saving…' : 'Save title'}</button>
                  <button type="button" onclick={() => finishRename()}>Cancel</button>
                </div>
              </form>
            {:else}
              <button type="button" class="book-entry" aria-current={entry.id === book?.id ? 'true' : undefined}
                onclick={() => chooseBook(entry.id)}>
                <span class="book-title">{entry.title}</span>
                <span class="hint">{entry.format === 'epub' ? 'EPUB · ' : ''}{progressHint(entry)}</span>
              </button>
              {#if entry.id === book?.id}
                <div class="book-actions">
                  <button type="button" id="rename-book" onclick={startRename}>
                    Rename<span class="sr-only">{` ${entry.title}`}</span>
                  </button>
                  <button type="button" class="danger" disabled={deleting} aria-haspopup="dialog"
                    onclick={confirmDelete}>
                    {@render icon('trash')}{deleting ? 'Deleting…' : 'Delete'}<span class="sr-only">{` ${entry.title}`}</span>
                  </button>
                </div>
                {@const job = semantic?.books[entry.id]}
                {#if semantic && (semantic.enabled || job)}
                  <div class="semantic-index">
                    {#if job}
                      <label for="semantic-progress">Semantic index</label>
                      <progress id="semantic-progress" max={Math.max(job.total, 1)} value={job.indexed}
                        aria-describedby="semantic-state"></progress>
                      <p id="semantic-state" class="hint">{semanticText(job)}</p>
                      {#if job.status === 'failed' && job.error}
                        <p class="field-error">{job.error}</p>
                      {/if}
                    {/if}
                    {#if semanticProblem}<p class="field-error" role="alert">{semanticProblem}</p>{/if}
                    {#if semantic.enabled}
                      {@const pausable = job?.status === 'queued' || job?.status === 'running'}
                      <div class="button-row">
                        <button type="button" aria-disabled={semanticBusy}
                          onclick={() => semanticAction(entry, pausable ? 'pause' : 'build')}>
                          {pausable ? 'Pause indexing' : job?.status === 'paused' || job?.status === 'failed'
                            ? 'Resume indexing' : job ? 'Check semantic index' : 'Build semantic index'}
                          <span class="sr-only">{` ${entry.title}`}</span>
                        </button>
                      </div>
                    {/if}
                  </div>
                {/if}
              {/if}
            {/if}
          </li>
        {/each}
      </ul>
    {:else}
      <p class="hint">No books yet.</p>
    {/if}
    {#if books.length}
      <search class="find highlight-search" aria-labelledby="highlight-search-title">
        <h2 id="highlight-search-title">Search highlights and notes</h2>
        <form class="find-form" aria-labelledby="highlight-search-title" onsubmit={searchHighlights}>
          <label for="highlight-search-query" class="sr-only">Words in saved highlights and notes, in every book</label>
          <input id="highlight-search-query" name="highlights-q" type="search" maxlength="200" autocomplete="off"
            enterkeyhint="search" placeholder="Quote or note, all books" bind:value={highlightQuery}
            aria-describedby="highlight-search-status"
            oninput={(event) => { if (!event.currentTarget.value.trim()) clearHighlightSearch(); }} />
          <button type="submit">Search</button>
        </form>
        <p id="highlight-search-status" class="hint" role="status">{highlightSearchStatus}</p>
        {#if highlightHits?.length}
          <ol class="find-results highlight-results" aria-label="Highlights and notes found">
            {#each highlightHits as hit (hit.id)}
              <li>
                <a href={hitLink(hit)} aria-current={hit.id === activeHighlightHit ? 'true' : undefined}
                  onclick={(event) => openHighlightHit(event, hit)}>
                  <span class="hint"><span class="hit-book">{hit.title}</span> · {hitPlace(hit)}</span>
                  <span class="find-snippet">{#each matchSnippet(hit.quote, searchedHighlightQuery) as part, partIndex (partIndex)}{#if part.mark}<mark>{part.text}</mark>{:else}{part.text}{/if}{/each}</span>
                  {#if hit.note}
                    <span class="hit-note"><span class="hint">Note:</span> {#each matchSnippet(hit.note, searchedHighlightQuery, 120) as part, partIndex (partIndex)}{#if part.mark}<mark>{part.text}</mark>{:else}{part.text}{/if}{/each}</span>
                  {/if}
                </a>
              </li>
            {/each}
          </ol>
        {/if}
      </search>
    {/if}
    {#if book}
      <search class="find" aria-labelledby="find-title">
        <h2 id="find-title">Find in book</h2>
        <form class="find-form" onsubmit={findInBook}>
          <label for="find-query" class="sr-only">Words to find in {book.title}</label>
          <input id="find-query" name="q" type="search" maxlength="200" autocomplete="off" enterkeyhint="search"
            placeholder="Word or phrase" bind:value={findQuery} aria-describedby="find-status"
            oninput={(event) => { if (!event.currentTarget.value.trim()) clearFind(); }} />
          <button type="submit">Find</button>
        </form>
        <p id="find-status" class="hint" role="status">{findStatus}</p>
        {#if findResults?.length}
          <ol class="find-results" aria-label="Passages found">
            {#each findResults as hit, index (index)}
              <li>
                <a href={pageLink(hit.page)} aria-current={hit === activeFind ? 'true' : undefined}
                  onclick={(event) => openFindResult(event, hit)}>
                  <span class="hint">{pageName(hit.page)}{hit.section ? ` · ${hit.section}` : ''}</span>
                  <span class="find-snippet">{#each snippetParts(hit.snippet) as part, partIndex (partIndex)}{#if part.mark}<mark>{part.text}</mark>{:else}{part.text}{/if}{/each}</span>
                </a>
              </li>
            {/each}
          </ol>
        {/if}
      </search>
    {/if}
    {#if book}
      <section class="highlights" aria-labelledby="highlights-title">
        <h2 id="highlights-title" tabindex="-1">Highlights <span class="count">{highlights.length}</span></h2>
        {#if highlights.length}
          <button type="button" class="export-highlights" onclick={exportHighlights}>
            {@render icon('download')}Export highlights as Markdown
          </button>
          <ul class="highlight-list">
            {#each highlights as entry (entry.id)}
              {@const where = pageName(entry.page)}
              <li>
                <a href={pageLink(entry.page, entry.block ?? undefined)} onclick={(event) => openHighlight(event, entry)}>
                  <span class="hint">{where}{sectionOf(entry.page, entry.block ?? undefined)?.title ? ` · ${sectionOf(entry.page, entry.block ?? undefined)?.title}` : ''}</span>
                  <span class="highlight-quote">{shortExcerpt(entry.quote, 200)}</span>
                </a>
                {#if editingHighlight === entry.id}
                  <form class="note-form" onsubmit={(event) => saveNote(event, entry)}>
                    <label for="highlight-note-edit">Note</label>
                    <textarea id="highlight-note-edit" bind:value={editNote} maxlength={MAX_NOTE} rows="3"
                      onkeydown={(event) => {
                        // Escape cancels the edit; inside the library drawer it would otherwise close the drawer.
                        if (event.key === 'Escape') { event.preventDefault(); event.stopPropagation(); void finishEditNote(entry.id); }
                      }}></textarea>
                    <div class="button-row">
                      <button type="submit" class="primary" disabled={savingNote}>{savingNote ? 'Saving…' : 'Save note'}</button>
                      <button type="button" onclick={() => finishEditNote(entry.id)}>Cancel</button>
                    </div>
                  </form>
                {:else}
                  {#if entry.note}<p class="highlight-note">{entry.note}</p>{/if}
                  <div class="highlight-actions">
                    <button type="button" id={`highlight-edit-${entry.id}`} onclick={() => startEditNote(entry)}>
                      {entry.note ? 'Edit note' : 'Add note'}<span class="sr-only">{` for the highlight at ${where}: ${shortExcerpt(entry.quote, 60)}`}</span>
                    </button>
                    <button type="button" class="danger" disabled={deletingHighlight !== undefined} onclick={() => deleteHighlight(entry)}>
                      {@render icon('trash')}Delete<span class="sr-only">{` the highlight at ${where}: ${shortExcerpt(entry.quote, 60)}`}</span>
                    </button>
                  </div>
                {/if}
              </li>
            {/each}
          </ul>
        {:else}
          <p class="hint">Select text in the reader, then choose Highlight to save it here.</p>
        {/if}
        {#if highlightsProblem}<p class="field-error" role="alert">{highlightsProblem}</p>{/if}
        <p class="sr-only" role="status">{highlightsStatus}</p>
      </section>
    {/if}
    {#if book && outline.length}
      <nav aria-labelledby="contents-title" class="contents">
        <h2 id="contents-title">Contents</h2>
        <ul>
          {#each outline as item, index (index)}
            <li style:--depth={item.depth}>
              <a href={pageLink(item.page, item.block)} aria-current={item === currentSection ? 'location' : undefined}
                onclick={(event) => followCitation(event, item.page, [], item.block)}>
                <span>{item.title}</span><span class="hint">{pageName(item.page)}</span>
              </a>
            </li>
          {/each}
        </ul>
      </nav>
    {/if}
  </div>
{/snippet}

<svelte:window onpaste={pasteFile} onkeydown={pageKeys}
  ondragenter={dragEnter} ondragleave={dragLeave} ondragover={allowFileDrop} ondrop={dropFile} />

<input bind:this={fileInput} type="file" accept=".pdf,.epub,application/pdf,application/epub+zip" onchange={chooseFile} hidden />

<div class="app">
  <a href="#main-content" class="skip-link">Skip to content</a>
  {#if book}<a href="#question" class="skip-link" onclick={() => { tab = 'ask'; }}>Skip to question</a>{/if}
  <header class="topbar">
    {#if !wide.current}
      <button type="button" class="icon-button" aria-label="Library" aria-haspopup="dialog"
        aria-expanded={libraryOpen} aria-controls="library-drawer" onclick={() => { libraryOpen = true; }}>
        {@render icon('library')}
      </button>
    {/if}
    <h1 class="brand"><img src="/logo.svg" alt="" width="28" height="28" />Foliotrace</h1>
    {#if book}
      <p class="current-book" title={book.title}>
        <span class="book-name">{book.title}</span>
        <span class="hint">{isEpub ? `Location ${page} of ${book.pages}` : `${pageName(page)} · ${page} of ${book.pages}`}</span>
      </p>
    {/if}
    <button class="settings-toggle" type="button" aria-haspopup="dialog" aria-controls="settings-drawer"
      aria-expanded={settingsOpen} onclick={openSettings}>
      {@render icon('settings')}<span class="label-wide">Settings</span>
    </button>
  </header>

  <div class="notices">
    <span class="sr-only" role="status">{importStatus}</span>
    <span class="sr-only" role="status">{libraryStatus}</span>
    {#if importing}
      <div class="loading-progress">
        <label for="import-progress">Book import</label>
        <progress id="import-progress" max="100" value={importPercent} aria-describedby="import-stage"></progress>
        <span id="import-stage">{importStatus}{pagesProcessed ? ` · ${pagesProcessed}` : ''} · {importPercent}%</span>
      </div>
    {/if}
    {#if error}
      <div class="notice error" role="alert">
        <p>{error}</p>
        <button type="button" class="icon-button" aria-label="Dismiss error" onclick={() => { error = ''; }}>{@render icon('close')}</button>
      </div>
    {/if}
    {#if ollamaSetupFailed}
      <div class="notice" role="status">
        <div>
          <p>Ollama didn’t pass the setup check. Book search still works. See the launcher output for details.</p>
          {@render chromeRecovery()}
        </div>
        <button type="button" class="icon-button" aria-label="Dismiss notice" onclick={() => { ollamaSetupFailed = false; }}>{@render icon('close')}</button>
      </div>
    {/if}
  </div>

  <div class={['shell', { wide: wide.current, narrow: narrow.current }]}>
    {#if wide.current}
      <aside class="library panel" aria-labelledby="library-title">{@render library()}</aside>
    {/if}

    <main id="main-content" tabindex="-1">
      {#if !book}
        <section class="empty-library" aria-labelledby="empty-title">
          <h2 id="empty-title">Start your library</h2>
          <p>Import a PDF or EPUB to ask questions about it and open every citation where it appears in the book.</p>
          <button type="button" class="primary" disabled={importing} onclick={() => fileInput.click()}>{@render icon('upload')}Import book</button>
          <p class="hint">Or drop or paste a PDF or EPUB anywhere in this window.</p>
        </section>
      {:else}
        {#if narrow.current}
          <div class="tabs" role="tablist" aria-label="Workspace" tabindex="-1" onkeydown={tabKeys}>
            <button type="button" role="tab" id="ask-tab" bind:this={askTab} aria-selected={tab === 'ask'}
              tabindex={tab === 'ask' ? 0 : -1} onclick={() => { tab = 'ask'; }}>Ask</button>
            <button type="button" role="tab" id="read-tab" bind:this={readTab} aria-selected={tab === 'read'}
              tabindex={tab === 'read' ? 0 : -1} onclick={() => { tab = 'read'; }}>Read · {pageName(page)}</button>
          </div>
        {/if}

        <section class="reader panel" aria-labelledby="reader-title"
          role={narrow.current ? 'tabpanel' : undefined}
          hidden={narrow.current && tab !== 'read' ? 'until-found' : undefined}
          onbeforematch={() => { tab = 'read'; }}>
          <div class="reader-inner">
            <div class="reader-bar">
              <h2 id="reader-title" tabindex="-1" class="sr-only">Reader: {book.title}, {pageTitle(page)}</h2>
              <div class="pager" role="group" aria-label={isEpub ? 'Locations' : 'Pages'}>
                <button type="button" class="icon-button" aria-label={`Previous ${unit}`} aria-keyshortcuts="ArrowLeft"
                  disabled={page === 1} onclick={() => goTo(page - 1)}>{@render icon('prev')}</button>
                <form class="page-jump" onsubmit={(event) => {
                  event.preventDefault();
                  const value = Number(new FormData(event.currentTarget).get('page'));
                  if (Number.isSafeInteger(value)) goTo(value, [], { remember: true });
                }}>
                  <label for="page-number">{isEpub ? 'Location' : 'PDF page'}</label>
                  <input id="page-number" name="page" type="number" inputmode="numeric" min="1" max={book.pages}
                    value={page} required />
                  <span class="hint">of {book.pages}</span>
                  <button type="submit" class="sr-only-focusable">Go</button>
                </form>
                <button type="button" class="icon-button" aria-label={`Next ${unit}`} aria-keyshortcuts="ArrowRight"
                  disabled={page === book.pages} onclick={() => goTo(page + 1)}>{@render icon('next')}</button>
              </div>
              {#if isEpub && book.page_markers?.length}
                <form class="page-jump publisher-jump" aria-labelledby="publisher-page-label" onsubmit={jumpToPublisherPage}>
                  <label id="publisher-page-label" for="publisher-page">Publisher page</label>
                  <input id="publisher-page" name="publisher-page" type="text" maxlength="272" autocomplete="off"
                    enterkeyhint="go" spellcheck="false" aria-describedby="publisher-help" required
                    oninput={() => { publisherLookup = undefined; }} />
                  <span id="publisher-help" class="sr-only">Page labels from the book’s publisher, such as 12 or xiv. Citations still use locations.</span>
                  <button type="submit">Go</button>
                </form>
              {/if}
              <p class="page-meta" aria-live="polite">
                {#if label(page)}<span>Printed {label(page)}</span>{/if}
                {#if isEpub && publisherRange(page)}<span class="publisher-range">{publisherRange(page)}</span>{/if}
                {#if currentSection}<span class="section-name" title={currentSection.title}>{currentSection.title}</span>{/if}
              </p>
              <div class="reader-actions">
                <button type="button" id="highlight-button" title="Highlight the selected text"
                  aria-describedby={highlightHint ? 'highlight-hint' : undefined}
                  onpointerdown={() => { pressedSelection = readerSelection(); }}
                  onmousedown={(event) => event.preventDefault()}
                  onclick={startHighlight}>
                  {@render icon('highlight')}<span class="label-wide">Highlight</span>
                </button>
                {#if returnPage !== undefined}
                  <button type="button" onclick={() => history.back()}>{@render icon('back')}Back to {pageName(returnPage)}</button>
                {/if}
                {#if isEpub}
                  <a class="button-link" href={`/api/books/${book.id}/epub`} aria-label="Download EPUB" download>
                    {@render icon('download')}<span class="label-wide">Download EPUB</span>
                  </a>
                {:else}
                  <a class="button-link" href={`${pdfUrl}#page=${page}`} target="_blank" rel="noopener">
                    {@render icon('external')}<span class="label-wide">Open PDF</span><span class="sr-only"> (opens in a new tab)</span>
                  </a>
                {/if}
              </div>
            </div>
            {#if isEpub && publisherLookup}
              {@const lookup = publisherLookup}
              {@const choices = pageChoices(lookup.result)}
              <div class="publisher-choice" role="group" aria-labelledby="publisher-choice-message">
                <p id="publisher-choice-message" tabindex="-1" bind:this={publisherMessage}>
                  {#if lookup.result.kind === 'found'}
                    Publisher page {lookup.query} appears {lookup.result.matches.length} times. Choose one:
                  {:else if choices.length}
                    This book has no publisher page {lookup.query}. The nearest are:
                  {:else}
                    This book has no publisher page {lookup.query}.
                  {/if}
                </p>
                <div class="button-row">
                  {#each choices as { marker, labels } (`${marker.location}-${marker.block}`)}
                    {@const section = sectionOf(marker.location, marker.block)?.title}
                    {@const pages = lookup.result.kind === 'found' ? ''
                      : `${labels.length > 1 ? 'Pages' : 'Page'} ${labels.join(' and ')} · `}
                    <button type="button" onclick={() => openPublisherPage(marker)}>
                      {pages}Location {marker.location}{section ? ` · ${section}` : ''}{choices.some(choice => choice.marker.location === marker.location && choice.marker.block !== marker.block) ? ` · Block ${marker.block + 1}` : ''}
                    </button>
                  {/each}
                  <button type="button" onclick={() => { publisherLookup = undefined; document.getElementById('publisher-page')?.focus(); }}>Cancel</button>
                </div>
              </div>
            {/if}
            {#if highlightHint}
              <p id="highlight-hint" class="highlight-hint" role="status">{highlightHint}</p>
            {/if}
            {#if draftHighlight}
              {@const draft = draftHighlight}
              <form class="highlight-draft" aria-labelledby="highlight-draft-title" onsubmit={saveHighlight}>
                <p id="highlight-draft-title" class="highlight-draft-title">New highlight · {pageName(draft.page)}</p>
                <blockquote>{shortExcerpt(draft.quote)}</blockquote>
                <label for="highlight-note">Note <span class="hint">(optional)</span></label>
                <textarea id="highlight-note" bind:value={draftNote} maxlength={MAX_NOTE} rows="2"
                  onkeydown={(event) => {
                    if (event.key === 'Escape') { event.preventDefault(); void cancelHighlight(); }
                  }}></textarea>
                <div class="button-row">
                  <button type="submit" class="primary" disabled={savingHighlight}>{savingHighlight ? 'Saving…' : 'Save highlight'}</button>
                  <button type="button" disabled={savingHighlight} onclick={cancelHighlight}>Cancel</button>
                </div>
                {#if draftProblem}<p class="field-error" role="alert">{draftProblem}</p>{/if}
              </form>
            {/if}
            {#if isEpub}
              {#key book.id}
                <EpubReader bookId={book.id} location={page} locations={book.pages} {anchors} saved={pageHighlights} {missingNote} marks={findMarks}
                  target={epubTarget} linkHref={(target) => pageLink(target.location, target.block)} onnavigate={followEpubLink} />
              {/key}
            {:else}
              {#if PdfReader}
                {#key pdfUrl}
                  <PdfReader url={pdfUrl} {page} {anchors} saved={pageHighlights} {missingNote} marks={findMarks} onoutline={(items) => { outline = items; }} />
                {/key}
              {:else if pdfReaderFailed}
                <div class="notice error reader-load-error">
                  <p role="alert">The PDF reader couldn’t be loaded. Try again, or reload the app if Foliotrace was rebuilt.</p>
                  <div class="button-row">
                    <button type="button" onclick={retryPdfReader}>Try again</button>
                    <button type="button" onclick={() => location.reload()}>Reload app</button>
                  </div>
                </div>
              {:else}
                <p class="reader-loading hint" role="status"><span class="spinner" aria-hidden="true"></span>Loading the PDF reader…</p>
              {/if}
            {/if}
          </div>
        </section>

        <section class="assistant panel" aria-labelledby="questions-title"
          role={narrow.current ? 'tabpanel' : undefined}
          hidden={narrow.current && tab !== 'ask' ? 'until-found' : undefined}
          onbeforematch={() => { tab = 'ask'; }}>
          <div class="assistant-inner">
            <div class="assistant-body">
              <h2 id="questions-title">Ask this book</h2>
              <p role="status" class={['progress-line', { 'sr-only': !searching }]}>
                {#if searching}<span class="spinner" aria-hidden="true"></span>{/if}
                {searching ? progressText
                  : stopped ? 'Answer stopped.'
                  : (claims?.length ? 'Answer ready.' : (claims ? (askedPage ? `Not enough evidence in ${pageTitle(askedPage)}.` : 'Not enough evidence in this book.') : ''))}
              </p>
              {#if searching && downloadPercent !== undefined && downloadPercent < 100}
                <div class="loading-progress">
                  <label for="chrome-model-progress">Chrome AI model download</label>
                  <progress id="chrome-model-progress" max="100" value={downloadPercent}></progress>
                  <span>{downloadPercent}%</span>
                </div>
              {/if}
              {#if searching}
                <button type="button" onclick={stopAnswer}>{@render icon('stop')}{runningEngine ? 'Stop answering' : 'Stop searching'}</button>
              {/if}
              {#if retrievalNote && (searching || claims || pending)}
                <p class="hint retrieval-note">{retrievalNote}</p>
              {/if}
              {#if searching && draft?.length}
                <article class="answer draft" aria-labelledby="draft-title" aria-busy="true">
                  <h3 id="draft-title">Draft answer</h3>
                  {#each draft as text, index (index)}
                    <p class="answer-claim">{text}</p>
                  {/each}
                  <p class="hint">Sources appear when the answer is complete and its citations are checked.</p>
                </article>
              {/if}
              {#if pending && !searching}
                <div class="recovery">
                  {#if answerProblem}<p role="alert">{answerProblem}</p>{/if}
                  {#if failedEngine === 'Ollama' && !ollamaSetupFailed}{@render chromeRecovery()}{/if}
                  <div class="button-row">
                    <button type="button" onclick={() => generate('Ollama')}>{failedEngine === 'Ollama' || stopped ? 'Retry with Ollama' : 'Answer with Ollama'}</button>
                    {#if pending.prompt && failedEngine !== 'Chrome AI'}
                      <button type="button" onclick={() => generate('Chrome AI')}>{chromeState === 'available' ? 'Answer with Chrome AI' : 'Try Chrome AI (one-time download)'}</button>
                    {/if}
                  </div>
                </div>
              {/if}

              {#if claims}
                <article class="answer" aria-labelledby="answer-title">
                  <h3 id="answer-title" tabindex="-1" bind:this={answerHeading}>
                    {askedPage ? `Answer about ${pageName(askedPage)}` : 'Answer'}
                  </h3>
                  {#if answeredQuestion}<p class="asked">{answeredQuestion}</p>{/if}
                  {#each claims as claim (claim)}
                    <p class="answer-claim">
                      {claim.text}
                      {#each claim.pages as number (number)}
                        {@const index = sources.findIndex(source => source.page === number)}
                        {@render citation(number, claim.highlight_terms ?? claim.page_highlights?.[number] ?? [], `${index + 1}`, 'cite', `${index + 1}: source ${pageTitle(number)}`)}
                      {/each}
                    </p>
                  {:else}
                    <p>{askedPage ? `This ${unit} doesn’t have enough evidence to answer the question.` : 'I couldn’t find enough evidence in this book to answer that question.'}</p>
                  {/each}
                  {#if related.length}
                    <details class="evidence" bind:this={relatedDisclosure}>
                      <summary>Related passages ({related.length})</summary>
                      <p class="hint">Open a passage to read it in context.</p>
                      <ol>
                        {#each related as passage (passage)}
                          <li>
                            {#if passage.section}<strong>{passage.section}</strong>{/if}
                            {@render citation(passage.page, passage.anchors ?? [passage.excerpt], pageName(passage.page))}
                            <p>{shortExcerpt(passage.excerpt)}</p>
                          </li>
                        {/each}
                      </ol>
                    </details>
                  {/if}
                  {#if sources.length}
                    <h4>Sources</h4>
                    <ol class="sources">
                      {#each sources as source, index (source.page)}
                        <li>
                          <span class="cite" aria-hidden="true">{index + 1}</span>
                          {@render citation(source.page, source.terms, pageName(source.page))}
                          {#if sectionOf(source.page)}<span class="hint">{sectionOf(source.page)?.title}</span>{/if}
                        </li>
                      {/each}
                    </ol>
                  {/if}
                  {#if answerEngine && claims.length}
                    <p class="hint">{engineNote()}</p>
                  {/if}
                  {#if claims.length}
                    <div class="answer-actions">
                      <button type="button" onclick={copyAnswer}>
                        {@render icon(copyStatus === 'copied' ? 'check' : 'copy')}{copyStatus === 'copied' ? 'Copied' : 'Copy as Markdown'}
                      </button>
                      <p class={['hint', { 'copy-failed': copyStatus === 'failed' }]} role="status">{copyMessage}</p>
                    </div>
                  {/if}
                </article>
              {/if}

              {#if passages?.length && !related.length}
                <details class="evidence">
                  <summary>Evidence searched ({passages.length} {passages.length === 1 ? 'passage' : 'passages'})</summary>
                  <ol>
                    {#each passages as passage (passage)}
                      <li>
                        {#if passage.section}<strong>{passage.section}</strong>{/if}
                        {@render citation(passage.page, passage.anchors ?? [passage.excerpt], pageName(passage.page))}
                        <p>{passage.excerpt}</p>
                      </li>
                    {/each}
                  </ol>
                </details>
              {/if}

              <section class="history" aria-labelledby="history-title">
                <h3 id="history-title" tabindex="-1" bind:this={historyHeading}>Past questions <span class="count">{savedAnswers.length}</span></h3>
                {#if savedAnswers.length}
                  <ul>
                    {#each savedAnswers as entry (entry.id)}
                      <li>
                        <button type="button" class="history-open" disabled={searching} onclick={() => reopenAnswer(entry)}>
                          <span>{entry.question}</span>
                          <span class="hint">{entry.page ? pageName(entry.page) : 'Whole book'} · {entry.engine}</span>
                        </button>
                        <button type="button" class="icon-button" disabled={deletingAnswer !== undefined}
                          aria-label={`Delete saved answer to: ${entry.question}`} onclick={() => deleteAnswer(entry)}>{@render icon('trash')}</button>
                      </li>
                    {/each}
                  </ul>
                {:else}
                  <p class="hint">Answers you get are saved here.</p>
                {/if}
                {#if historyProblem}<p role="alert">{historyProblem}</p>{/if}
                <p class="sr-only" role="status">{historyStatus}</p>
              </section>
            </div>

            <form class="composer" aria-labelledby="questions-title" onsubmit={ask}>
              <label for="question" class="sr-only">Question about {book.title}</label>
              <textarea id="question" bind:value={question} required maxlength="2000" rows="2"
                placeholder="Ask about this book…"
                onkeydown={(event) => {
                  if (event.key === 'Enter' && !event.shiftKey && !event.isComposing) {
                    event.preventDefault();
                    event.currentTarget.form?.requestSubmit();
                  }
                }}
                aria-describedby="composer-help"></textarea>
              <p id="composer-help" class="sr-only">Press Enter to ask, Shift+Enter for a new line.</p>
              <div class="composer-row">
                <fieldset class="segmented">
                  <legend class="sr-only">Search scope</legend>
                  <label><input type="radio" name="scope" value="book" bind:group={scope} /><span>Whole book</span></label>
                  <label><input type="radio" name="scope" value="page" bind:group={scope} /><span>This {unit} <span class="hint">({pageName(page)})</span></span></label>
                </fieldset>
                {#key book.id}
                  <QuestionDictation disabled={searching} ontranscript={(transcript) => {
                    const combined = [question.trimEnd(), transcript].filter(Boolean).join(' ');
                    question = combined.slice(0, 2000);
                    return combined.length <= 2000;
                  }} />
                {/key}
                <button type="submit" class="primary ask-button" disabled={searching || !question.trim()}>Ask</button>
              </div>
            </form>
          </div>
        </section>
      {/if}
    </main>
  </div>

  {#if dragDepth > 0 && !importing}
    <div class="drop-overlay" aria-hidden="true"><p>{@render icon('upload')}Drop the book to import it</p></div>
  {/if}
</div>

{#if !wide.current}
  <LibraryDrawer bind:open={libraryOpen} label="Library">
    {@render library()}
  </LibraryDrawer>
{/if}

<dialog id="delete-book" class="confirm-dialog" bind:this={deleteDialog}
  aria-labelledby="delete-title" aria-describedby="delete-description"
  onclose={() => { deleteTarget = undefined; }}>
  {#if deleteTarget}
    <h1 id="delete-title">Delete “{deleteTarget.title}”?</h1>
    <p id="delete-description">
      This removes {removalList(deleteTarget.answerCount, deleteTarget.highlightCount, deleteTarget.format)} from this computer.
      You can import the {deleteTarget.format.toUpperCase()} again{deleteTarget.answerCount || deleteTarget.highlightCount
        ? `, but saved ${[deleteTarget.answerCount ? 'answers' : '', deleteTarget.highlightCount ? 'highlights' : ''].filter(Boolean).join(' and ')} can’t be recovered.`
        : '.'}
    </p>
    <form method="dialog" class="button-row confirm-actions">
      <button type="button" class="danger-strong" onclick={deleteConfirmedBook}>Delete book</button>
      <!-- svelte-ignore a11y_autofocus (Focus starts on the safe choice when the confirmation opens.) -->
      <button type="submit" value="cancel" autofocus>Cancel</button>
    </form>
  {/if}
</dialog>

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
      <label for="page-numbering">Page numbers in citations</label>
      <select id="page-numbering" name="numbering" bind:value={numbering} aria-describedby="numbering-help"
        onchange={(event) => localStorage.setItem('foliotrace-numbering', event.currentTarget.value)}>
        <option value="label">Printed page numbers</option>
        <option value="pdf">PDF page numbers</option>
      </select>
      <p id="numbering-help">Printed page numbers come from labels in the PDF and match the page you see. PDF page numbers count from the first page of the file. EPUB citations always use locations.</p>
    </div>
    <div class="setting">
      <label for="answer-engine">Answer engine</label>
      <select id="answer-engine" name="engine" bind:value={preferredEngine} aria-describedby="answer-engine-help"
        onchange={(event) => localStorage.setItem('foliotrace-answer-engine', event.currentTarget.value)}>
        <option value="auto">Automatic</option>
        <option value="ollama">Ollama{ollamaModel ? ` (${ollamaModel})` : ''}</option>
      </select>
      <p id="answer-engine-help">Automatic uses the <a href="https://developer.chrome.com/docs/ai/prompt-api" target="_blank" rel="noopener">Chrome Prompt API<span class="sr-only"> (opens in a new tab)</span></a> (Gemini Nano) when its model is ready, and Ollama otherwise.</p>
    </div>
    <div class="setting">
      <h3 id="semantic-title">Semantic index <span class="tag">Experimental</span></h3>
      <label class="check">
        <input type="checkbox" name="semantic" checked={semantic?.enabled ?? false} disabled={!semantic}
          aria-describedby="semantic-help" onchange={(event) => setSemanticIndexing(event.currentTarget)} />
        Build semantic indexes with Ollama
      </label>
      <p id="semantic-help">
        Adds a Build semantic index button for each book. It embeds the book’s passages with
        {semantic?.model ?? 'a local embedding model'} so they can be found by meaning. One book is indexed
        at a time, and indexing waits while an answer is being written. A 670-page book took about
        53 minutes on a CPU-only Intel Mac.
      </p>
      <label class="check">
        <input type="checkbox" name="hybrid" checked={semantic?.hybrid ?? false} disabled={!semantic}
          aria-describedby="hybrid-help" onchange={(event) => setSemanticIndexing(event.currentTarget, 'hybrid')} />
        Use hybrid search for answers
      </label>
      <p id="hybrid-help">
        Whole-book questions combine keyword search with the book’s finished semantic index, which finds
        passages worded differently from your question. Each question waits up to 3 seconds for Ollama.
        Without a ready index, or if Ollama is slow or offline, keyword search is used and the answer says so.
        Find in book and questions about one page always use keyword search.
      </p>
      {#if semanticSettingProblem}<p class="field-error" role="alert">{semanticSettingProblem}</p>{/if}
    </div>
    <div class="setting">
      <h3>Keyboard</h3>
      <p>Use ← and → to move between pages or EPUB locations when the focus isn’t in a text field.</p>
    </div>
  </div>
</dialog>
