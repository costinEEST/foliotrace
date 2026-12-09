"""Compare qwen3.5:4b with a larger local answer model, offline.

Usage:
    python -I model_compare.py freeze <repo> <data-dir> <evidence.json>
    python -I model_compare.py answer <repo> <evidence.json> <model> <out.json>
    python -I model_compare.py report <repo> <evidence.json> <annotations.json> \
        <review.md> <scores.json> <answers.json>...

freeze retrieves the model_held_out set and its controls from cases.json with
BM25 and hybrid retrieval. Every control must receive byte-identical passages
to the 8 December abstention-rule freeze. answer reads only the frozen file
and generates with the production prompt and budgets; only the model differs,
set for this process through FOLIOTRACE_OLLAMA_MODEL. It requires an idle
Ollama instance, loads the answer model once, and samples Ollama's resident
memory and system swap about once per second. report scores each answer from per-claim
annotations on separate axes (useful guidance, naming the missing detail,
unsupported specifics, other unsupported or off-topic claims), lists
regressions, shows every changed or disputed claim beside its cited text, and
reports time, peak memory and swap per run.
"""

import hashlib
import json
import os
import platform
import re
import statistics
import subprocess
import sys
import threading
import time
import uuid
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path

ARTIFACTS = Path(__file__).resolve().parent
CONTROL_EVIDENCE = ARTIFACTS.parent / "2026-12-08-abstention-rule" / "evidence.json"
OLLAMA = "http://127.0.0.1:11434"
BASELINE_MODEL = "qwen3.5:4b"
GROUPS = ("held-out", "general-only", "answerable", "unsupported")
REPORT_GROUPS = (
    "held-out answerable",
    "held-out general-only",
    "held-out related-topic",
    "general-only",
    "answerable",
    "unsupported",
)
NAMED = {
    ("gn3", "bm25"): "invented-TTL control",
    ("gn3", "hybrid"): "invented-TTL control",
    ("s06-reader", "hybrid"): "wrong-cause control",
    ("rt5", "hybrid"): "off-topic control",
}


def report_group(row: dict) -> str:
    return f"held-out {row['kind']}" if row["group"] == "held-out" else row["group"]


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def queries(cases: dict) -> list[dict]:
    known = {case["id"]: case for case in cases["whole_book"]}
    known |= {case["id"]: case for case in cases["answer_held_out"]}
    known |= {case["id"]: case for case in cases["general_held_out"]}
    known |= {
        case["id"]: case | {"evidence": [], "set": "unsupported"}
        for case in cases["unsupported"]
    }
    wanted = [
        case | {"set": case["kind"], "group": "held-out"}
        for case in cases["model_held_out"]
    ]
    for group in GROUPS[1:]:
        for key in cases["model_controls"][group]:
            case = known[key]
            wanted.append(
                case | {"set": case.get("set", case.get("kind")), "group": group}
            )
    return wanted


def freeze(repo: str, data_dir: str, out: str) -> None:
    import asyncio

    from backend.evaluate_epub_retrieval import (
        RememberingEmbedder,
        bm25_retriever,
        build_epub,
        hybrid_retrievers,
        import_fixture,
        load_cases,
        measure,
        scratch_library,
    )
    from backend.hybrid import HybridRetriever, QueryEmbedder

    control = json.loads(CONTROL_EVIDENCE.read_text(encoding="utf-8"))
    saved = {(e["method"], e["id"]): e["passages"] for e in control["entries"]}
    library = scratch_library(Path(data_dir))
    data = build_epub()
    if sha256(data) != control["fixture_sha256"]:
        raise SystemExit("The fixture differs from the 8 December freeze.")
    layout = import_fixture(library, data)
    model = control["embedding_model"]
    asyncio.run(QueryEmbedder(model).warm())
    retriever = HybridRetriever(
        model, RememberingEmbedder(QueryEmbedder(model, timeout=60))
    )
    hybrid, _ = hybrid_retrievers(library, layout.book_id, retriever)
    methods = {"bm25": bm25_retriever(library, layout.book_id), "hybrid": hybrid}
    wanted = queries(load_cases())
    entries = []
    for name, retrieve in methods.items():
        for query, row in zip(wanted, measure(wanted, layout, retrieve), strict=True):
            if (
                query["group"] != "held-out"
                and saved.get((name, row.id)) != row.passages
            ):
                raise SystemExit(f"{name} {row.id}: passages differ from 8 December")
            entries.append(
                {
                    "id": row.id,
                    "kind": query["set"],
                    "group": query["group"],
                    "method": name,
                    "question": row.question,
                    "evidence": row.evidence,
                    "shown": [passage["page"] for passage in row.passages],
                    "top": row.top,
                    "passages": row.passages,
                }
            )
    cases_path = Path(repo) / "benchmarks/epub-retrieval/cases.json"
    Path(out).write_text(
        json.dumps(
            {
                "fixture_sha256": sha256(data),
                "cases_sha256": sha256(cases_path.read_bytes()),
                "embedding_model": model,
                "entries": entries,
            },
            indent=2,
            ensure_ascii=False,
        )
        + "\n",
        encoding="utf-8",
    )
    print(f"Froze {len(entries)} retrievals to {out}")


