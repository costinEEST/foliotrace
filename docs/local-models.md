# Running local models for Foliotrace

## Start Ollama and choose a model

When using Ollama for answers, Foliotrace sends retrieved book passages to
`127.0.0.1:11434` and defaults to `qwen3.5:4b`. PDF search remains available
when Ollama is offline. Install Ollama for your operating system, then start
the app or run `ollama serve` in a separate terminal if you use the CLI.
[Ollama downloads](https://ollama.com/download)

| Command | Purpose |
| --- | --- |
| `ollama --version` | Check the installed version. |
| `ollama serve` | Start the local server from the CLI. |
| `ollama list` | Confirm the server responds and list downloaded models. |
| `ollama pull qwen3.5:4b` | Download the default model if it is missing. |
| `ollama pull qwen3.5:9b-q4_K_M` | Download the larger 6.6 GB candidate for comparison. |
| `ollama ps` | Inspect loaded models, CPU or GPU placement, and context size. |

See the [Qwen 3.5 model tags](https://ollama.com/library/qwen3.5/tags) for
available variants and download sizes.

Set `FOLIOTRACE_OLLAMA_MODEL` before starting FastAPI to try another installed
model that supports structured responses. Use another port to compare it while
the default app is running on port 8000.

```sh
FOLIOTRACE_OLLAMA_MODEL=qwen3.5:9b-q4_K_M \
  uv run --locked uvicorn backend.main:app --port 8001
```

Open <http://127.0.0.1:8001>, select a book, and use **Ask book**. Opening
a citation should jump to the physical PDF page and highlight a matching
passage when available.

## Check a new machine

For setup without manually installing Node.js or Python, use the
[first-run launcher](../README.md#run-locally). The commands below are
available once uv is installed.

Run these commands from the repository root in Windows PowerShell or a macOS
or Linux terminal. The [launcher script](../scripts/local.py) uses the Python
standard library, so the inventory works before installing the app dependencies.
Install [uv](https://docs.astral.sh/uv/getting-started/installation/) first.

```sh
# Inspect the OS, CPU architecture and thread count, physical RAM, and model disk.
uv run --no-project --python 3.14 python scripts/local.py check

# Install dependencies, start Ollama if needed, and serve the app.
uv run --no-project --python 3.14 python scripts/local.py start

# In a second terminal, check that the model actually answers at the app's context size.
uv run --no-project --python 3.14 python scripts/local.py check --probe
```

Install Node.js 26 and Ollama separately before launching. Reopen the terminal
after installation if the tools are missing from PATH. On Windows, use
Ollama's native installer. On macOS, use the app or CLI. On Linux, use the
distribution-appropriate Ollama installation. The same script can report
hardware on other Unix systems where Python and its tools are available. For
Ollama itself, use the vendor's supported macOS, Linux, or Windows builds.
[Windows setup](https://docs.ollama.com/windows) ·
[macOS setup](https://docs.ollama.com/macos) ·
[Linux setup](https://docs.ollama.com/linux)

`check` reports whether the Ollama server is reachable and whether
`qwen3.5:4b` is installed. It does not start the server or download a model.
The default model occupied about **3.32 GB** on the test Mac. Leave additional
space for the runtime, app dependencies, and PDFs. If Ollama runs under
a service account or points at a different model directory, check free space
on that volume. The script can see `OLLAMA_MODELS` from its own environment.

`check --probe` tests structured generation with an 8,192-token context and
the app's 120-second timeout. It prints elapsed time and Ollama's reported
CPU/GPU placement. A passing probe shows the model can load and return
structured output on that machine. Use the book evaluation below to judge
actual answer speed and citations. Intel Macs use CPU inference with Ollama.
On Windows and Linux, acceleration depends on the GPU and driver. Use
`ollama ps` to confirm where the model is loaded.
[Ollama GPU support](https://docs.ollama.com/gpu)

The Python launcher installs project dependencies and pulls a missing model.
Add `--check-model` to `start` to run a probe and still open the PDF library
if it fails. Add `--no-ollama` to skip managing Ollama. With the manual Python
command, install uv, Node.js/npm, Ollama, and optional Tesseract through their
own installers or package managers.

## Compare models

On macOS, check the operating system, architecture, RAM, GPUs, and available
space on the model volume. Adjust the last path if the Ollama service uses an
`OLLAMA_MODELS` override. Ollama supports macOS 14 or newer and uses CPU
inference on Intel Macs. [Ollama macOS requirements](https://docs.ollama.com/macos)

```sh
sw_vers
uname -m
system_profiler SPHardwareDataType SPDisplaysDataType
df -h "${OLLAMA_MODELS:-$HOME/.ollama/models}"
```

Run the short benchmark from the repository root. It uses a 2,048-token context
and reports total latency, model load time, output tokens per second, and
whether the model repeated the requested citation ID. The first run may
include a model load, and the second normally reuses a loaded model.

```sh
uv run --locked python -m backend.benchmark_ollama --model qwen3.5:4b
uv run --locked python -m backend.benchmark_ollama --model qwen3.5:9b-q4_K_M
ollama ps
```

Then run the book-answer evaluation with the same 670-page *Effective Python*
PDF used by the [retrieval evaluation](../README.md#evaluate-retrieval).
Each command uses the same isolated index and the same answer path as the
app, with an 8,192-token context for model-generated answers.

```sh
FOLIOTRACE_OLLAMA_MODEL=qwen3.5:4b \
  uv run --locked python -m backend.evaluate_answers "/path/to/Effective Python.pdf" \
  --data-dir .foliotrace/eval-index

FOLIOTRACE_OLLAMA_MODEL=qwen3.5:9b-q4_K_M \
  uv run --locked python -m backend.evaluate_answers "/path/to/Effective Python.pdf" \
  --data-dir .foliotrace/eval-index
```

The evaluator prints each answer, physical citations, and elapsed time. It
returns exit status 1 when a check fails or Ollama is unavailable. The iterator
question can be answered directly from the traceback on PDF page 108, so the
sorted insertion answer and the unsupported Flask-to-FastAPI question are the
model comparisons in this suite. For broader comparisons, use the same PDF
index and settings and check whether each cited page supports the claim.

### Model decision for the Intel Mac

We kept **`qwen3.5:4b` as the default** after testing both models on December 5,
2026. Both ran through Ollama's `llamacpp` runner on the CPU. The 9B model loaded
successfully during testing.

| Measurement | `qwen3.5:4b` | `qwen3.5:9b-q4_K_M` |
| --- | ---: | ---: |
| Short prompt, first run | 20.39 s | 37.09 s |
| Short prompt, warm repeat | 7.88 s | 11.64 s |
| Warm output speed | 7.54 tokens/s | 4.07 tokens/s |
| Sorted insertion question | 81.8 s, cited page 529 | Timed out at 120 s |
| Unsupported Flask-to-FastAPI question | 70.7 s, abstained | 111.9 s, abstained |
| Book checks passed, including the direct traceback case | 3/3 | 2/3 |

Both short answers identified the exception. The 9B reply included the requested
passage ID, but attributed a `try`/`except` example to a passage that did not
contain one. The app's structured citation check is a separate test. These
are single-run measurements, and timing can vary with model loading, caching,
and system load.

In Chrome, we ran the 9B-configured app on port 8001 and asked how to use
`bisect_left` to find an insertion position. The result list appeared during
generation. Its page 529 link opened and highlighted the source. Ollama
generation reached the app's 120-second timeout and the excerpts stayed
available. For this laptop and sample, the 4B model completed both model-driven
checks within the timeout and was the better fit for interactive use.

After testing, we unloaded and removed the 9B model. These commands leave
`qwen3.5:4b` installed and list the remaining models. Run `ollama stop` if
`ollama ps` shows that the 9B model is loaded.

```sh
ollama stop qwen3.5:9b-q4_K_M
ollama rm qwen3.5:9b-q4_K_M
ollama list
```

## Future candidate for more capable laptops and desktops

**Qwen4-35B-A3B** is a candidate for a future Foliotrace evaluation on a
memory-rich Apple Silicon laptop or desktop, or on a workstation with a
supported GPU and sufficient system RAM. The standard Ollama model is a
36–37 GB download. Check memory headroom for the model, context, runtime,
and other apps, along with free disk space, before downloading. On macOS,
Ollama supports GPU acceleration on Apple Silicon and runs CPU-only on Intel.
[Qwen model card](https://huggingface.co/Qwen/Qwen4-35B-A3B) ·
[Ollama model tags](https://ollama.com/library/qwen4/tags) ·
[Ollama macOS support](https://docs.ollama.com/macos)

### Ollama evaluation

Run the short benchmark and the same book-answer checks used for
`qwen3.5:4b`. Compare both models on the candidate machine with the same PDF
index and app settings. Record cold and warm latency, memory and processor
use, citation accuracy, and whether each model abstains on unsupported
questions. The app evaluation uses retrieved text and an 8,192-token
context. It measures the current PDF question workflow.

```sh
ollama pull qwen4:35b-a3b
uv run --locked python -m backend.benchmark_ollama --model qwen4:35b-a3b
ollama ps

FOLIOTRACE_OLLAMA_MODEL=qwen4:35b-a3b \
  uv run --locked python -m backend.evaluate_answers "/path/to/Effective Python.pdf" \
  --data-dir .foliotrace/eval-index
```

### CUDA and llama.cpp experiment

On a machine with a supported NVIDIA GPU, run Unsloth's quantized Qwen4 GGUF
weights with a CUDA-enabled `llama.cpp` server.
[Qwen4 local inference overview](https://www.linkedin.com/posts/ali-farajimohammad_qwen4-localllm-opensourceai-share-7534628390465638402-0CeY) ·
[Unsloth Qwen4 guide](https://unsloth.ai/docs/models/qwen4) ·
[Unsloth GGUF files](https://huggingface.co/unsloth/Qwen4-35B-A3B-GGUF)

The test Mac has a six-core Intel Core i7, 16 GB of RAM, and an AMD Radeon
Pro 5300M with 4 GB of VRAM. It has no CUDA-capable NVIDIA GPU. The 3B active
parameters describe how much of the model participates per token. The runtime
still needs access to its full weights. Unsloth lists a **32 GB download**
for the recommended 4-bit `UD-IQ4_XS` and **20.5 GB for the weights** with
the embedding table on SSD, before context and runtime overhead. The
smallest listed `UD-IQ1_S` is a **21.3 GB download** with a **9.8 GB** weight
estimate under the SSD setup. That leaves much less headroom on this machine
and requires a heavily quantized model. Qwen4 CPU performance on this Mac
remains unmeasured. [Unsloth hardware requirements and quantization results](https://unsloth.ai/docs/models/qwen4#qwen4-35b-a3b-requirements)

On a Linux host with a supported NVIDIA GPU, CUDA toolkit and llama.cpp build
prerequisites installed, check the GPU and disk capacity first. Unsloth
suggests starting with `UD-IQ4_XS` on a 24 GB class GPU. Use a short context for
the first test and check actual GPU offload and memory use in the logs.
[llama.cpp build prerequisites](https://github.com/ggml-org/llama.cpp/blob/master/docs/build.md#cuda)

```sh
nvidia-smi
nvcc --version
df -h .

git clone https://github.com/ggml-org/llama.cpp
cmake -S llama.cpp -B llama.cpp/build -DCMAKE_BUILD_TYPE=Release \
  -DGGML_CUDA=ON -DBUILD_SHARED_LIBS=OFF
cmake --build llama.cpp/build --config Release --target llama-server -j

./llama.cpp/build/bin/llama-server \
  -hf unsloth/Qwen4-35B-A3B-GGUF:UD-IQ4_XS \
  --no-mmproj --ctx-size 4096 --parallel 1 --reasoning off \
  --load-mode mmap --lazy-mode on -ot per_layer_token_embd=CPU \
  --temp 0.7 --top-p 0.8 --top-k 20 --min-p 0.0 --presence-penalty 1.5 \
  --alias qwen4-test --host 127.0.0.1 --port 8080
```

The first server launch downloads the GGUF. The smoke test skips the vision
projector and leaves the embedding table on SSD. Once the server is ready,
run this from another terminal and check the response and server timings.
[Unsloth llama.cpp instructions](https://unsloth.ai/docs/models/qwen4#run-qwen4-in-llama-cpp) ·
[llama.cpp server options](https://github.com/ggml-org/llama.cpp/blob/master/tools/server/README.md)

```sh
nvidia-smi
time curl -fsS http://127.0.0.1:8080/v1/chat/completions \
  -H 'Content-Type: application/json' \
  -d '{"model":"qwen4-test","messages":[{"role":"user","content":"In one sentence, explain how Python zip detects unequal input lengths."}],"max_tokens":100}'
```

This tests the standalone runtime. Running the Foliotrace book-answer
evaluation against this `llama-server` endpoint would require an adapter
for the app's Ollama `/api/chat` integration.
