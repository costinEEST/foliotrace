<script lang="ts">
  import { onDestroy } from 'svelte';

  interface Recognition extends EventTarget {
    lang: string;
    interimResults: boolean;
    start(): void;
    stop(): void;
    abort(): void;
    addEventListener(type: 'result', listener: (event: SpeechRecognitionEvent) => void): void;
    addEventListener(type: 'error', listener: (event: SpeechRecognitionErrorEvent) => void): void;
    addEventListener(type: 'start' | 'audioend' | 'end' | 'nomatch', listener: () => void): void;
  }

  let { disabled, ontranscript }: {
    disabled: boolean;
    ontranscript: (transcript: string) => boolean;
  } = $props();

  const browser = window as Window & {
    SpeechRecognition?: new () => Recognition;
    webkitSpeechRecognition?: new () => Recognition;
  };
  const SpeechRecognizer = browser.isSecureContext
    ? browser.SpeechRecognition ?? browser.webkitSpeechRecognition
    : undefined;
  let recognition: Recognition | undefined;
  let phase = $state<'idle' | 'starting' | 'listening' | 'stopping'>('idle');
  let status = $state('');
  // The privacy note matters before the first use; afterwards it is noise.
  let noted = $state(localStorage.getItem('foliotrace-dictation-noted') === 'yes');

  function cancel() {
    const active = recognition;
    recognition = undefined;
    if (active) {
      phase = 'idle';
      status = '';
      active.abort();
    }
  }

  $effect(() => {
    if (disabled) cancel();
  });
  onDestroy(cancel);

  function dictate() {
    if (recognition) {
      phase = 'stopping';
      status = 'Finishing dictation…';
      recognition.stop();
      return;
    }
    if (!SpeechRecognizer) return;
    if (!noted) localStorage.setItem('foliotrace-dictation-noted', 'yes');

    const active = new SpeechRecognizer();
    let hasOutcome = false;
    let interimTranscript = '';
    recognition = active;
    active.lang = navigator.language;
    active.interimResults = true;
    phase = 'starting';
    status = 'Preparing speech recognition. Check for a browser prompt.';
    function appendTranscript(transcript: string) {
      status = ontranscript(transcript)
        ? 'Dictation added. Review your question before submitting.'
        : 'The question reached its 2,000-character limit.';
    }
    active.addEventListener('start', () => {
      if (recognition !== active || phase !== 'starting') return;
      phase = 'listening';
      status = 'Listening. Speak your question.';
    });
    active.addEventListener('audioend', () => {
      if (recognition !== active || hasOutcome) return;
      phase = 'stopping';
      status = 'Processing your speech…';
    });
    active.addEventListener('result', event => {
      if (recognition !== active || disabled) return;
      const results = Array.from(event.results).slice(event.resultIndex);
      interimTranscript = results.filter(result => !result.isFinal)
        .map(result => result[0].transcript.trim()).join(' ').trim();
      const transcript = results
        .filter(result => result.isFinal).map(result => result[0].transcript.trim()).join(' ').trim();
      if (!transcript) return;
      hasOutcome = true;
      appendTranscript(transcript);
    });
    active.addEventListener('nomatch', () => {
      if (recognition !== active || hasOutcome || interimTranscript) return;
      status = 'No words were recognized. Try again after the Listening message appears.';
      hasOutcome = true;
    });
    active.addEventListener('error', event => {
      if (recognition !== active) return;
      hasOutcome = true;
      switch (event.error) {
        case 'not-allowed':
          status = 'Microphone access was blocked. Check this site’s microphone permission.';
          break;
        case 'service-not-allowed':
          status = 'The speech service was blocked. Check your browser’s speech recognition settings and approve its model download if prompted.';
          break;
        case 'language-not-supported':
          status = `Speech recognition does not support your browser’s preferred language (${active.lang}).`;
          break;
        case 'audio-capture':
          status = 'No microphone was available. Check your audio input or type your question.';
          break;
        case 'no-speech':
          status = 'No speech was detected. Try dictating again.';
          break;
        default:
          status = 'Speech recognition failed. Try again or type your question.';
      }
    });
    active.addEventListener('end', () => {
      if (recognition !== active) return;
      recognition = undefined;
      if (!hasOutcome && !disabled && interimTranscript) appendTranscript(interimTranscript);
      else if (!hasOutcome) status = 'No transcript received. Wait for the Listening message before speaking, then try again.';
      phase = 'idle';
    });
    try {
      active.start();
    } catch {
      recognition = undefined;
      phase = 'idle';
      status = 'Dictation could not start. Try again or type your question.';
    }
  }
</script>

{#if SpeechRecognizer}
  <div class="dictation">
    <button type="button" class={['icon-button', { listening: phase === 'listening' }]}
      aria-describedby={noted ? undefined : 'dictation-privacy'}
      aria-pressed={phase !== 'idle'}
      aria-label={phase === 'idle' ? 'Dictate question' : phase === 'stopping' ? 'Finishing dictation' : 'Stop dictation'}
      disabled={disabled || phase === 'stopping'} onclick={dictate}>
      <svg class="icon" aria-hidden="true" viewBox="0 0 24 24">
        <rect x="9" y="3" width="6" height="11" rx="3" /><path d="M5 11a7 7 0 0 0 14 0M12 18v3" />
      </svg>
    </button>
    {#if !noted}
      <small id="dictation-privacy">Your browser may send audio to its speech service.</small>
    {/if}
    <p class={['dictation-status', { 'sr-only': !status }]} role="status">{status}</p>
  </div>
{/if}

<style>
  .dictation {
    display: contents;
  }
  small { color: var(--muted); font-size: 0.8rem; flex-basis: 100%; order: 10; }
  .dictation-status { flex-basis: 100%; order: 11; margin: 0; font-size: 0.875rem; color: var(--muted); }
  .listening { border-color: var(--danger); color: var(--danger); }
</style>