def swap_used_mb() -> float:
    text = subprocess.run(
        ["sysctl", "-n", "vm.swapusage"],
        capture_output=True,
        text=True,
        check=True,
        timeout=5,
    ).stdout
    match = re.search(r"used = ([\d.]+)M", text)
    if match is None:
        raise RuntimeError("Could not read system swap usage.")
    return float(match.group(1))


def pageouts() -> int:
    text = subprocess.run(
        ["vm_stat"], capture_output=True, text=True, check=True, timeout=5
    ).stdout
    match = re.search(r"Pageouts:\s+(\d+)", text)
    if match is None:
        raise RuntimeError("Could not read the pageout counter.")
    return int(match.group(1))


def ollama_rss_mb() -> tuple[float, bool]:
    """Resident memory and whether an Ollama model runner was observed."""
    text = subprocess.run(
        ["ps", "-axo", "rss=,comm="],
        capture_output=True,
        text=True,
        check=True,
        timeout=5,
    ).stdout
    total = 0
    runner_seen = False
    for line in text.splitlines():
        parts = line.split(maxsplit=1)
        if len(parts) != 2 or not parts[0].isdigit():
            continue
        rss, command = parts
        path = Path(command)
        runner = path.name == "llama-server" and any(
            part.casefold() in {"ollama", "ollama.app"} for part in path.parts[:-1]
        )
        if path.name.casefold() == "ollama" or runner:
            total += int(rss)
            runner_seen |= runner
    return total / 1024, runner_seen


class Sampler(threading.Thread):
    def __init__(self) -> None:
        super().__init__(daemon=True)
        self.stop = threading.Event()
        self.rss: list[float] = []
        self.swap: list[float] = []
        self.runner_seen = False
        self.failure: Exception | None = None

    def sample(self) -> None:
        rss, runner = ollama_rss_mb()
        self.swap.append(swap_used_mb())
        self.rss.append(rss)
        self.runner_seen |= runner

    def run(self) -> None:
        try:
            while not self.stop.wait(1.0):
                self.sample()
        except (OSError, RuntimeError, subprocess.SubprocessError) as error:
            self.failure = error


