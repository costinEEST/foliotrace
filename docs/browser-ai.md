# Browser AI APIs

Browser support checked on December 5, 2026. Foliotrace prefers **Chrome AI**
for answers when the Google Chrome profile can run the model. Ollama is the
default on other browsers and when Chrome reports the model is unavailable.

## APIs available to web apps

| Web API | JavaScript global | What it does |
| --- | --- | --- |
| Prompt | `LanguageModel` | Answers prompts and can constrain output to a JSON schema. Foliotrace uses it for cited answers in compatible Chrome profiles. |
| Summarizer | `Summarizer` | Condenses supplied text into a summary. |
| Writer | `Writer` | Drafts text from a writing request. |
| Rewriter | `Rewriter` | Rephrases supplied text or adjusts its tone or length. |
| Proofreader | `Proofreader` | Suggests corrections for spelling, grammar, and punctuation. |
| Translator | `Translator` | Translates text for a specified source and target language pair. |
| Language Detector | `LanguageDetector` | Identifies likely languages in supplied text. |

Browser versions, rollout stages, and model requirements vary by API. Check the
vendor's current status and probe the API from the page where the app runs.
Translation and language detection have their own models and availability
checks. Edge additionally documents a [Decisions API preview](https://learn.microsoft.com/en-us/microsoft-edge/web-ai/decisions-api)
for classifying text and a [local speech recognition preview](https://learn.microsoft.com/en-us/microsoft-edge/web-ai/speech-recognition-api)
for transcribing speech.
[Chrome API status](https://developer.chrome.com/docs/ai/built-in-apis) ·
[Edge web AI documentation](https://learn.microsoft.com/en-us/microsoft-edge/developer/#ai-for-the-web)

## Microsoft Edge setup

1. Check `edge://version`. Microsoft documents local testing of the Prompt API
   in **Edge 158 or later**.
2. Open `edge://flags`, search for **Prompt API**, select **Enabled**, and
   restart Edge. Use the corresponding **Summarizer API**, **Writer API**,
   **Rewriter API**, or **Proofreader API** flag when testing those previews.
3. In **Settings → Copilot and AI**, check that **On-device AI** is enabled.
4. Open `edge://on-device-internals`. Microsoft expects a **Device performance
   class** of **Medium** or higher for the Prompt API preview. Check that the
   volume holding the Edge profile has at least **20 GB free** and that the
   initial download can use an unmetered connection.
5. Open Foliotrace at `http://127.0.0.1:8000` in the same profile and run the
   [DevTools check](#check-availability-in-devtools). Microsoft's
   [Prompt API playground](https://microsoftedge.github.io/Demos/built-in-ai/playgrounds/prompt-api/)
   can also test generation independently of Foliotrace. Opening the playground
   or using its controls may start a model download.

For testing on a hosted site, check Microsoft's origin trial instructions.
[Edge Prompt API setup](https://learn.microsoft.com/en-us/microsoft-edge/web-ai/prompt-api#enable-the-prompt-api) ·
[Writing Assistance flags](https://learn.microsoft.com/en-us/microsoft-edge/web-ai/writing-assistance-apis#enable-the-writing-assistance-apis) ·
[Proofreader setup](https://learn.microsoft.com/en-us/microsoft-edge/web-platform/proofreader-api)

### Diagnose Edge's unavailable result

On December 5, 2026, the Intel Mac reported **Medium** in Edge's diagnostics.
After the Prompt API flag was enabled, the Foliotrace tab exposed
`LanguageModel` and returned **`unavailable`**. The console on
`edge://on-device-internals` returned **API absent**. Use the Foliotrace result
to assess what the app can access. Generation was unverified.

- If the API is absent on Foliotrace, check the Edge version, flag, restart,
  profile, and secure context. On managed installations, check
  `edge://policy` for `BuiltInAIAPIsEnabled`.
- If it returns `unavailable`, check **On-device AI**, free disk space on the
  profile volume, and connection metering. On managed installations, also
  check `GenAILocalFoundationalModelSettings` and `ComponentUpdatesEnabled`.
- In `edge://on-device-internals`, inspect **Broker State → Use Cases** for
  an unavailable reason and **Assets** for download errors, if those tables
  contain entries. Use **Event Logs** for diagnostic details. Edge also
  offers **Enable on device AI model debug logs** in `edge://flags`.
  Inspecting these panels is enough for the availability check.

[Edge model availability](https://learn.microsoft.com/en-us/microsoft-edge/web-ai/prompt-api#availability-of-the-aion-instruct-model) ·
[Edge built-in AI policy](https://learn.microsoft.com/en-us/deployedge/microsoft-edge-policies/builtinaiapisenabled)

## Google Chrome setup

1. Use desktop **Chrome 148 or later** for the Prompt API. Chrome Stable
   exposes the API on supported devices without a preview flag.
2. Check the volume holding your Chrome profile for at least **22 GB free**.
   Chrome documents a CPU path with at least **16 GB RAM and four CPU cores**,
   or a GPU path with **more than 4 GB VRAM**. The first download needs an
   unmetered connection.
3. Open Foliotrace and run the [DevTools check](#check-availability-in-devtools).
   Inspect `chrome://on-device-internals` for model information and
   **Event Logs** for errors. If Chrome blocks that diagnostics page, follow
   its instructions on `chrome://chrome-urls` to enable internal debugging pages.

On December 5, 2026, Chrome **158.0.8127.108** on the Intel Mac returned
**`downloadable`** on `http://127.0.0.1:8000` in a temporary profile with
default AI settings. The check did not start a model download or test
generation.

For Chrome for Testing or Puppeteer profiles, Google documents the launch
arguments `--enable-features=OptimizationHints,OnDeviceAiDefaultEnabled` and
`--optimization-guide-performance-class=5`. Use a persistent test profile so
the downloaded model can be reused. These are test overrides. Check real
availability on a normal profile before treating a device as supported.
[Chrome Prompt API requirements](https://developer.chrome.com/docs/ai/prompt-api#review_the_hardware_requirements) ·
[Chrome model debugging](https://developer.chrome.com/docs/ai/debug-built-in-model) ·
[Browser automation setup](https://developer.chrome.com/docs/modern-web-guidance/guides/built-in-ai/language-model#built-in-ai-live-browser-checks)

## Check availability in DevTools

Open **DevTools → Console** on the Foliotrace tab or another ordinary secure
webpage. Run these read-only checks to distinguish an exposed API from a ready
model. They do not start a model download.

```js
isSecureContext
await globalThis.LanguageModel?.availability?.() ?? 'API absent'
```

| Result | Meaning |
| --- | --- |
| `API absent` | The current page cannot access the API. Check the browser, version, flags, and page context. |
| `unavailable` | The API is exposed, but the model is unavailable for this profile, device, or request. |
| `downloadable` | The browser can provision the model. Start setup from a user click. |
| `downloading` | The browser is provisioning it. Wait for readiness. |
| `available` | Try a short prompt in the vendor's playground to confirm generation. |

For a task API, check its own global and required options. For example, check
`Translator.availability({ sourceLanguage: 'en', targetLanguage: 'ro' })`
for English to Romanian translation. When testing an app integration, check
the console for session or context errors, and the Network panel for the
app's passage request. A browser-generated answer should use that request and
skip Foliotrace's Ollama answer endpoint. A browser-managed model download may
appear in the browser's diagnostics separately from the page's requests.
[Chrome availability and session creation](https://developer.chrome.com/docs/ai/prompt-api#use_the_prompt_api) ·
[Edge Translator API](https://learn.microsoft.com/en-us/microsoft-edge/web-platform/translator-api)

## Firefox, Safari, and Foliotrace

Firefox and Safari do not expose the Prompt API to ordinary webpages.
Firefox's experimental inference API is for extensions, and WebKit opposes
the current Prompt API proposal. Foliotrace can use
[local Ollama](local-models.md) from both browsers.
[Mozilla's standards position](https://github.com/mozilla/standards-positions/issues/1213) ·
[Firefox extension AI API](https://firefox-source-docs.mozilla.org/toolkit/components/ml/extensions.html) ·
[WebKit's standards position](https://github.com/WebKit/standards-positions/issues/495)

Foliotrace keeps PDF import, OCR, and retrieval in FastAPI. Chrome receives
the retrieved passages and generates structured claims with passage IDs.
Foliotrace validates those IDs against the supplied passages and resolves the
PDF pages and highlights. If Chrome needs a model download, select
**Set up Chrome AI and answer** to start setup and see its progress, or
**Answer with Ollama** to use the local Ollama server instead. A failed
Chrome generation keeps the passages available for an Ollama retry. Edge
support remains available for independent testing through its playground.
