"""Measure two consecutive short, grounded answers on the local Ollama server."""

import argparse
import json
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

CHAT_URL = "http://127.0.0.1:11434/api/chat"
MESSAGES = [
    {
        "role": "system",
        "content": (
            "Answer in two sentences using only the supplied evidence. "
            "Cite the passage ID."
        ),
    },
    {
        "role": "user",
        "content": (
            "Passage P108: zip stops when its shortest input is exhausted. "
            "With strict=True, a length mismatch raises ValueError when the "
            "iterator is consumed. Question: How do I catch it when two "
            "iterators have different lengths?"
        ),
    },
]


def benchmark(model: str) -> None:
    payload = {
        "model": model,
        "stream": False,
        "think": False,
        "keep_alive": "5m",
        "options": {"num_ctx": 2048, "num_predict": 100, "temperature": 0},
        "messages": MESSAGES,
    }
    request = Request(
        CHAT_URL,
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json"},
    )
    for run in ("First", "Repeat"):
        with urlopen(request, timeout=120) as response:
            result = json.load(response)
        total_seconds = result["total_duration"] / 1e9
        load_seconds = result["load_duration"] / 1e9
        generation_seconds = result["eval_duration"] / 1e9
        tokens = result["eval_count"]
        rate = f"{tokens / generation_seconds:.2f}" if generation_seconds else "n/a"
        answer = result["message"]["content"]
        print(
            f"{run} run | {total_seconds:.2f}s total | {load_seconds:.2f}s load | "
            f"{tokens} output tokens | {rate} tokens/s",
            flush=True,
        )
        print(f"Citation P108 present: {'yes' if 'P108' in answer else 'no'}")
        print(f"{answer}\n", flush=True)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--model", default="qwen3.5:4b", help="An installed Ollama model"
    )
    args = parser.parse_args()
    try:
        benchmark(args.model)
    except HTTPError as error:
        print(
            f"Ollama returned HTTP {error.code}. Check the model name with ollama list."
        )
        print(error.read().decode(errors="replace"))
        return 1
    except (URLError, TimeoutError) as error:
        print(f"Could not finish the benchmark at {CHAT_URL} ({error}).")
        print("Check that Ollama is running and that the model fits the laptop.")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