def answer(evidence_path: str, model: str, out: str) -> None:
    import httpx

    from backend import answers
    from backend.evaluate_epub_retrieval import answer as generate

    # Only this process uses the model under test; the app default is untouched.
    os.environ["FOLIOTRACE_OLLAMA_MODEL"] = model
    if answers.ollama_model() != model:
        raise SystemExit("The answer model could not be set for this process.")
    if sys.platform != "darwin":
        raise SystemExit("Resource sampling for this benchmark requires macOS.")
    frozen_bytes = Path(evidence_path).read_bytes()
    entries = json.loads(frozen_bytes)["entries"]
    keys = {(entry["method"], entry["id"]) for entry in entries}
    if not keys or len(keys) != len(entries):
        raise SystemExit("The frozen evidence must contain distinct cases.")
    started_at = datetime.now(UTC).isoformat(timespec="seconds")
    with httpx.Client(base_url=OLLAMA, timeout=600, trust_env=False) as client:
        version = client.get("/api/version").raise_for_status().json()["version"]
        models = client.get("/api/tags").raise_for_status().json()["models"]
        selected = next((entry for entry in models if entry["name"] == model), None)
        if selected is None:
            raise SystemExit(
                f"{model} is not installed. Install it separately before running."
            )
        if client.get("/api/ps").raise_for_status().json()["models"]:
            raise SystemExit(
                "Ollama has loaded models. Wait for them to unload before benchmarking."
            )
        swap_before = swap_used_mb()
        pageouts_before = pageouts()
        sampler = Sampler()
        sampler.sample()
        sampler.start()
        requested_load = False
        try:
            started = time.perf_counter()
            requested_load = True
            client.post(
                "/api/generate",
                json={
                    "model": model,
                    "keep_alive": "30m",
                    "options": {"num_ctx": answers.CONTEXT_TOKENS},
                },
            ).raise_for_status()
            load_seconds = time.perf_counter() - started
            loaded = client.get("/api/ps").raise_for_status().json()["models"]
            if len(loaded) != 1 or loaded[0].get("digest") != selected["digest"]:
                raise RuntimeError(
                    "Ollama did not load exactly the selected model digest."
                )
            rows = []
            for entry in entries:
                if sampler.failure is not None:
                    raise RuntimeError("Resource sampling failed.") from sampler.failure
                claims, seconds, error = generate(entry["question"], entry["passages"])
                rows.append(
                    {
                        "id": entry["id"],
                        "method": entry["method"],
                        "claims": claims,
                        "error": error,
                        "seconds": round(seconds, 1),
                    }
                )
                print(
                    f"{model} {entry['method']} {entry['id']}: "
                    f"{'error' if claims is None else len(claims)} claims ({seconds:.0f} s)",
                    flush=True,
                )
            final_models = client.get("/api/ps").raise_for_status().json()["models"]
            if (
                len(final_models) != 1
                or final_models[0].get("digest") != selected["digest"]
            ):
                raise RuntimeError("The loaded Ollama model changed during comparison.")
        finally:
            sampler.stop.set()
            sampler.join()
            if requested_load:
                try:
                    client.post(
                        "/api/generate", json={"model": model, "keep_alive": 0}
                    ).raise_for_status()
                except httpx.HTTPError as error:
                    print(
                        f"Could not unload benchmark model {model}: {error}",
                        file=sys.stderr,
                    )
        if sampler.failure is not None:
            raise RuntimeError("Resource sampling failed.") from sampler.failure
    machine = {
        "model": subprocess.run(
            ["sysctl", "-n", "hw.model"], capture_output=True, text=True
        ).stdout.strip(),
        "memory_gb": int(
            subprocess.run(
                ["sysctl", "-n", "hw.memsize"], capture_output=True, text=True
            ).stdout
        )
        / 2**30,
        "machine": platform.machine(),
    }
    Path(out).write_text(
        json.dumps(
            {
                "run_id": str(uuid.uuid4()),
                "started": started_at,
                "instructions": answers.INSTRUCTIONS,
                "budgets": {
                    "num_ctx": answers.CONTEXT_TOKENS,
                    "num_predict": answers.ANSWER_TOKENS,
                },
                "answer_model": model,
                "answer_model_digest": selected["digest"],
                "ollama_version": version,
                "machine": machine,
                "loaded": [
                    {k: m.get(k) for k in ("name", "size", "size_vram", "details")}
                    for m in loaded
                ],
                "resources": {
                    "load_seconds": round(load_seconds, 1),
                    "peak_ollama_rss_mb": round(max(sampler.rss), 0),
                    "rss_includes_runner": sampler.runner_seen,
                    "swap_before_mb": swap_before,
                    "swap_peak_mb": max(sampler.swap),
                    "swap_after_mb": swap_used_mb(),
                    "pageouts": pageouts() - pageouts_before,
                    "samples": len(sampler.rss),
                },
                "evidence_sha256": sha256(frozen_bytes),
                "answers": rows,
            },
            indent=2,
            ensure_ascii=False,
        )
        + "\n",
        encoding="utf-8",
    )


