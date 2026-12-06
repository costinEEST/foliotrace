/** Read a response body as newline-delimited JSON, one value per line. */
export async function* ndjson<T>(body: ReadableStream<Uint8Array<ArrayBuffer>>): AsyncGenerator<T> {
  const reader = body.pipeThrough(new TextDecoderStream()).getReader();
  let buffered = '';
  try {
    while (true) {
      const { value, done } = await reader.read();
      if (done) break;
      const lines = (buffered + value).split('\n');
      buffered = lines.pop() ?? '';
      for (const line of lines) if (line.trim()) yield JSON.parse(line);
    }
    if (buffered.trim()) yield JSON.parse(buffered);
  } finally {
    await reader.cancel().catch(() => undefined);
    reader.releaseLock();
  }
}

/**
 * Close the strings, arrays and objects a JSON prefix leaves open, so a
 * model's unfinished answer can be parsed. Returns undefined while the prefix
 * ends somewhere that has no value yet, such as after a key or comma.
 */
function closeJson(prefix: string): unknown {
  const closers: string[] = [];
  let inString = false;
  let escaped = false;
  for (const character of prefix) {
    if (inString) {
      if (escaped) escaped = false;
      else if (character === '\\') escaped = true;
      else if (character === '"') inString = false;
    } else if (character === '"') inString = true;
    else if (character === '{') closers.push('}');
    else if (character === '[') closers.push(']');
    else if (character === '}' || character === ']') closers.pop();
  }
  let text = prefix;
  if (inString) {
    // Drop an escape sequence that is still being written, such as \ or \u00.
    text = text.replace(/(^|[^\\])((?:\\\\)*)\\(?:u[\da-fA-F]{0,3})?$/, '$1$2') + '"';
  }
  text = text.trimEnd().replace(/,$/, '') + closers.reverse().join('');
  try {
    return JSON.parse(text);
  } catch {
    return undefined;
  }
}

/**
 * The claim texts written so far in a structured answer that is still
 * streaming. They are drafts: citations are checked only once it is complete.
 */
export function draftClaims(prefix: string): string[] | undefined {
  const answer = closeJson(prefix);
  if (typeof answer !== 'object' || answer === null || !('claims' in answer)) return;
  if (!Array.isArray(answer.claims)) return;
  return answer.claims
    .map((claim: unknown) => typeof claim === 'object' && claim !== null && 'text' in claim ? claim.text : '')
    .filter((text: unknown): text is string => typeof text === 'string' && text.trim() !== '');
}
