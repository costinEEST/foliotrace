export type ModelAvailability = 'unavailable' | 'downloadable' | 'downloading' | 'available';

export type BrowserPrompt = {
  instructions: string;
  input: string;
  schema: Record<string, unknown>;
};

type PromptOptions = { responseConstraint: Record<string, unknown>; signal: AbortSignal };

type BrowserSession = {
  prompt(input: string, options: PromptOptions): Promise<string>;
  /** Streams the response in chunks, each continuing the text before it. */
  promptStreaming?(input: string, options: PromptOptions): ReadableStream<string>;
  destroy(): void;
};

type BrowserModel = {
  availability(): Promise<ModelAvailability>;
  create(options: {
    initialPrompts: { role: 'system'; content: string }[];
    signal: AbortSignal;
    monitor: (monitor: EventTarget) => void;
  }): Promise<BrowserSession>;
};

export function isGoogleChrome(): boolean {
  const agent = navigator as Navigator & { userAgentData?: { brands: { brand: string }[] } };
  return agent.userAgentData
    ? agent.userAgentData.brands.some(({ brand }) => brand === 'Google Chrome')
    : /\bChrome\//.test(agent.userAgent) && !/\b(?:Edg\w*|OPR|Vivaldi|SamsungBrowser)\//.test(agent.userAgent);
}

function chromeModel(): BrowserModel | undefined {
  if (!isGoogleChrome() || !isSecureContext) return;
  return (globalThis as typeof globalThis & { LanguageModel?: BrowserModel }).LanguageModel;
}

export async function browserAvailability(): Promise<ModelAvailability> {
  try {
    return await chromeModel()?.availability() ?? 'unavailable';
  } catch {
    return 'unavailable';
  }
}

export async function answerInChrome(
  prompt: BrowserPrompt,
  signal: AbortSignal,
  progress: (fraction: number) => void,
  written: (text: string) => void,
): Promise<unknown> {
  const model = chromeModel();
  if (!model) throw new Error('Chrome AI is unavailable.');
  const session = await model.create({
    initialPrompts: [{ role: 'system', content: prompt.instructions }],
    signal,
    monitor(target) {
      target.addEventListener('downloadprogress', (event) => {
        if (event instanceof ProgressEvent && event.total > 0) {
          progress(Math.min(1, Math.max(0, event.loaded / event.total)));
        }
      });
    },
  });
  const options = { responseConstraint: prompt.schema, signal };
  try {
    if (!session.promptStreaming) return JSON.parse(await session.prompt(prompt.input, options));
    const reader = session.promptStreaming(prompt.input, options).getReader();
    let text = '';
    try {
      while (true) {
        const { value, done } = await reader.read();
        if (done) break;
        text += value;
        written(text);
      }
    } finally {
      reader.releaseLock();
    }
    return JSON.parse(text);
  } finally {
    session.destroy();
  }
}