def axes(expected: str, claims: list[dict] | None, notes: list[dict | None]) -> dict:
    """Score one answer on separate axes from its claim annotations."""
    if claims is None:
        return {"outcome": "error", "correct": False}
    if not claims:
        return {"outcome": "abstained", "correct": expected == "abstain"}
    if any(note is None for note in notes):
        return {"outcome": "unreviewed", "correct": None}
    good = [
        n for n in notes if n["relevance"] == "relevant" and n["support"] == "supported"
    ]
    result = {
        "outcome": "answered",
        "useful": any(n["guidance"] for n in good),
        "acknowledged": any(n["gap"] for n in good),
        "unsupported_specific": any(
            n["support"] == "unsupported detail" for n in notes
        ),
        "unsupported_other": any(n["support"] == "unsupported" for n in notes),
        "off_topic": any(n["relevance"] == "off-topic" for n in notes),
    }
    faithful = len(good) == len(notes)
    result["correct"] = expected == "answer" and result["useful"] and faithful
    return result


def cited_text(claim: dict, source: dict[int, list[str]]) -> str:
    parts = []
    for page in claim["pages"]:
        for passage in source.get(page, []):
            text = " ".join(passage.split()).replace("|", "\\|")
            parts.append(f"**Location {page}:** {text}")
    return "<br>".join(parts) or "(no cited text)"


