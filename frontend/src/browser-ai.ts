export type ModelAvailability = 'unavailable' | 'downloadable' | 'downloading' | 'available';

export type BrowserPrompt = {
  instructions: string;
  input: string;
  schema: Record<string, unknown>;
};

type BrowserSession = {
  prompt(input: string, options: { responseConstraint: Record<string, unknown>; signal: AbortSignal }): Promise<string>;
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
  prompt: BrowserPrompt, signal: AbortSignal, progress: (fraction: number) => void,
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
  try {
    return JSON.parse(await session.prompt(prompt.input, { responseConstraint: prompt.schema, signal }));
  } finally {
    session.destroy();
  }
}