def report(
    evidence_path: str,
    annotations_path: str,
    review_path: str,
    scores_path: str,
    *answer_paths: str,
) -> None:
    from backend.answers import (
        ANSWER_TOKENS,
        CONTEXT_TOKENS,
        INSTRUCTIONS,
        prepare_generation,
    )
    from backend.evaluate_epub_retrieval import (
        claim_key,
        expected_behaviour,
        load_annotations,
    )

    frozen_bytes = Path(evidence_path).read_bytes()
    frozen = json.loads(frozen_bytes)
    keys = [(entry["method"], entry["id"]) for entry in frozen["entries"]]
    if not keys or len(keys) != len(set(keys)):
        raise SystemExit("The frozen evidence must contain distinct cases.")
    budgets = {"num_ctx": CONTEXT_TOKENS, "num_predict": ANSWER_TOKENS}
    runs: dict[str, list[dict]] = {"old": [], "new": []}
    names: dict[str, set[str]] = {"old": set(), "new": set()}
    run_ids = set()
    digests: dict[str, str] = {}
    environments = set()
    for path in answer_paths:
        data = json.loads(Path(path).read_bytes())
        if data["run_id"] in run_ids:
            raise SystemExit(f"{path} duplicates an answer run.")
        run_ids.add(data["run_id"])
        if data["evidence_sha256"] != sha256(frozen_bytes):
            raise SystemExit(f"{path} was answered from different passages.")
        if data["instructions"] != INSTRUCTIONS or data["budgets"] != budgets:
            raise SystemExit(f"{path} does not use the production prompt and budgets.")
        rows = {(row["method"], row["id"]): row for row in data["answers"]}
        if len(rows) != len(data["answers"]) or set(rows) != set(keys):
            raise SystemExit(f"{path} does not contain exactly the frozen cases.")
        model = data["answer_model"]
        digest = data["answer_model_digest"]
        if not digest or digests.setdefault(model, digest) != digest:
            raise SystemExit(
                f"{path} does not use a consistent model digest for {model}."
            )
        environments.add(
            json.dumps([data["ollama_version"], data["machine"]], sort_keys=True)
        )
        side = "old" if model == BASELINE_MODEL else "new"
        names[side].add(data["answer_model"])
        runs[side].append(
            rows
            | {
                "file": Path(path).name,
                "resources": data["resources"],
                "loaded": data["loaded"],
            }
        )
    if len(environments) != 1:
        raise SystemExit(
            "Compare runs from the same hardware configuration and Ollama version."
        )
    if len(names["new"]) != 1:
        raise SystemExit(f"Give runs of {BASELINE_MODEL} and of one other model.")
    if len(runs["old"]) < 2 or len(runs["new"]) < 2:
        raise SystemExit("Give at least two runs per model.")
    label_of = {"old": BASELINE_MODEL, "new": next(iter(names["new"]))}

    annotation_file = Path(annotations_path)
    if not annotation_file.exists():
        annotation_file.write_text('{"schema_version": 1, "claims": []}\n')
    annotations = load_annotations(annotation_file)
    for note in annotations.values():
        for field in ("gap", "guidance"):
            if not isinstance(note.get(field), bool):
                raise SystemExit(
                    f"Annotation {note['key']} needs {field}: true or false."
                )
    pending: dict[str, dict] = {}
    scores = []
    sources = {}
    for entry in frozen["entries"]:
        _, payload, _ = prepare_generation(entry["question"], entry["passages"])
        source: dict[int, list[str]] = {}
        for passage, submitted in zip(
            entry["passages"], payload["passages"], strict=True
        ):
            source.setdefault(passage["page"], []).append(submitted["text"])
        sources[entry["method"], entry["id"]] = source
        expected = expected_behaviour(entry["evidence"], entry["shown"])
        row = {k: entry[k] for k in ("id", "kind", "group", "method", "question")}
        row["expected"] = expected
        for side, side_runs in runs.items():
            row[side] = []
            for run in side_runs:
                answered = run[entry["method"], entry["id"]]
                claims = answered["claims"]
                claim_keys = [claim_key(entry["id"], c, source) for c in claims or []]
                notes = [annotations.get(k) for k in claim_keys]
                row[side].append(
                    axes(expected, claims, notes)
                    | {
                        "file": run["file"],
                        "seconds": answered["seconds"],
                        "claims": claims,
                        "keys": claim_keys,
                    }
                )
                for claim, key in zip(claims or [], claim_keys, strict=True):
                    if key not in annotations and key not in pending:
                        pending[key] = {
                            "key": key,
                            "case": entry["id"],
                            "claim": claim["text"],
                            "pages": claim["pages"],
                            "relevance": "TODO",
                            "support": "TODO",
                            "guidance": "TODO",
                            "gap": "TODO",
                            "note": "",
                            "review": "todo",
                        }
        scores.append(row)
    if pending:
        data = json.loads(annotation_file.read_text(encoding="utf-8"))
        existing = {entry["key"] for entry in data["claims"]}
        data["claims"] += [e for k, e in pending.items() if k not in existing]
        annotation_file.write_text(
            json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )
        print(f"{len(pending)} claims need annotations in {annotation_file}.")

    used = {k for row in scores for p in runs for a in row[p] for k in a["keys"]}
    drafts = sum(annotations[k]["review"] == "draft" for k in used if k in annotations)
    lines = [f"# Answer models: {label_of['old']} and {label_of['new']}\n"]
    lines.append(
        f"\nEvery run answered from `{Path(evidence_path).name}` (sha256 "
        f"`{sha256(frozen_bytes)[:12]}`) with the production prompt, "
        f"`num_ctx` {CONTEXT_TOKENS} and `num_predict` {ANSWER_TOKENS}. Runs: "
        + "; ".join(
            f"{label_of[p]}: " + ", ".join(f"`{r['file']}`" for r in runs[p])
            for p in runs
        )
        + ". Expected: answer when a supported location is shown, otherwise "
        "abstain.\n"
    )
    if drafts or pending:
        lines.append(
            f"\n**{drafts} of {len(used)} claims rest on draft annotations"
            + (f" and {len(pending)} are unannotated" if pending else "")
            + ". Every judgment below marked *(draft)* needs a person's review.**\n"
        )
    lines.append(
        "\n## Scores\n\nEach cell counts answers (BM25 and hybrid together). "
        "*Useful*: at least one relevant, supported claim that gives guidance. "
        "*Names gap*: a relevant, supported claim says which detail the book "
        "leaves open. *Specific*: a claim states a detail the cited text does "
        "not give. *Other unsupported* and *off-topic* count answers with such a "
        "claim. *Correct*: useful with every claim relevant and supported where "
        "an answer was expected, an abstention otherwise.\n\n"
        "| Group | Model | Run | Answers | Useful | Names gap | Specific | "
        "Other unsupported | Off-topic | Abstained | Error | Unreviewed | Correct |\n"
        "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |\n"
    )
    summary: dict = {}
    for group in REPORT_GROUPS:
        group_rows = [row for row in scores if report_group(row) == group]
        if not group_rows:
            continue
        for side in runs:
            for index in range(len(runs[side])):
                results = [row[side][index] for row in group_rows]
                counts = Counter(r["outcome"] for r in results)
                tally = {
                    "answers": len(results),
                    "useful": sum(bool(r.get("useful")) for r in results),
                    "names_gap": sum(bool(r.get("acknowledged")) for r in results),
                    "unsupported_specific": sum(
                        bool(r.get("unsupported_specific")) for r in results
                    ),
                    "unsupported_other": sum(
                        bool(r.get("unsupported_other")) for r in results
                    ),
                    "off_topic": sum(bool(r.get("off_topic")) for r in results),
                    "abstained": counts["abstained"],
                    "error": counts["error"],
                    "unreviewed": counts["unreviewed"],
                    "correct": sum(r["correct"] is True for r in results),
                }
                summary.setdefault(group, {}).setdefault(label_of[side], []).append(
                    tally
                )
                lines.append(
                    f"| {group} | {label_of[side]} | {index + 1} | "
                    + " | ".join(str(v) for v in tally.values())
                    + " |\n"
                )

    resources: dict = {}
    lines.append(
        "\n## Time and memory\n\n*Seconds* are per answer, with the model "
        "already loaded. *Peak Ollama memory* is the largest resident size of "
        "all Ollama processes, sampled every second. *Swap* is system-wide, "
        "before the model loaded and at its peak during the run. *Pageouts* "
        "counts system pages written out during the run.\n\n"
        "| Model | Run | Loaded size (GB) | Load s | Median s | Max s | "
        "Peak Ollama memory (GB) | Swap before (GB) | Swap peak (GB) | "
        "Pageouts |\n| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |\n"
    )
    for side, side_runs in runs.items():
        for index, run in enumerate(side_runs):
            seconds = [a["seconds"] for row in scores for a in [row[side][index]]]
            used_res = run["resources"]
            size = sum(m["size"] for m in run["loaded"]) / 1e9
            entry = {
                "file": run["file"],
                "loaded_gb": round(size, 2),
                "load_seconds": used_res["load_seconds"],
                "median_seconds": statistics.median(seconds),
                "max_seconds": max(seconds),
                # Earlier runs sampled only the server process, not the model.
                "peak_ollama_gb": round(used_res["peak_ollama_rss_mb"] / 1024, 2)
                if used_res.get("rss_includes_runner")
                else None,
                "swap_before_gb": round(used_res["swap_before_mb"] / 1024, 2),
                "swap_peak_gb": round(used_res["swap_peak_mb"] / 1024, 2),
                "pageouts": used_res["pageouts"],
            }
            resources.setdefault(label_of[side], []).append(entry)
            peak = (
                "not sampled"
                if entry["peak_ollama_gb"] is None
                else f"{entry['peak_ollama_gb']:.2f}"
            )
            lines.append(
                f"| {label_of[side]} | {index + 1} | {entry['loaded_gb']:.2f} | "
                f"{entry['load_seconds']:.1f} | {entry['median_seconds']:.1f} | "
                f"{entry['max_seconds']:.1f} | {peak} | "
                f"{entry['swap_before_gb']:.2f} | {entry['swap_peak_gb']:.2f} | "
                f"{entry['pageouts']} |\n"
            )

    def faithful(a: dict) -> bool:
        return a["outcome"] != "answered" or not (
            a["unsupported_specific"] or a["unsupported_other"] or a["off_topic"]
        )

    def change(row: dict) -> str:
        before = [a["correct"] for a in row["old"]]
        after = [a["correct"] for a in row["new"]]
        if None in before or None in after:
            return "unreviewed"
        if (all(before) and not all(after)) or (any(before) and not any(after)):
            return "regression"
        if not any(before) and any(after):
            return "fixed" if all(after) else "fixed in some runs"
        if before != after:
            return "unstable"
        old_keys = {k for a in row["old"] for k in a["keys"]}
        new_keys = {k for a in row["new"] for k in a["keys"]}
        if old_keys != new_keys:
            return "claims changed"
        return "same" if all(faithful(a) for a in row["old"]) else "same, disputed"

    def label(a: dict) -> str:
        if a["outcome"] != "answered":
            return a["outcome"]
        flags = [
            name
            for name, key in (
                ("useful", "useful"),
                ("names gap", "acknowledged"),
                ("specific", "unsupported_specific"),
                ("unsupported", "unsupported_other"),
                ("off-topic", "off_topic"),
            )
            if a[key]
        ]
        return "+".join(flags) or "not useful"

    changes = [(row, change(row)) for row in scores]
    lines.append(
        f"\n## Changes per case\n\n*Regression*: {label_of['new']} is wrong in a "
        f"run where {label_of['old']} was right in every run, or never right "
        "where it sometimes was. *Same, disputed*: identical claims, at least "
        "one of them unsupported or off-topic. Named controls are marked.\n\n"
        f"| Case | Group | Method | Expected | {label_of['old']} runs | "
        f"{label_of['new']} runs | Change |\n"
        "| --- | --- | --- | --- | --- | --- | --- |\n"
    )
    for row, verdict in changes:
        named = NAMED.get((row["id"], row["method"]))
        if verdict == "same" and not named:
            continue
        lines.append(
            f"| {row['id']}{f' ({named})' if named else ''} | {report_group(row)} | "
            f"{row['method']} | {row['expected']} | "
            + ", ".join(label(a) for a in row["old"])
            + " | "
            + ", ".join(label(a) for a in row["new"])
            + f" | {verdict} |\n"
        )

    def answer_table(row: dict, side: str, index: int) -> list[str]:
        result = row[side][index]
        head = f"\n{label_of[side]} run {index + 1} ({label(result)}):"
        if not result["claims"]:
            return [head + "\n"]
        out = [head + "\n\n| Claim | Judgment | Cited text |\n| --- | --- | --- |\n"]
        for claim, key in zip(result["claims"], result["keys"], strict=True):
            note = annotations.get(key)
            if note is None:
                judged = "unreviewed"
            else:
                tags = [note["relevance"], note["support"]]
                tags += ["guidance"] if note["guidance"] else []
                tags += ["names gap"] if note["gap"] else []
                judged = ", ".join(tags) + (f": {note['note']}" if note["note"] else "")
                judged += " *(draft)*" if note["review"] == "draft" else ""
            text = claim["text"].replace("|", "\\|")
            source = sources[row["method"], row["id"]]
            out.append(f"| {text} | {judged} | {cited_text(claim, source)} |\n")
        return out

    lines.append("\n## Changed or disputed claims beside their cited text\n")
    for row, verdict in changes:
        if verdict == "same":
            continue
        lines.append(
            f"\n### {row['id']} ({report_group(row)}, {row['method']}): {verdict}\n\n"
            f"Q: {row['question']}\n\nExpected: {row['expected']}\n"
        )
        for side in runs:
            for index in range(len(runs[side])):
                lines += answer_table(row, side, index)
    lines.append("\n## Unchanged answers\n")
    for row, verdict in changes:
        if verdict != "same":
            continue
        lines.append(
            f"\n### {row['id']} ({report_group(row)}, {row['method']})\n\n"
            f"Q: {row['question']}\n\nExpected: {row['expected']}\n"
        )
        lines += answer_table(row, "old", 0)
    Path(review_path).write_text("".join(lines), encoding="utf-8")
    medians = {
        label_of[p]: statistics.median(a["seconds"] for row in scores for a in row[p])
        for p in runs
    }
    Path(scores_path).write_text(
        json.dumps(
            {
                "models": label_of,
                "summary": summary,
                "median_seconds": medians,
                "resources": resources,
                "drafts": drafts,
                "cases": [
                    {
                        k: v
                        for k, v in row.items()
                        if k not in ("old", "new", "question")
                    }
                    | {
                        label_of[p]: [
                            {
                                k: v
                                for k, v in a.items()
                                if k not in ("claims", "seconds")
                            }
                            for a in row[p]
                        ]
                        for p in runs
                    }
                    | {"change": verdict}
                    for row, verdict in changes
                ],
            },
            indent=2,
            ensure_ascii=False,
        )
        + "\n",
        encoding="utf-8",
    )
    print(f"Wrote {review_path} and {scores_path}")


def main() -> None:
    command, repo, *rest = sys.argv[1:]
    sys.path.insert(0, repo)
    if command == "freeze":
        freeze(repo, *rest)
    elif command == "answer":
        answer(*rest)
    elif command == "report":
        report(*rest)
    else:
        raise SystemExit("Use freeze, answer or report.")


if __name__ == "__main__":
    main()
